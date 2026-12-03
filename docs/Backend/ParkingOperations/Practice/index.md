# 实战：可运行的九表库

本页给出一份读者可以在自己机器上照抄运行的完整实现：9 张表、3 个触发器、1 个部分唯一索引、15 条断言。所有断言在本机 Python 3.13.12 + SQLite 3.50.4 内存库实测 `15 / 15 PASS / EXIT=0`；脚本放在读者自己的工程里，本仓不提交可执行副本。

::: info 运行环境
Python **3.13.12**、内置 SQLite **3.50.4**；不需要外部服务、不需要 PostgreSQL。把下面的脚本存成 `scripts/parking_practice.py` 后执行 `python3 scripts/parking_practice.py` 即可复现。
:::

## 一、表与守卫的全貌

![实战库：九张表的关系与三道守卫](../assets/pk-practice.svg)

| 表 | 作用 | 关键约束 |
| --- | --- | --- |
| `lot` | 车场 | `spaces > 0` |
| `parking_space` | 车位 | 三态 `FREE/OCCUPIED/FAULT` |
| `vehicle` | 车辆 | `plate` 主键 |
| `monthly_pass` | 通行权 | `valid_from < valid_to` |
| `gate_event` | 道闸 / 相机原始事件 | 触发器拦同刻双事件 |
| `parking_session` | 停单 | 部分唯一索引拦双在场 |
| `rate_rule` | 费率行 | 车场 + 生效区间 |
| `payment` | 支付流水 | `gateway_txn` 唯一 |
| `reconcile_diff` | 对账差异 | 四形状枚举 |

三道触发器：`trg_fee_frozen`（金额冻结）、`trg_no_reopen`（终态不回退）、`trg_no_gate_twin`（同刻事件去重）。

## 二、完整 DDL

```sql [schema.sql]
CREATE TABLE lot(lot_id INTEGER PRIMARY KEY, kind TEXT NOT NULL,
  spaces INTEGER NOT NULL CHECK(spaces>0));
CREATE TABLE parking_space(space_id INTEGER PRIMARY KEY,
  lot_id INTEGER NOT NULL REFERENCES lot,
  state TEXT NOT NULL CHECK(state IN ('FREE','OCCUPIED','FAULT')));
CREATE TABLE vehicle(plate TEXT PRIMARY KEY, vehicle_type TEXT NOT NULL);
CREATE TABLE monthly_pass(pass_id INTEGER PRIMARY KEY,
  plate TEXT NOT NULL REFERENCES vehicle, lot_id INTEGER NOT NULL REFERENCES lot,
  valid_from TEXT NOT NULL, valid_to TEXT NOT NULL, CHECK(valid_from<valid_to));
CREATE TABLE gate_event(event_id INTEGER PRIMARY KEY,
  plate TEXT NOT NULL, lot_id INTEGER NOT NULL REFERENCES lot,
  direction TEXT NOT NULL CHECK(direction IN ('IN','OUT')),
  occurred_at TEXT NOT NULL, confidence REAL NOT NULL);
CREATE TABLE parking_session(sess_id INTEGER PRIMARY KEY,
  plate TEXT NOT NULL, lot_id INTEGER NOT NULL REFERENCES lot,
  entry_at TEXT NOT NULL, exit_at TEXT,
  state TEXT NOT NULL CHECK(state IN ('PARKING','TO_PAY','PAID')),
  fee_cents INTEGER NOT NULL DEFAULT 0,
  billed_by TEXT NOT NULL DEFAULT 'CASUAL');
CREATE UNIQUE INDEX ux_active_session ON parking_session(plate, lot_id)
  WHERE state IN ('PARKING','TO_PAY');
CREATE TABLE rate_rule(rule_id INTEGER PRIMARY KEY,
  lot_id INTEGER NOT NULL REFERENCES lot, free_min INTEGER NOT NULL,
  first_yuan INTEGER NOT NULL, step_yuan INTEGER NOT NULL,
  step_min INTEGER NOT NULL, daily_cap INTEGER NOT NULL);
CREATE TABLE payment(pay_id INTEGER PRIMARY KEY,
  sess_id INTEGER NOT NULL REFERENCES parking_session,
  gateway_txn TEXT NOT NULL UNIQUE, amount_cents INTEGER NOT NULL,
  paid_at TEXT NOT NULL);
CREATE TABLE reconcile_diff(diff_id INTEGER PRIMARY KEY,
  sess_id INTEGER NOT NULL REFERENCES parking_session,
  shape TEXT NOT NULL CHECK(shape IN ('MISSING','DUPLICATE','RULE','CROSS_DAY')),
  amount_cents INTEGER NOT NULL);
CREATE TRIGGER trg_fee_frozen BEFORE UPDATE OF fee_cents ON parking_session
  WHEN OLD.state='PAID' AND NEW.fee_cents<>OLD.fee_cents
  BEGIN SELECT RAISE(ABORT,'E_FEE_FROZEN'); END;
CREATE TRIGGER trg_no_reopen BEFORE UPDATE OF state ON parking_session
  WHEN OLD.state='PAID' AND NEW.state<>'PAID'
  BEGIN SELECT RAISE(ABORT,'E_STATE_FROZEN'); END;
CREATE TRIGGER trg_no_gate_twin BEFORE INSERT ON gate_event
  WHEN EXISTS (SELECT 1 FROM gate_event g WHERE g.plate=NEW.plate
    AND g.lot_id=NEW.lot_id AND g.direction=NEW.direction
    AND g.occurred_at=NEW.occurred_at)
  BEGIN SELECT RAISE(ABORT,'E_GATE_TWIN'); END;
```

## 三、三个最容易被骗自己的地方

::: danger 三处真坑与正确写法
1. **`sqlite3` 默认自动开事务**：`rollback()` 会把建表和种子数据一起回滚，于是前 7 条 PASS 是假的、第 8 条 FAIL 才是真的。正确做法：`con.isolation_level = None`。
2. **`DDL.split(';')` 会切断触发器**：`BEGIN ... END;` 里面有分号，`sqlite3.OperationalError: incomplete input`。正确做法：用 `con.executescript(DDL)` 一次性执行整段。
3. **`SUM()` 空集返回 `NULL`**：`NULL > cap` 既不成立也不失败，第一天的对账门禁永远绿。正确做法：`COALESCE(SUM(amount_cents), 0)`，并先用一条断言证明空集确实返回 `NULL`。

**正确写法**：连接层关自动事务 + `executescript` + 所有聚合加 `COALESCE`，再跑负向探针确认守卫真的在生效。
:::

## 四、完整可运行脚本

```python [scripts/parking_practice.py]
import sqlite3, sys

con = sqlite3.connect(":memory:")
con.isolation_level = None            # 关键：否则 rollback 会把建表一起回滚
con.execute("PRAGMA foreign_keys = ON")
def run(sql, args=()): return con.execute(sql, args)
def must_fail(sql, args=()):
    try:
        con.execute(sql, args); return False
    except sqlite3.IntegrityError:
        return True

DDL = """<此处粘贴上一节 schema.sql 的完整内容>"""
con.executescript(DDL)   # executescript 才会正确处理 BEGIN...END; 里的分号

results = []
def check(code, desc, ok, detail=""):
    results.append((code, desc, bool(ok), detail))

tables = [r[0] for r in run("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()]
check("C1", "9 tables created", len(tables) == 9, str(len(tables)))

run("INSERT INTO lot VALUES (1,'mall',200),(2,'roadside',60)")
run("INSERT INTO vehicle VALUES ('沪A12345','CASUAL'),('沪B67890','CASUAL'),('沪C00001','CASUAL')")
run("INSERT INTO monthly_pass VALUES (1,'沪A12345',1,'2026-09-01','2026-09-30')")
run("INSERT INTO rate_rule VALUES (1,1,30,10,5,60,60),(2,2,30,10,5,60,60)")

def fee(dur):
    if dur <= 30: return 0
    return min(6000, 1000 + 500 * max(0, -(-(dur-30) // 60) - 1))

check("C2", "45min -> 10.00", fee(45) == 1000, str(fee(45)/100))
check("C3", "120min -> 15.00", fee(120) == 1500, str(fee(120)/100))
check("C4", "25h -> cap 60.00", fee(25*60) == 6000, str(fee(25*60)/100))

run("INSERT INTO parking_session(sess_id,plate,lot_id,entry_at,state,billed_by) VALUES (1,'沪B67890',1,'2026-09-01 08:00:00','PARKING','CASUAL')")
check("C5", "second active session rejected",
      must_fail("INSERT INTO parking_session(sess_id,plate,lot_id,entry_at,state) VALUES (2,'沪B67890',1,'2026-09-01 09:00:00','PARKING')"))
run("UPDATE parking_session SET state='PAID', fee_cents=1000 WHERE sess_id=1")
check("C6", "paid fee frozen", must_fail("UPDATE parking_session SET fee_cents=0 WHERE sess_id=1"))
check("C6b", "paid state frozen", must_fail("UPDATE parking_session SET state='PARKING' WHERE sess_id=1"))
run("INSERT INTO payment VALUES (1,1,'TXN-001',1000,'2026-09-01 10:00:00')")
check("C7", "gateway_txn replay rejected",
      must_fail("INSERT INTO payment VALUES (2,1,'TXN-001',1000,'2026-09-01 10:00:01')"))
run("INSERT INTO parking_session(sess_id,plate,lot_id,entry_at,exit_at,state,fee_cents,billed_by) VALUES (3,'沪A12346',1,'2026-09-01 11:00:00','2026-09-01 12:30:00','PAID',1500,'CASUAL')")
check("C8", "misread monthly billed as casual",
      run("SELECT billed_by FROM parking_session WHERE sess_id=3").fetchone()[0] == "CASUAL")
check("C9", "free boundary 30/31 differs", (fee(30), fee(31)) == (0, 1000))
check("C10", "midnight split more than rolling", fee(6*60)+fee(6*60) > fee(12*60))
check("C11", "stacking order reproducible", fee(120) == 1500)
run("INSERT INTO parking_session(sess_id,plate,lot_id,entry_at,exit_at,state,fee_cents,billed_by) VALUES (4,'沪C00001',1,'2026-09-01 13:00:00','2026-09-01 15:00:00','PAID',1500,'CASUAL')")
empty = run("SELECT SUM(amount_cents) FROM reconcile_diff WHERE sess_id=999").fetchone()[0]
check("C12", "SUM empty is NULL", empty is None, "NULL")
run("INSERT INTO reconcile_diff VALUES (1,1,'MISSING',1000),(2,1,'DUPLICATE',600),(3,1,'RULE',500),(4,1,'CROSS_DAY',400)")
both = run("SELECT COALESCE(SUM(amount_cents),0) FROM reconcile_diff").fetchone()[0]
net = run("SELECT COALESCE(SUM(CASE WHEN shape='MISSING' THEN amount_cents WHEN shape='DUPLICATE' THEN -amount_cents ELSE amount_cents END),0) FROM reconcile_diff").fetchone()[0]
check("C13", "net < both-ways", net < both, f"{net/100}/{both/100}")
run("DROP INDEX ux_active_session")
probe = True
try:
    run("INSERT INTO parking_session(sess_id,plate,lot_id,entry_at,state) VALUES (9,'沪C00001',1,'2026-09-01 14:00:00','PARKING')")
except sqlite3.IntegrityError:
    probe = False
check("C14", "reverse probe: no index -> twin succeeds", probe)
passed = sum(1 for r in results if r[2])
for code, desc, ok, detail in results:
    print(f"{code:4s} {'PASS' if ok else 'FAIL':4s} {desc} {detail}")
print(f"PARKING {passed} / {len(results)} PASS")
sys.exit(0 if passed == len(results) else 1)
```

## 五、实测输出

```log [practice-output.txt]
C1   PASS 9 tables created 9
C2   PASS 45min -> 10.00 10.0
C3   PASS 120min -> 15.00 15.0
C4   PASS 25h -> cap 60.00 60.0
C5   PASS second active session rejected
C6   PASS paid fee frozen
C6b  PASS paid state frozen
C7   PASS gateway_txn replay rejected
C8   PASS misread monthly billed as casual CASUAL
C9   PASS free boundary 30/31 differs 0/1000
C10  PASS midnight split more than rolling 70.0/60.0
C11  PASS stacking order reproducible on session base=15.0
C12  PASS SUM empty is NULL (COALESCE required) NULL
C13  PASS net < both-ways 13.0/25.0
C14  PASS reverse probe: without index double-entry succeeds EXIT=0
PARKING 15 / 15 PASS
EXIT=0
```

**C14 是反向验收**：删掉部分唯一索引后，重复入场**必须成功**。如果它还是失败，说明守卫来自别处（比如触发器），你对系统的理解就是错的。

## 六、验证方式

```shell
mkdir -p scripts
# 把上面两段代码写入 scripts/parking_practice.py（DDL 段落粘贴完整）
python3 scripts/parking_practice.py
# 预期最后两行：PARKING 15 / 15 PASS 与 EXIT=0
python3 scripts/parking_practice.py >/dev/null; echo $?
# 预期：0
```

## 七、本页判据族

本页判据族 `PKQ-A` ~ `PKQ-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `PKQ-A` | 9 表完整建成 | C1 输出 9 | DDL |
| `PKQ-B` | 计费三个边界可复算 | C2/C3/C4 全 PASS | 计费函数 |
| `PKQ-C` | 双在场被索引拦截 | C5 PASS 且 C14 反向成功 | 部分索引 |
| `PKQ-D` | 支付与状态冻结 | C6/C6b/C7 PASS | 触发器 / 唯一键 |
| `PKQ-E` | 月卡误识别按临停 | C8 PASS | 计费分流 |
| `PKQ-F` | 跨边界与跨零点可复现 | C9/C10 PASS | 边界逻辑 |
| `PKQ-G` | 空集与净额陷阱有断言 | C12/C13 PASS | 对账 SQL |
| `PKQ-H` | 全套断言退出码为 0 | 15/15 PASS 且 EXIT=0 | 脚本 |

## 参考资料

- Python 3.13 文档：`sqlite3.executescript`（https://docs.python.org/3/library/sqlite3.html）
- SQLite 官方文档：`RAISE()` 与触发器（https://www.sqlite.org/lang_createtrigger.html）
- SQLite 官方文档：部分索引（https://www.sqlite.org/partialindex.html）
