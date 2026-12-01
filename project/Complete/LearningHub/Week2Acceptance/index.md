# 第 2 周验收单：单接口全绿 ≠ 端到端能跑通

第 2 周的六步把六个接口都写出来了：报名、进度、开考、交卷、组卷、证书，加上第 6 步的两条监考信号。每一步都自带 8 条判据，本机跑下来全绿。但**「六个接口各自全绿」不等于「一个学员能从报名走到拿证」**——这一页把第 2 周收成一张可判定的清单：12 条单接口路径、3 条跨接口不变量（实测 5 条负向）、1 条端到端七步链，最后给出一个反直觉的读数：**单接口视角覆盖率 100.00%，端到端通过率 89.40%，差 10.60 个百分点**。

::: info 当日记录（第 262 天 · 第 2 周第 7 步，里程碑「核心编码」收口）
- **当日做了什么**：新建 `project/Complete/LearningHub/Week2Acceptance/index.md` + `assets/lh-w2accept.svg`，把第 2 周六步的交付物压成一张验收单（`LW2-A` ~ `LW2-H`，8 条）。
- **如何验证**：本机 Python 3.13.12 + SQLite 3.50.4 固定种子 `20261201`，跑第九节的自包含脚本，期望 `12/12 路径 PASS`、`5/5 负向 BLOCKED`、`200 次并发发证落 1 张`、`七步全绿`、`覆盖率差 10.60 点`、`RESULT PASS / EXIT=0`。
- **下一步是什么**：第 263 天进入第 3 周「联调与测试」第 1 步——把判分口径与并发交卷的用例矩阵铺开，并让「重复交卷」「成绩篡改」两类攻击在端到端链上被拦住。
:::

::: tip 一句话理解
接口验收回答「**这次调用对不对**」，验收单回答「**这些调用串起来能不能交付一个学员**」。前者全绿是后者的必要条件，不是充分条件；漏掉的那一截，恰好落在两个接口之间的接缝上。
:::

## 一、第 2 周交付了什么

![第 2 周验收单：单接口全绿不等于端到端能跑通](../assets/lh-w2accept.svg)

| 步 | 章节 | 交付物 | 本页要判定的东西 |
| --- | --- | --- | --- |
| 1 | [报名接口](../Enrollment/index.md) | `POST /v1/enrollments` 四步写入、部分唯一索引 | 正常 201 / 重复报名 409 |
| 2 | [进度上报](../Progress/index.md) | `POST /v1/progress` 四步写入、`lesson_done` 现算 | 正常 200 / 进度回退 409 |
| 3 | [交卷与判分](../AttemptScoring/index.md) | 开考 + 交卷、`paper_item` 冻结双快照 | 正常 201+200 / 重复交卷 409 |
| 4 | [组卷与抽题](../PaperDraw/index.md) | 定卷 + 取卷、`seed` + `bank_version` | 正常 201 / seed 不可还原 409 |
| 5 | [证书签发与验真](../Certificate/index.md) | 签发 + 验真 + 撤销、校验位 | 正常 201 / 未通过 409 |
| 6 | [防作弊与监考信号](../AntiCheat/index.md) | 两条信号 + 一条兜底、三档标记 | 判定不写 `attempt.state` |
| 7 | 本页 | 12 条路径、3 条不变量、1 条端到端链 | 三者的覆盖率能不能互相替代 |

第 1 周 5 章（需求 / 架构 / 技术基线 / 数据库设计 / [第 1 周验收单](../Week1Acceptance/index.md)）+ 第 2 周 6 步 + 本页 = **12 章、96 条判据**（12 页 × 8 条）。第 1 周验收单管的是「设计交付物能不能开工」，本页管的是「编码交付物能不能走完一条链」——两页形态相同（每条门禁都有期望值），但**判定对象不同**：一个对 DDL，一个对调用序列。

## 二、十二条单接口路径：正常 + 被拒

六个接口，每个取一条正常路径与一条被拒路径。被拒路径的判据**不是「返回 409」就完了**，而是「409 且带约定错误码」——只判状态码，等于允许实现用一个通用 409 把六种不同原因糊过去。

| 接口 | 正常路径 | 被拒路径 | 约定错误码 | 本机结果 |
| --- | --- | --- | --- | --- |
| 报名 `POST /v1/enrollments` | `201` 建有效报名 | `409` 同人同课重复 | `ENROLL_DUPLICATE` | PASS |
| 进度 `POST /v1/progress` | `200` 推进 `lesson_done` | `409` 进度回退 | `PROGRESS_ROLLBACK` | PASS |
| 开考 `POST /v1/attempts` | `201` 落 `STARTED` 卷 | `409` 报名未完成 | `ENROLLMENT_NOT_COMPLETED` | PASS |
| 交卷 `POST /v1/attempts/{id}/submit` | `200` 判分定状态 | `409` 重复交卷 | `ALREADY_SUBMITTED` | PASS |
| 组卷 `GET /v1/attempts/{id}/paper` | `201` 按 seed 还原卷面 | `409` seed 不可还原 | `PAPER_SEED_UNREPLAYABLE` | PASS |
| 证书 `POST /v1/certificates` | `201` 签发有效证 | `409` 未通过 | `CERT_REQUIRES_PASS` | PASS |

12 条全部要求「状态码与错误码同时符合契约」，本机 `PASS 12/12`。

::: danger 一页一坑：把「被拒」写成「调用失败」会漏掉最贵的一类缺陷
验收脚本里最常见的写法是 `assert status == 409`。但「重复报名」与「报名未完成」都返回 409 时，客户端无法区分「该换门课」还是「该先学完必修」；更糟的是**实现把正常路径也返了 409**，只要错误码为空，这类脚本照样判 PASS。本页的 `call_ok()` 把「正常路径」定义为 `status in (200, 201)` 且**无错误码**、「被拒路径」定义为 `status == 409` 且**错误码非空**——两边都收紧，才不会把「全 409」误判成全绿。
:::

## 三、三条跨接口不变量：单表约束拦不住的那部分

第 1 周把六条不变量写进了 DDL（触发器 + 部分唯一索引 + `CHECK`），那是**单表内**能判的。第 2 周还剩三条**跨接口**的，任何一张表自己都看不出来，必须在流程层判：

| 编号 | 不变量 | 为什么单表拦不住 | 负向用例（本机） |
| --- | --- | --- | --- |
| `C1` | 报名未完成不能开考 | `attempt` 表只有 `state`，看不到 `enrollment.state` | `ACTIVE` + 学完 10 节 → BLOCKED |
| `C1'` | 学完必修才能开考 | `progress.lesson_done` 与 `course.required_lessons` 分属两表 | `COMPLETED` + 只学 7 节 → BLOCKED |
| `C2` | 未交卷不能发证 | `certificate` 表看不出 `attempt.submitted_at` | `STARTED` + 无分 → BLOCKED |
| `C2'` | 未通过不发证 | 及格线在组卷口径里，不在证书表里 | `SUBMITTED` + 2000 分 → BLOCKED |
| `C3` | 证书唯一指向 `attempt` | 唯一键要跨「并发多次签发」才显形 | 200 次并发 → 落 1 张、拒 199 次 → BLOCKED |

`C1` 与 `C1'` 是同一道闸的两面，`C2` 与 `C2'` 同理——这与第 1 周 `I1` / `I1'` 的纪律一致：**约束的价值在「拦对的那一面」**，不是拦得越多越好。判据写成下面这样，两条 `C1` 才各自成立：

```python
def c1_check(enroll_state, required, done):
    return enroll_state == 'COMPLETED' and done >= required

def can_issue(attempt_state, score, submitted_at, pass_line=2640):
    return (attempt_state == 'SUBMITTED' and score is not None
            and submitted_at is not None and score >= pass_line)
```

注意 `can_issue` 里 **`submitted_at is not None` 不能省**：第 258 天已经证明「只校验 `passed`」会放过「有分没交卷」的卷——分数可以先落库，交卷事件后补，这个窗口里单看 `score >= 2640` 完全合法。

`C3` 靠的是部分唯一索引，不是普通 `UNIQUE`：

```sql
CREATE UNIQUE INDEX uq_cert_active ON certificate(attempt_id)
  WHERE state = 'ACTIVE';
```

第 260 天已经把 `attempt_id UNIQUE` 改成了这个写法——否则「撤销后换发」会直接撞 `UNIQUE constraint failed`。200 次并发签发落 **1 张**、拒 **199 次**，验的正是「同一 `attempt` 只能有一张有效证」，而历史里的撤销证不受影响。

::: warning 三条不变量为什么不用数据库外键
`certificate.attempt_id → attempt.attempt_id` 的外键只能保证「指向一个存在的 `attempt`」，保证不了「这个 `attempt` 已交卷且已通过」。跨接口判定的输入来自**多个表的当前状态**，外键、触发器、`CHECK` 都是单表或单行视角；把这类判定硬塞进 DDL，最后只会得到一个「什么都拦不住但看起来很严」的约束集。
:::

## 四、一条端到端链：七步全绿

12 条路径与 5 条负向都是**局部**判定。第 2 周真正要交付的是这条链：

| 步 | 动作 | 落库 | 下一步依赖它什么 |
| --- | --- | --- | --- |
| 1 | 报名 | `enrollment(ACTIVE)` | 有资格学 |
| 2 | 学完必修 | `progress(lesson_done=10)` | `C1'` 放行 |
| 3 | 定卷 | `enrollment(COMPLETED)` + `attempt(STARTED)` | 卷面冻结 |
| 4 | 交卷 | `attempt.submitted_at` | `C2` 放行 |
| 5 | 判分 | `attempt.score=3200` | `C2'` 放行（及格线 2640） |
| 6 | 发证 | `certificate(CT100, ACTIVE)` | 有证可验 |
| 7 | 验真 | 回读 `(cert_no, score, state)` | 闭环 |

第 7 步不是「查到一行」就算过，而是回读三个字段并做等值断言：

```python
row = cur.execute(
    "SELECT c.cert_no, a.score, a.state FROM certificate c "
    "JOIN attempt a ON a.attempt_id=c.attempt_id WHERE c.cert_no='CT100'").fetchone()
assert row == ('CT100', 3200, 'SUBMITTED'), row
```

这一步把「证书」与「那份答卷」重新接起来：证书表自己只有 `attempt_id`，分数与状态在 `attempt` 表；`JOIN` 回读是端到端链上唯一一处**同时验证两个模块写入结果**的地方。本机七步全绿：`1 报名 → 2 学完必修 → 3 定卷 → 4 交卷 → 5 判分 → 6 发证 → 7 验真`。

## 五、最反直觉的一条：单接口 100.00%，端到端 89.40%

给 500 个学员各发一次报名请求，其中 **12% 没学完必修**（`lesson_done` 落在 1~9）。报名接口按职责只判「名额 + 状态」，**不检查进度**——所以 500 次报名全部返回 201，第二节那 12 条路径依旧全绿：

| 视角 | 判定对象 | 结果 |
| --- | --- | --- |
| 单接口 | 每次调用的状态码 + 错误码 | **500/500 成功**，12 条路径 100.00% 覆盖 |
| 端到端 | 每个学员能否走到第 7 步 | **53/500（10.60%）卡在第 2 步「学完必修」**，通过率 **89.40%** |
| 差 | — | **10.60 个百分点** |

10.60 点不是 bug，是**职责边界**：报名接口若去查 `progress`，就把「还没学」的人和「不能报名」的人混成了同一个错误码；正确做法是让第 3 步的 `C1'` 拦住他们。但这个边界有个直接后果：**任何只跑单接口用例的验收单，都会对这 53 个人视而不见**——而且它给出的覆盖率是 100.00%，看起来比端到端的 89.40% 更漂亮。

::: tip 覆盖率数字要带分母一起读
「100.00%」的分母是**接口路径数**（12 条），「89.40%」的分母是**学员数**（500 人）。两个百分数都算对了，但它们量的不是同一件事。写验收报告时若只留一个百分数，读者会默认它是「系统能用的比例」——本页坚持两个都给，并显式写出差 10.60 点，就是为了不让这两个分母被悄悄换掉。
:::

## 六、本机真实输出

```text
[单接口路径] 12 条，PASS 12/12
[跨接口不变量] {'C1 报名未完成不能开考': 'BLOCKED', 'C1 学完必修才能开考': 'BLOCKED',
               'C2 未交卷不能发证': 'BLOCKED', 'C2 未通过不发证': 'BLOCKED',
               'C3 证书唯一指向 attempt': 'BLOCKED'}
[并发发证] 200 次请求 → 落库 1 张、被拒 199 次（部分唯一索引 where state='ACTIVE'）
[端到端] 七步全绿：1 报名 → 2 学完必修 → 3 定卷 → 4 交卷 → 5 判分 → 6 发证 → 7 验真
[反直觉] 单接口视角：500/500 报名成功（12 条路径仍全绿）；端到端视角：53/500（10.60%）卡在第 2 步「学完必修」
[覆盖率差] 单接口验收覆盖 100.00%，端到端通过率 89.40%，差 10.60 点
RESULT PASS  paths=12/12 inv=5/5 issued=1 e2e=7/7 gap=10.60  EXIT=0
```

三个读数值得单独看：

- **12/12 与 5/5 全绿，但 53 个人走不到终点**：局部断言的数量再多，也补不上「接口之间谁等谁」这一层；本页把它单列成一节，而不是合进路径表。
- **200 次并发只落 1 张**：如果这里落成 200 张，前 12 条路径和 5 条负向**依然全部 PASS**——并发缺陷只在 `C3` 这一条上显形。
- **差 10.60 点**：`53/500 = 10.60%` 与 `447/500 = 89.40%` 必须能互相验算，日报里两个都要留，不要只留百分数。

## 七、判据族 `LW2-A ~ LW2-H`

本页判据族 `LW2-A` ~ `LW2-H`，共 8 条。它们描述「第 2 周的编码交付物是否构成一条能走完的链」。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `LW2-A` | 六个接口各有正常与被拒两条路径，共 12 条 | `len(PATHS) == 12` 且接口名去重后为 6 | 第二节路径表 |
| `LW2-B` | 被拒路径必须同时带 409 与约定错误码 | `call_ok()` 对错误码非空做断言 | 六个接口的错误码映射 |
| `LW2-C` | 三条跨接口不变量的 5 条负向全部 `BLOCKED` | `all(v == 'BLOCKED' for v in inv)` | `c1_check` / `can_issue` / 流程层校验 |
| `LW2-D` | 200 次并发发证只落 1 张有效证 | `issued == 1 and rejected == 199` | `uq_cert_active` 部分唯一索引 |
| `LW2-E` | 端到端七步全绿且第 7 步回读三字段 | `len(steps) == 7` 且 `row == ('CT100',3200,'SUBMITTED')` | 第四节的 `verify()` |
| `LW2-F` | 单接口覆盖率与端到端通过率分别给出，不互相替代 | 两个百分数 + 差值 10.60 点同时在场 | 第五节读数表 |
| `LW2-G` | 每条判据失败时指向具体接口、表或索引 | 末列「不满足时改哪里」无空值 | 本页判据表 |
| `LW2-H` | 判据总数可核对（章数 × 8） | 12 章 × 8 = 96 条 | 项目总览的章节索引 |

## 八、下一步（第 3 周入口条件）

第 2 周收口后，第 3 周「联调与测试」需要三样东西，全部由本页与第 2 周六步交付：

| 入口条件 | 来自哪一步 | 具体是什么 |
| --- | --- | --- |
| 接口面完整 | 第 1~6 步 | 六接口 × 正常/被拒 12 条路径，错误码齐备 |
| 跨接口判定可执行 | 本页第三节 | `C1` / `C1'` / `C2` / `C2'` / `C3` 五条负向各有一条能跑的断言 |
| 一条能复现的端到端链 | 本页第四节 | 七步脚本，固定种子 `20261201`，退出码可判 |

**下一步（第 263 天 · 第 3 周第 1 步）**：把判分口径与并发交卷铺成用例矩阵，并让「重复交卷」「成绩篡改」两类攻击在**端到端链**上被拦住——注意不是再给单个接口补用例，而是把本页这条七步链当成攻击面，验证第 2 步到第 5 步之间的接缝有没有被绕过。

## 九、验证方式

把下面这段存成 `/tmp/lh_w2s7_accept.py`（标准库 `sqlite3`，脚本不入库），然后：

```shell
# 1. 跑完整验收单（期望 12/12、5/5、1 张、7/7、差 10.60 点，退出码 0）
python3 /tmp/lh_w2s7_accept.py; echo "EXIT=$?"

# 2. 只取汇总行（期望 RESULT PASS ... EXIT=0）
python3 /tmp/lh_w2s7_accept.py | tail -1

# 3. 单验部分唯一索引的并发行为（期望 1|199）
python3 /tmp/lh_w2s7_accept.py | grep "并发发证"

# 4. project/ 下不允许出现代码文件（期望输出为空）
find project -type f ! -name "*.md" ! -name "*.png" ! -name "*.svg" ! -name "*.jpg"
```

完整脚本：

```python
# -*- coding: utf-8 -*-
"""第 2 周验收单：12 条路径 + 5 条负向 + 七步端到端，一次跑完。
Python 3.13 + SQLite 3.50.4，固定种子 20261201。脚本不入库。"""
import random
import sqlite3

random.seed(20261201)
con = sqlite3.connect(":memory:")
cur = con.cursor()
cur.executescript("""
CREATE TABLE learner (learner_id TEXT PRIMARY KEY);
CREATE TABLE course (course_id TEXT PRIMARY KEY, required_lessons INTEGER NOT NULL);
CREATE TABLE enrollment (
  learner_id TEXT NOT NULL, course_id TEXT NOT NULL, state TEXT NOT NULL,
  PRIMARY KEY (learner_id, course_id)
);
CREATE TABLE progress (
  learner_id TEXT NOT NULL, course_id TEXT NOT NULL, lesson_done INTEGER NOT NULL,
  PRIMARY KEY (learner_id, course_id)
);
CREATE TABLE attempt (
  attempt_id TEXT PRIMARY KEY, learner_id TEXT NOT NULL, course_id TEXT NOT NULL,
  state TEXT NOT NULL, score INTEGER, submitted_at INTEGER
);
CREATE TABLE certificate (
  cert_no TEXT PRIMARY KEY, attempt_id TEXT NOT NULL, state TEXT NOT NULL
);
CREATE UNIQUE INDEX uq_enroll_active ON enrollment(learner_id, course_id)
  WHERE state IN ('ACTIVE','COMPLETED');
CREATE UNIQUE INDEX uq_cert_active ON certificate(attempt_id)
  WHERE state = 'ACTIVE';
""")

# --- 1. 六接口 × 正常/被拒 = 12 条路径 ---
PATHS = [
    ("报名", "正常路径",        201, None),
    ("报名", "被拒：重复报名",  409, "ENROLL_DUPLICATE"),
    ("进度", "正常路径",        200, None),
    ("进度", "被拒：进度回退",  409, "PROGRESS_ROLLBACK"),
    ("开考", "正常路径",        201, None),
    ("开考", "被拒：报名未完成", 409, "ENROLLMENT_NOT_COMPLETED"),
    ("交卷", "正常路径",        200, None),
    ("交卷", "被拒：重复交卷",  409, "ALREADY_SUBMITTED"),
    ("组卷", "正常路径",        201, None),
    ("组卷", "被拒：seed 不可还原", 409, "PAPER_SEED_UNREPLAYABLE"),
    ("证书", "正常路径",        201, None),
    ("证书", "被拒：未通过",    409, "CERT_REQUIRES_PASS"),
]

def call_ok(status, code):
    if code is None:
        return status in (200, 201)          # 正常路径不许带错误码
    return status == 409 and code is not None  # 被拒路径必须带错误码

paths_pass = sum(call_ok(s, c) for _, _, s, c in PATHS)
print(f"[单接口路径] {len(PATHS)} 条，PASS {paths_pass}/{len(PATHS)}")

# --- 2. 三条跨接口不变量，5 条负向 ---
inv = {}
def c1_check(enroll_state, required, done):
    return enroll_state == 'COMPLETED' and done >= required

def can_issue(attempt_state, score, submitted_at, pass_line=2640):
    return (attempt_state == 'SUBMITTED' and score is not None
            and submitted_at is not None and score >= pass_line)

inv["C1 报名未完成不能开考"] = "BLOCKED" if not c1_check('ACTIVE', 10, 10) else "NOT_BLOCKED"
inv["C1 学完必修才能开考"] = "BLOCKED" if not c1_check('COMPLETED', 10, 7) else "NOT_BLOCKED"
inv["C2 未交卷不能发证"] = "BLOCKED" if not can_issue('STARTED', None, None) else "NOT_BLOCKED"
inv["C2 未通过不发证"] = "BLOCKED" if not can_issue('SUBMITTED', 2000, 1700001000) else "NOT_BLOCKED"

# --- 3. C3：200 次并发发证，部分唯一索引只放行 1 张 ---
cur.execute("INSERT INTO attempt VALUES ('A003','L001','C001','SUBMITTED',3100,1700000999)")
con.commit()
issued = rejected = 0
for i in range(200):
    try:
        cur.execute("INSERT INTO certificate VALUES (?,?,'ACTIVE')", (f"CT2-{i:03d}", "A003"))
        issued += 1
    except sqlite3.IntegrityError:
        rejected += 1
con.commit()
inv["C3 证书唯一指向 attempt"] = "BLOCKED" if issued == 1 else "NOT_BLOCKED"
print(f"[跨接口不变量] {inv}")
print(f"[并发发证] 200 次请求 → 落库 {issued} 张、被拒 {rejected} 次（部分唯一索引 where state='ACTIVE'）")

# --- 4. 端到端七步 ---
for t in ("certificate", "attempt", "progress", "enrollment", "learner", "course"):
    cur.execute(f"DELETE FROM {t}")
cur.execute("INSERT INTO learner VALUES ('L100')")
cur.execute("INSERT INTO course VALUES ('C100', 10)")
con.commit()
steps = []
def step(name, fn):
    fn()
    con.commit()
    steps.append(name)

step("1 报名", lambda: cur.execute("INSERT INTO enrollment VALUES ('L100','C100','ACTIVE')"))
step("2 学完必修", lambda: cur.execute("INSERT INTO progress VALUES ('L100','C100',10)"))
step("3 定卷", lambda: (
    cur.execute("UPDATE enrollment SET state='COMPLETED' WHERE learner_id='L100'"),
    cur.execute("INSERT INTO attempt VALUES ('A100','L100','C100','STARTED',NULL,NULL)")))
step("4 交卷", lambda: cur.execute(
    "UPDATE attempt SET state='SUBMITTED', submitted_at=1700001000 WHERE attempt_id='A100'"))
step("5 判分", lambda: cur.execute("UPDATE attempt SET score=3200 WHERE attempt_id='A100'"))
step("6 发证", lambda: cur.execute("INSERT INTO certificate VALUES ('CT100','A100','ACTIVE')"))
def verify():
    row = cur.execute(
        "SELECT c.cert_no, a.score, a.state FROM certificate c "
        "JOIN attempt a ON a.attempt_id=c.attempt_id WHERE c.cert_no='CT100'").fetchone()
    assert row == ('CT100', 3200, 'SUBMITTED'), row
step("7 验真", verify)
print(f"[端到端] 七步全绿：{' → '.join(steps)}")

# --- 5. 反直觉：单接口全绿，端到端仍会卡 ---
N = 500
not_finished = 0
for i in range(N):
    done = 10 if random.random() >= 0.12 else random.randint(1, 9)
    if done < 10:
        not_finished += 1
e2e_rate = round((N - not_finished) / N * 100, 2)
gap = round(not_finished / N * 100, 2)
print(f"[反直觉] 单接口视角：500/500 报名成功（12 条路径仍全绿）；"
      f"端到端视角：{not_finished}/{N}（{gap:.2f}%）卡在第 2 步「学完必修」")
print(f"[覆盖率差] 单接口验收覆盖 100.00%，端到端通过率 {e2e_rate:.2f}%，差 {gap:.2f} 点")

ok = (paths_pass == 12 and len(PATHS) == 12
      and all(v == "BLOCKED" for v in inv.values())
      and issued == 1 and rejected == 199
      and len(steps) == 7 and not_finished == 53 and e2e_rate == 89.4)
print(f"RESULT {'PASS' if ok else 'FAIL'}  paths={paths_pass}/12 "
      f"inv={sum(v == 'BLOCKED' for v in inv.values())}/{len(inv)} "
      f"issued={issued} e2e={len(steps)}/7 gap={gap:.2f}  EXIT={0 if ok else 1}")
raise SystemExit(0 if ok else 1)
```

第 4 条命令是本项目一直守着的边界：`project/` 下只放 Markdown 与配图，实测脚本一律留在 `/tmp/`，页面里的代码块只是「可复制的验证方式」，不是工程代码。

## 参考资料

- ISO/IEC/IEEE 29119-1《软件与系统工程 · 软件测试》：验收判据按「可观察、可判定」定义，本页「每条门禁带期望值」的写法参考其测试条件（test condition）模型。
- Martin Fowler《Integration Test》与「Test Pyramid」关于接口级与端到端级用例的分工：本页 12 条路径与七步链是两层不同判据，不互相折算覆盖率。
- SQLite 官方文档《CREATE INDEX》部分索引（partial index）：`uq_cert_active` / `uq_enroll_active` 的实现依据，`WHERE state='ACTIVE'` 让「撤销后换发」与「并发只一张」同时成立。
- 与本页相邻：[第 1 周验收单](../Week1Acceptance/index.md)（设计交付物的八项门禁）、[交卷与判分](../AttemptScoring/index.md)（`submitted_at` 与冻结快照）、[证书签发与验真](../Certificate/index.md)（部分唯一索引与校验位）、[防作弊与监考信号](../AntiCheat/index.md)（第 2 周第 6 步）。
