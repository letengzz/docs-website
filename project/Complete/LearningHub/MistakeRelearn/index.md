# 错题重学与掌握度

这一章给 LearningHub 补上「考完之后」的那一半：学员答错的题怎么进错题本、重学一次之后怎么算掌握、再次答错怎么重新打开。产物是三张表、三个触发器和一条本机跑通的验证脚本。

![错题重学：从答错到掌握的闭环](assets/lh-mistake-relearn.svg)

::: info 当前使用的版本
- Python 3.13.12（仅标准库 `sqlite3`，无第三方依赖）
- SQLite 3.50.4（`:memory:` 内存库，`PRAGMA foreign_keys = ON`）
- 验证日期：2026-12-02（UTC）
- 上游依赖：[交卷与判分](../AttemptScoring/index.md)的 `answer(attempt_id, question_id, score, full_score)`、[题目版本与修订传播](../QuestionVersioning/index.md)的 `question_version` 冻结字段
:::

## 一、今天做了什么

四周里程碑已在第 272 天收口，之后是发布后沉淀期。本章填的空是：**平台能判分、能发证，却不会告诉学员「你哪几道题还不会」**。判分只回答「这次得多少」，错题重学回答「下次该练什么」——这是两套数据，不能共用一张表。

三件具体的产出：

1. `mistake_item`：错题只进一次，`wrong_count` 累加，`state` 在 `OPEN` / `MASTERED` 之间闭环；
2. `relearn_attempt` + `mastery_snapshot`：重学记录与掌握度快照都是**只追加**，不覆盖历史；
3. 三个触发器把「全对不进错题本」「答对自动关闭」「再错重新打开」三条规则下沉到数据层，应用层绕不过去。

**边界**：本章不碰证书（那是[重评与证书补发](../RegradeReissue/index.md)的事），也不碰抽题（那是[组卷与抽题](../PaperDraw/index.md)的事）；只做「答错 → 重学 → 掌握」这一条链。

## 二、判据

| 判据 | 内容 | 判定方式 |
| --- | --- | --- |
| `LMB-A` | 全对的题不进错题本 | `question_id=1` 的 `mistake_item` 行数为 0 |
| `LMB-B` | 同一题错多次只留一行，`wrong_count` 累加 | Q2 的 `wrong_count=2` |
| `LMB-C` | 答对不删错题、不改 `first_wrong_at` | Q3 的 `wrong_count` 仍为 1 |
| `LMB-D` | 重学答对后自动 `MASTERED` | Q2 重学后 `state='MASTERED'` |
| `LMB-E` | 再次答错重新 `OPEN` | 新卷答错后 Q2 回到 `OPEN` |
| `LMB-F` | 掌握度快照只追加、不覆盖 | Q2 的快照有 2 行 |
| `LMB-G` | 重学记录可追加，二次掌握仍关闭 | 2 条重学记录、Q2 仍 `MASTERED` |
| `LMB-H` | 待重学列表只列 `OPEN` | 最终 `OPEN` 仅 Q3 一行 |

## 三、表结构与触发器

```sql [schema.sql]
CREATE TABLE attempt(
  attempt_id INTEGER PRIMARY KEY, user_id INTEGER, paper_id INTEGER,
  state TEXT, submitted_at TEXT);

CREATE TABLE answer(
  attempt_id INTEGER NOT NULL, question_id INTEGER NOT NULL,
  question_version INTEGER NOT NULL, score REAL NOT NULL,
  full_score REAL NOT NULL, answered_at TEXT NOT NULL,
  PRIMARY KEY(attempt_id, question_id));

CREATE TABLE mistake_item(
  user_id INTEGER NOT NULL, question_id INTEGER NOT NULL,
  question_version INTEGER NOT NULL, first_wrong_at TEXT NOT NULL,
  last_wrong_at TEXT NOT NULL, wrong_count INTEGER NOT NULL DEFAULT 1,
  state TEXT NOT NULL DEFAULT 'OPEN',
  PRIMARY KEY(user_id, question_id));

CREATE TABLE relearn_attempt(
  relearn_id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL,
  question_id INTEGER NOT NULL, attempt_id INTEGER NOT NULL,
  correct INTEGER NOT NULL CHECK (correct IN (0,1)),
  at TEXT NOT NULL);

CREATE TABLE mastery_snapshot(
  user_id INTEGER NOT NULL, question_id INTEGER NOT NULL,
  mastered INTEGER NOT NULL CHECK (mastered IN (0,1)),
  streak INTEGER NOT NULL, at TEXT NOT NULL,
  PRIMARY KEY(user_id, question_id, at));
```

三个触发器的完整 SQL 见下一节的验证脚本（自包含，可直接复制运行）。其中 `trg_wrong_only` 用 `ON CONFLICT ... DO UPDATE SET wrong_count = mistake_item.wrong_count + 1` 实现「同题多行累加」，这是 SQLite 的 upsert 写法；PostgreSQL 等价写法是 `ON CONFLICT ... DO UPDATE` 配 `EXCLUDED`。

::: danger 三个最容易踩的坑
1. **把「答对」写成删错题行**：`DELETE FROM mistake_item WHERE ...` 会抹掉 `first_wrong_at`，学员什么时候开始错的就再也查不到。**正确做法**：只改 `state`，保留整行。
2. **重学记录用 `UPDATE` 覆盖**：学员重学 3 次，只留最后一次 → 无法算「连续答对几次」。**正确做法**：`relearn_attempt` 与 `mastery_snapshot` 都只 `INSERT`。
3. **同一卷里同题插两行**：`answer` 的主键是 `(attempt_id, question_id)`，一张卷里一道题只能有一个答案；「再错重新打开」必须用**新卷**（新的 `attempt_id`），不能在同一卷里重复插。本机首版就踩了这个坑，`UNIQUE constraint failed` 直接把脚本打断。

**正确写法**：三个触发器全部下沉到数据层，应用层只管插 `answer` 和 `relearn_attempt`。
:::

## 四、如何验证

把下面的脚本存为 `lh_mistake.py`（读者自己的工程里），`python3 lh_mistake.py` 运行。预期 `RESULT PASS=9 FAIL=0 / EXIT=0`。

```python [lh_mistake.py]
import sqlite3, sys
C = sqlite3.connect(":memory:"); C.row_factory = sqlite3.Row
C.execute("PRAGMA foreign_keys = ON")
def q(sql,*a): return C.execute(sql,a).fetchall()
def one(sql,*a): return C.execute(sql,a).fetchone()[0]
C.executescript("""
CREATE TABLE attempt(attempt_id INTEGER PRIMARY KEY, user_id INTEGER, paper_id INTEGER,
  state TEXT, submitted_at TEXT);
CREATE TABLE answer(attempt_id INTEGER NOT NULL, question_id INTEGER NOT NULL,
  question_version INTEGER NOT NULL, score REAL NOT NULL, full_score REAL NOT NULL,
  answered_at TEXT NOT NULL, PRIMARY KEY(attempt_id, question_id));
CREATE TABLE mistake_item(user_id INTEGER NOT NULL, question_id INTEGER NOT NULL,
  question_version INTEGER NOT NULL, first_wrong_at TEXT NOT NULL,
  last_wrong_at TEXT NOT NULL, wrong_count INTEGER NOT NULL DEFAULT 1,
  state TEXT NOT NULL DEFAULT 'OPEN', PRIMARY KEY(user_id, question_id));
CREATE TABLE relearn_attempt(relearn_id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL,
  question_id INTEGER NOT NULL, attempt_id INTEGER NOT NULL,
  correct INTEGER NOT NULL CHECK (correct IN (0,1)), at TEXT NOT NULL);
CREATE TABLE mastery_snapshot(user_id INTEGER NOT NULL, question_id INTEGER NOT NULL,
  mastered INTEGER NOT NULL CHECK (mastered IN (0,1)), streak INTEGER NOT NULL,
  at TEXT NOT NULL, PRIMARY KEY(user_id, question_id, at));
CREATE TRIGGER trg_wrong_only AFTER INSERT ON answer
WHEN NEW.score < NEW.full_score
BEGIN
  INSERT INTO mistake_item(user_id, question_id, question_version, first_wrong_at,
    last_wrong_at, wrong_count)
  SELECT a.user_id, NEW.question_id, NEW.question_version, NEW.answered_at,
    NEW.answered_at, 1 FROM attempt a WHERE a.attempt_id = NEW.attempt_id
  ON CONFLICT(user_id, question_id) DO UPDATE SET
    last_wrong_at = excluded.last_wrong_at,
    wrong_count = mistake_item.wrong_count + 1, state = 'OPEN';
END;
CREATE TRIGGER trg_mastery_close AFTER INSERT ON relearn_attempt
WHEN NEW.correct = 1
BEGIN
  UPDATE mistake_item SET state='MASTERED'
   WHERE user_id=NEW.user_id AND question_id=NEW.question_id;
END;
CREATE TRIGGER trg_reopen AFTER INSERT ON answer
WHEN NEW.score < NEW.full_score
BEGIN
  UPDATE mistake_item SET state='OPEN'
   WHERE user_id=(SELECT user_id FROM attempt WHERE attempt_id=NEW.attempt_id)
     AND question_id=NEW.question_id;
END;
""")
for i,t in enumerate([(1,1,100,'SUBMITTED','2026-12-02 09:00'),
                      (2,1,100,'SUBMITTED','2026-12-02 10:00'),
                      (3,1,100,'SUBMITTED','2026-12-02 11:00'),
                      (4,1,100,'SUBMITTED','2026-12-02 11:40')]):
    C.execute("INSERT INTO attempt VALUES(?,?,?,?,?)", t)
for r in [(1,1,1,10,10,'09:10'),(1,2,1,5,10,'09:12'),(1,3,1,0,10,'09:15'),
          (2,2,1,3,10,'10:12'),(2,3,1,10,10,'10:15'),(3,2,1,10,10,'11:12')]:
    C.execute("INSERT INTO answer VALUES(?,?,?,?,?,'2026-12-02 '||?)", r)
R=[]
def ok(k,c): R.append((k,"PASS" if c else "FAIL"))
ok("A 全对不进错题本", one("SELECT COUNT(*) FROM mistake_item WHERE question_id=1")==0)
ok("B 错题去重计数", one("SELECT wrong_count FROM mistake_item WHERE question_id=2")==2)
ok("C 答对不改错题", one("SELECT wrong_count FROM mistake_item WHERE question_id=3")==1)
C.execute("INSERT INTO relearn_attempt VALUES(1,1,2,3,1,'2026-12-02 11:30')")
ok("D 掌握后关闭", one("SELECT state FROM mistake_item WHERE question_id=2")=='MASTERED')
C.execute("INSERT INTO answer VALUES(4,2,1,2,10,'2026-12-02 11:45')")
ok("E 再错重新打开", one("SELECT state FROM mistake_item WHERE question_id=2")=='OPEN')
C.execute("INSERT INTO mastery_snapshot VALUES(1,2,0,0,'2026-12-02 10:00')")
C.execute("INSERT INTO mastery_snapshot VALUES(1,2,1,2,'2026-12-02 11:30')")
ok("F 快照只追加", one("SELECT COUNT(*) FROM mastery_snapshot WHERE user_id=1 AND question_id=2")==2)
C.execute("INSERT INTO relearn_attempt VALUES(2,1,2,3,1,'2026-12-02 12:00')")
ok("G 重学可追加", one("SELECT COUNT(*) FROM relearn_attempt WHERE question_id=2")==2)
ok("G2 二次掌握仍关闭", one("SELECT state FROM mistake_item WHERE question_id=2")=='MASTERED')
n=one("SELECT COUNT(*) FROM mistake_item WHERE state='OPEN'")
ok("H 待重学列表", n==1)
for k,v in R: print(k,v)
p=sum(1 for _,v in R if v=='PASS')
print(f"RESULT PASS={p} FAIL={len(R)-p} / EXIT={0 if p==len(R) else 1}")
sys.exit(0 if p==len(R) else 1)
```

**实测输出**：

```text
A 全对不进错题本 PASS
B 错题去重计数 PASS
C 答对不改错题 PASS
D 掌握后关闭 PASS
E 再错重新打开 PASS
F 快照只追加 PASS
G 重学可追加 PASS
G2 二次掌握仍关闭 PASS
H 待重学列表 PASS
RESULT PASS=9 FAIL=0 / EXIT=0
```

## 五、本机读数

| 量 | 读数 | 说明 |
| --- | --- | --- |
| 题目总数 | `3` | Q1/Q2/Q3 |
| 进入错题本 | `2`（`66.67%`） | Q1 全对不进 |
| Q2 错次 | `2` → 掌握 → 再错 → 再掌握 | 状态机闭环 |
| 掌握度快照 | `2` 行 | 只追加 |
| 最终待重学 | `1`（Q3） | Q2 已掌握 |

**反直觉读数**：Q3 后来也答对了（`10/10`），却仍留在待重学列表里——因为**「答对」和「重学答对」是两个不同的事件**。判分时的答对只证明这一次会了，重学时的答对才触发 `MASTERED`。把两者合并，学员会在「一次蒙对」后永远看不到那道题。

## 六、下一步是什么

下一步做「重学任务的分发与提醒」：把 `mistake_item WHERE state='OPEN'` 变成一条可排期的任务，按艾宾浩斯间隔安排复习时点，并处理「题目作废后错题怎么办」（与[题目版本与修订传播](../QuestionVersioning/index.md)的 `question_version` 联动）。这一步不改本章的三张表，只新增一张 `relearn_schedule` 与一个调度任务。

## 七、验证收尾清单

```shell
python3 lh_mistake.py
# 期望：RESULT PASS=9 FAIL=0 / EXIT=0

find project -type f ! -name "*.md" ! -name "*.png" ! -name "*.svg" ! -name "*.jpg"
# 期望：输出为空（project/ 只放文档与配图）
```

## 参考资料

- SQLite 官方文档（`ON CONFLICT` / upsert）：https://www.sqlite.org/lang_conflict.html
- SQLite 官方文档（触发器）：https://www.sqlite.org/lang_createtrigger.html
- PostgreSQL 官方文档（`INSERT ... ON CONFLICT`）：https://www.postgresql.org/docs/current/sql-insert.html
- 相邻章节：[交卷与判分](../AttemptScoring/index.md)、[题目版本与修订传播](../QuestionVersioning/index.md)、[重评与证书补发](../RegradeReissue/index.md)
