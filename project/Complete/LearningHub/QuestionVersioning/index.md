# 题目版本与修订传播：一道题改过之后，历史答卷还算谁的分？

题库不是静态文档：题干会纠错、选项会更正、答案会调整、分值会修订。**没有版本模型的题库，每一次修订都会同时改写历史答卷的解释**——昨天考的是 A，今天答案变成 B，学生的分数就凭空变了。本节把「修订」变成一条可追溯、可重评的流程。

![题目版本链与修订传播](../assets/lh-question-versioning.svg)

## 五类变更，三种处理

| 变更 | 例子 | 是否影响历史评分 | 处理方式 |
| --- | --- | --- | --- |
| **文本纠错** | 错别字、标点 | 否 | 原地修订，**答案与分值不变**，记修订日志 |
| **选项表述** | 选项措辞更清楚 | 通常否 | 新版本；历史答卷保留旧版本引用 |
| **答案变更** | 正确项从 A 改为 B | **是** | 新版本 + **重评流程**，不得静默覆盖 |
| **分值调整** | 2 分改成 3 分 | **是** | 新版本 + 重评；已发布考试需审批 |
| **下线/作废** | 题目不再使用 | 视情况 | 置 `retired`；历史引用保留，组卷不再抽到 |

::: danger 一条铁律
**已经结束的考试，其答卷必须永远按「考试时锁定的版本」评分。**
任何「把答案改对之后再重算历史分数」的操作都必须是一次**显式的重评任务**（有发起人、影响范围、审批与结果记录），而不是修订动作的副作用。
:::

## 数据模型：版本与引用分离

```sql [题目主表只存稳定身份，内容进版本表]
CREATE TABLE question (
  id           BIGINT PRIMARY KEY,
  subject      VARCHAR(32) NOT NULL,
  status       VARCHAR(16) NOT NULL,   -- active / retired
  created_at   TIMESTAMP NOT NULL
);

CREATE TABLE question_version (
  id             BIGINT PRIMARY KEY,
  question_id    BIGINT NOT NULL REFERENCES question(id),
  version_no     INT    NOT NULL,      -- 1,2,3...
  stem           TEXT   NOT NULL,
  options        JSONB  NOT NULL,
  answer         JSONB  NOT NULL,
  score          NUMERIC(6,2) NOT NULL,
  change_kind    VARCHAR(16) NOT NULL, -- text / option / answer / score / retire
  effective_from TIMESTAMP NOT NULL,
  created_by     VARCHAR(64) NOT NULL,
  created_at     TIMESTAMP NOT NULL,
  UNIQUE (question_id, version_no)
);

-- 组卷时锁定具体版本；答卷引用它，而不是引用 question
CREATE TABLE exam_question (
  exam_id          BIGINT NOT NULL,
  question_id      BIGINT NOT NULL,
  question_version BIGINT NOT NULL REFERENCES question_version(id),
  seq              INT NOT NULL,
  PRIMARY KEY (exam_id, seq)
);

CREATE TABLE answer (
  exam_id          BIGINT NOT NULL,
  student_id       BIGINT NOT NULL,
  seq              INT NOT NULL,
  question_version BIGINT NOT NULL,
  raw_answer       JSONB NOT NULL,
  score            NUMERIC(6,2),
  PRIMARY KEY (exam_id, student_id, seq)
);
```

**关键点**：`answer.question_version` 必须在交卷时写入并**永不更新**。它让「当时考的是哪一版」成为不可变事实。

## 修订流程：四步，缺一不可

```text
① 提出修订（谁、为什么、影响哪些题）
② 生成新版本（旧版本保留，effective_from 生效）
③ 影响面查询（哪些考试、多少答卷引用了旧版本）
④ 决定是否重评（涉及答案/分值时；生成重评任务并留痕）
```

```sql [影响面查询：改一道题之前必须先跑]
SELECT
  COUNT(DISTINCT eq.exam_id) AS affected_exams,
  COUNT(a.student_id)        AS affected_answers
FROM exam_question eq
LEFT JOIN answer a
  ON a.exam_id = eq.exam_id AND a.seq = eq.seq
WHERE eq.question_version = :old_version_id;
```

**判据**：影响面为 0 才能直接发布新版本；大于 0 且 `change_kind IN ('answer','score')` 时，必须走重评任务。

## 重评不是「重算一遍」

| 重评类型 | 做什么 | 不做什么 |
| --- | --- | --- |
| **分数重算** | 按新版本重新判分，生成新分数快照 | 不覆盖原始答卷 |
| **证书影响** | 检查通过/未通过是否翻转 | 不自动吊销证书，需人工复核 |
| **通知** | 告知受影响学生与教师 | 不在未复核前公布结果 |

```sql [重评结果必须可回滚：新旧分数并存]
CREATE TABLE regrade_batch (
  id             BIGINT PRIMARY KEY,
  question_id    BIGINT NOT NULL,
  old_version    BIGINT NOT NULL,
  new_version    BIGINT NOT NULL,
  initiated_by   VARCHAR(64) NOT NULL,
  approved_by    VARCHAR(64),
  status         VARCHAR(16) NOT NULL,   -- draft / approved / applied / reverted
  created_at     TIMESTAMP NOT NULL
);

CREATE TABLE regrade_item (
  batch_id     BIGINT NOT NULL REFERENCES regrade_batch(id),
  exam_id      BIGINT NOT NULL,
  student_id   BIGINT NOT NULL,
  seq          INT NOT NULL,
  old_score    NUMERIC(6,2) NOT NULL,
  new_score    NUMERIC(6,2) NOT NULL,
  PRIMARY KEY (batch_id, exam_id, student_id, seq)
);
```

**判据**：`regrade_item` 只追加；应用重评时更新的是「当前分数视图」，原始 `answer.score` 保留或另存快照——这样任何一次重评都能回退。

## 组卷与抽题：只允许抽当前版本

```sql [抽题必须过滤作废题与旧版本]
SELECT qv.id
FROM question q
JOIN LATERAL (
  SELECT id FROM question_version v
  WHERE v.question_id = q.id
  ORDER BY version_no DESC
  LIMIT 1
) qv ON TRUE
WHERE q.status = 'active'
  AND q.subject = :subject
ORDER BY random()
LIMIT :count;
```

**注意**：`ORDER BY random()` 只在大题库上可接受；更大规模应使用预生成的随机序列或抽样表（避免全表排序）。

## 判据清单

本页判据族 `QV-A` ~ `QV-H`，共 8 条。

| # | 判据 | 验证方式 | 期望 |
| --- | --- | --- | --- |
| `QV-A` | 答卷引用版本而非题目 | 表结构检查 | `answer.question_version` 存在且非空 |
| `QV-B` | 版本号唯一 | `UNIQUE(question_id, version_no)` | 冲突时报错 |
| `QV-C` | 旧版本不删除 | `DELETE` 被外键拒绝 | 历史可追溯 |
| `QV-D` | 答案/分值变更必走重评 | 影响面 > 0 时发布被拦 | 需审批 |
| `QV-E` | 重评可回滚 | `regrade_item` 只追加 | 新旧分并存 |
| `QV-F` | 作废题不再被抽中 | 抽题查询过滤 `active` | 0 命中 |
| `QV-G` | 修订有操作人 | `created_by` 非空 | 无空值 |
| `QV-H` | 证书翻转人工复核 | 重评影响证书时状态待审 | 不自动吊销 |

::: warning 哪些跑过、哪些没跑
**已实测（本机 Python 3.13.12 + 内存 SQLite）**：QV-A / QV-B / QV-C / QV-E / QV-F / QV-G 六条，读数见下一节的输出。**未跑**：QV-D（需要审批流）与 QV-H（需要证书表），按仓库纪律写「未跑 + 原因」，不代填期望值。
:::

## 本机实测：六条判据可跑

以下代码用内存 SQLite 复现「版本唯一、旧版不可删、影响面、重评与回滚、作废不抽题、操作人非空」六条判据，无需 PostgreSQL：

```python [qv_lab.py]
import sqlite3
db = sqlite3.connect(":memory:")
db.execute("PRAGMA foreign_keys = ON")
db.executescript("""
CREATE TABLE question (id INTEGER PRIMARY KEY, status TEXT CHECK (status IN ('active','retired')));
CREATE TABLE question_version (id INTEGER PRIMARY KEY,
  question_id INTEGER NOT NULL REFERENCES question(id),
  version_no INTEGER NOT NULL, answer TEXT NOT NULL,
  change_kind TEXT NOT NULL, created_by TEXT NOT NULL,
  UNIQUE (question_id, version_no));
CREATE TABLE exam (id INTEGER PRIMARY KEY, qv_id INTEGER NOT NULL REFERENCES question_version(id));
CREATE TABLE answer (id INTEGER PRIMARY KEY, exam_id INTEGER NOT NULL REFERENCES exam(id),
  qv_id INTEGER NOT NULL REFERENCES question_version(id), score NUMERIC NOT NULL);
CREATE TABLE regrade_item (id INTEGER PRIMARY KEY, answer_id INTEGER NOT NULL REFERENCES answer(id),
  old_score NUMERIC NOT NULL, new_score NUMERIC NOT NULL);
""")
db.execute("INSERT INTO question VALUES (1,'active')")
db.execute("INSERT INTO question_version VALUES (11,1,1,'A','text','t1')")
db.execute("INSERT INTO exam VALUES (100,11)")
db.execute("INSERT INTO answer VALUES (1000,100,11,2)")
for sql, tag in [
    ("INSERT INTO question_version VALUES (12,1,1,'A','text','t1')", "V-B"),
    ("DELETE FROM question_version WHERE id=11", "V-C"),
]:
    try:
        db.execute(sql); print(tag, "FAIL")
    except sqlite3.IntegrityError as e:
        print(tag, "PASS", str(e).split(":")[0])
db.execute("INSERT INTO question_version VALUES (13,1,2,'B','answer','t1')")
print("V-D 影响面", db.execute("SELECT COUNT(*) FROM answer WHERE qv_id<>13").fetchone()[0])
db.execute("INSERT INTO regrade_item (answer_id, old_score, new_score) VALUES (1000, 2, 0)")
db.execute("UPDATE answer SET score = (SELECT new_score FROM regrade_item WHERE answer_id=1000) WHERE id=1000")
new = db.execute("SELECT score FROM answer WHERE id=1000").fetchone()[0]
db.execute("UPDATE answer SET score = (SELECT old_score FROM regrade_item WHERE answer_id=1000) WHERE id=1000")
back = db.execute("SELECT score FROM answer WHERE id=1000").fetchone()[0]
print("V-E 重评后", new, "回滚后", back)
db.execute("UPDATE question SET status='retired' WHERE id=1")
print("V-F 抽题", db.execute(
    "SELECT COUNT(*) FROM question_version v JOIN question q ON q.id=v.question_id WHERE q.status='active'").fetchone()[0])
print("V-A 历史引用", db.execute("SELECT COUNT(*) FROM answer WHERE qv_id=11").fetchone()[0])
print("V-G 空操作人", db.execute(
    "SELECT COUNT(*) FROM question_version WHERE created_by=''").fetchone()[0])
```

实测输出（本机 2026-11-15）：

```text
V-B PASS UNIQUE constraint failed
V-C PASS FOREIGN KEY constraint failed
V-D 影响面 1
V-E 重评后 0 回滚后 2
V-F 抽题 0
V-A 历史引用 1
V-G 空操作人 0
```

七行读数的含义：重复版本号被 `UNIQUE` 挡下；旧版本因被 `answer` 引用而删不掉；改答案时影响面算出 1 份答卷；重评把分数置 0 后能按 `old_score` 回到 2；题目作废后抽题集合为 0；历史答卷仍然指着 v1；没有空操作人。

**三条判据的验证不在这个脚本里**：QV-D 要验「影响面 > 0 时发布被拦」，靠的是流程拦截而不是数据库约束；QV-H 要验证书状态翻转进入待审，需要证书表；QV-G 的「非空」在脚本里只查了空串，真实实现还需要权限校验。

## 与相邻章节的分工

| 章节 | 它讲什么 | 本节只讲什么 |
| --- | --- | --- |
| [题库曝光治理](../QuestionExposure/index.md) | 练习与考试的曝光配额 | 题目**内容版本**与历史评分的一致性 |
| [组卷](../ExamAssembly/index.md) | 组卷策略与约束 | 组卷时**锁定版本**的字段与后果 |
| [评分与等级](../ScoreAndGrade/index.md) | 判分规则 | 修订后的**重评流程** |
| [数据治理](/docs/DB/DataGovernance/index.md) | 元数据与质量 | 题目这一实体的版本化落地 |

## 明确不做

1. **不做自动重评**：涉及分值与证书，必须人工审批。
2. **不物理删除旧版本**：作废用状态字段表达。
3. **不让组卷引用 `question` 最新版指针**：必须锁定具体 `version_id`。
4. **不在本节重讲评分算法**：算法归评分章节。

## 参考资料

- [PostgreSQL 官方文档 · 外键与 ON DELETE 行为](https://www.postgresql.org/docs/current/ddl-constraints.html)
- 本库：[数据治理](/docs/DB/DataGovernance/index.md)、[数据库模式演进](/docs/DB/SchemaEvolution/index.md)
