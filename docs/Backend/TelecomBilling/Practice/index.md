# 实战：九表三触发器十二断言

这一页把前面八章的判据落成一套**可运行、可证伪**的 SQLite 库：9 张表 + 3 个触发器 + 12 条断言（11 正 + 1 反向探针）。全部在本机实测通过（`RESULT: PASS / 12 passed / 0 failed`、`EXIT=0`）。判据族 `TBX`。

**一句话定位**：**判据要能被机器拦住才算数——脉冲非 60 倍数、余额被扣穿、差异方向写反这三件事，不是写在规程里的，是写在 `RAISE(ABORT)` 里的；而「删掉触发器就会放过」这条反向探针，是唯一能证明拦截真的来自数据库、而不是来自代码里某句 `if` 的办法。**

![实战：9 张表 + 3 个触发器 + 12 条断言](../assets/tb-schema.svg)

## 一、库表全景

::: info 运行环境（非生产压测）
Python 3.13.12 + SQLite 3.50.4，`sqlite3.connect(":memory:")`，`PRAGMA foreign_keys = ON`。DDL 用 `con.executescript()` 一次执行（不要 `split(';')`，触发器体内的分号会被切碎）。脚本不入库，读者在自己的工程里复现。
:::

| 表 | 作用 | 主键 / 唯一键 | 关键 CHECK |
| --- | --- | --- | --- |
| `subscriber` | 用户（含预付费标记） | `sub_id`、`UNIQUE(msisdn)` | `prepaid IN (0,1)` |
| `plan` | 套餐（每月额度、套外单价） | `plan_id` | `quota_min >= 0`、`over_rate > 0` |
| `cdr_raw` | 交换机原始话单 | `(switch_id, seq_no)` | `dur_s >= 0`、`is_free_short IN (0,1)` |
| `cdr_rated` | 批价后话单（计费秒 + 金额） | `rate_id`、`UNIQUE(switch_id, seq_no)` | `rated_s >= 0`、`amount >= 0` |
| `allowance_ledger` | 套餐 / 结转额度台账 | `entry_id` | `layer` 三值、`CARRY_IN` 必须有 `expire_at` |
| `balance_account` | 余额账户（信用额度 −1.00） | `account_id` | `balance >= -1.00` |
| `balance_txn` | 余额流水（预留 / 回补 / 扣费 / 调整） | `txn_id`、`UNIQUE(switch_id, seq_no, kind)` | `kind` 四值 |
| `bill` | 账期账单（应收 / 实收） | `bill_id`、`UNIQUE(account_id, cycle)` | `ar_amt >= 0`、`collected_amt <= ar_amt` |
| `ra_diff` | 收入保障差异 | `diff_id`、`UNIQUE(shape, ref_key)` | `shape` 四值、`segment` 四值、`amount > 0`、`direction` 两值 |

九张表对应链上的四段：**采集**（`cdr_raw`）、**批价**（`cdr_rated`）、**扣费**（`allowance_ledger` / `balance_account` / `balance_txn`）、**出账与对账**（`bill` / `ra_diff`），`subscriber` 与 `plan` 是两侧的主数据。

```sql [九张表完整 DDL]
PRAGMA foreign_keys = ON;
CREATE TABLE subscriber(
  sub_id TEXT PRIMARY KEY,
  msisdn TEXT NOT NULL UNIQUE,
  plan_id TEXT NOT NULL,
  prepaid INTEGER NOT NULL CHECK(prepaid IN (0,1))
);
CREATE TABLE plan(
  plan_id TEXT PRIMARY KEY,
  quota_min INTEGER NOT NULL CHECK(quota_min >= 0),
  over_rate REAL NOT NULL CHECK(over_rate > 0)
);
CREATE TABLE cdr_raw(
  switch_id TEXT NOT NULL,
  seq_no INTEGER NOT NULL,
  sub_id TEXT NOT NULL,
  start_ts TEXT NOT NULL,
  dur_s INTEGER NOT NULL CHECK(dur_s >= 0),
  is_free_short INTEGER NOT NULL DEFAULT 0 CHECK(is_free_short IN (0,1)),
  PRIMARY KEY(switch_id, seq_no)          -- 采集去重的唯一依据
);
CREATE TABLE cdr_rated(
  rate_id INTEGER PRIMARY KEY AUTOINCREMENT,
  switch_id TEXT NOT NULL,
  seq_no INTEGER NOT NULL,
  sub_id TEXT NOT NULL,
  rated_s INTEGER NOT NULL CHECK(rated_s >= 0),
  amount REAL NOT NULL CHECK(amount >= 0),
  rating_note TEXT,
  UNIQUE(switch_id, seq_no)                -- 同一条话单只能批价一次
);
CREATE TABLE allowance_ledger(
  entry_id INTEGER PRIMARY KEY AUTOINCREMENT,
  account_id TEXT NOT NULL,
  cycle TEXT NOT NULL,
  layer TEXT NOT NULL CHECK(layer IN ('CARRY_IN','PLAN_IN','USAGE')),
  minutes INTEGER NOT NULL CHECK(minutes > 0),
  expire_at TEXT,
  CHECK(layer <> 'CARRY_IN' OR expire_at IS NOT NULL)
);
CREATE TABLE balance_account(
  account_id TEXT PRIMARY KEY,
  balance REAL NOT NULL CHECK(balance >= -1.00)
);
CREATE TABLE balance_txn(
  txn_id INTEGER PRIMARY KEY AUTOINCREMENT,
  account_id TEXT NOT NULL,
  kind TEXT NOT NULL CHECK(kind IN ('RESERVE','REFUND','DEDUCT','ADJUST')),
  amount REAL NOT NULL,
  switch_id TEXT,
  seq_no INTEGER,
  reserve_id TEXT,
  created_at TEXT NOT NULL,
  UNIQUE(switch_id, seq_no, kind)          -- 补扣重投的唯一闸门
);
CREATE TABLE bill(
  bill_id INTEGER PRIMARY KEY AUTOINCREMENT,
  account_id TEXT NOT NULL,
  cycle TEXT NOT NULL,
  ar_amt REAL NOT NULL CHECK(ar_amt >= 0),
  collected_amt REAL NOT NULL DEFAULT 0,
  CHECK(collected_amt <= ar_amt),
  UNIQUE(account_id, cycle)
);
CREATE TABLE ra_diff(
  diff_id INTEGER PRIMARY KEY AUTOINCREMENT,
  biz_date TEXT NOT NULL,
  shape TEXT NOT NULL CHECK(shape IN ('MISS_CDR','DUP_DEDUCT','RATE_ERR','UNBILLED')),
  segment TEXT NOT NULL CHECK(segment IN ('MEDIATION','RATING','CHARGING','BILLING')),
  ref_key TEXT NOT NULL,
  amount REAL NOT NULL CHECK(amount > 0),
  direction TEXT NOT NULL CHECK(direction IN ('SHORT','OVER')),
  created_at TEXT NOT NULL,
  UNIQUE(shape, ref_key)
);
```

## 二、三个触发器：把三条判据落到数据库

```sql [trg_rated_pulse 计费秒必须是 60 秒的整数倍]
CREATE TRIGGER trg_rated_pulse BEFORE INSERT ON cdr_rated
WHEN NEW.rated_s > 0 AND NEW.rated_s % 60 <> 0
BEGIN
  SELECT RAISE(ABORT, 'PULSE_NOT_60');
END;
```

```sql [trg_balance_no_overdraft 余额不得低于 -1.00 元]
CREATE TRIGGER trg_balance_no_overdraft BEFORE UPDATE OF balance ON balance_account
WHEN NEW.balance < -1.00
BEGIN
  SELECT RAISE(ABORT, 'OVERDRAFT_LIMIT');
END;
```

```sql [trg_ra_direction 重复扣费只能记作多收]
CREATE TRIGGER trg_ra_direction BEFORE INSERT ON ra_diff
WHEN (NEW.shape = 'DUP_DEDUCT' AND NEW.direction <> 'OVER')
BEGIN
  SELECT RAISE(ABORT, 'DIRECTION_MISMATCH');
END;
```

三条触发器的分工是「**脉冲 / 余额 / 方向**」：一个拦批价口径写错（`120` 能进、`90` 不能进），一个拦资金被扣穿（余额下限 −1.00 是订阅协议里的信用额度，不是 0），一个拦差异归因写反（重复扣费只可能多收，写成 `SHORT` 会让一份少收的报表看起来更像问题）。

C11 的意义在「净额与双向差集同时算出」：只报净额 −4,948.61 会让人以为问题量就是这么多，而双向差集 6,643.43 才是短收 847.41 与多收 5,796.02 两个方向加起来的总量。

## 三、12 条断言：11 正 + 1 反向探针

| # | 断言 | 动作 | 期望 | 本机输出 |
| --- | --- | --- | --- | --- |
| C1 | `C1_SCHEMA_9T_3TRG` | 数 `sqlite_master` | 9 表 / 3 触发器 | `tables=9 triggers=3` |
| C2 | `C2_PULSE_OK` | 插 `rated_s = 120` | 通过 | `rows=1` |
| C3 | `C3_PULSE_BLOCKED` | 插 `rated_s = 90` | `RAISE ABORT` | `PULSE_NOT_60` |
| C4 | `C4_RAW_DUP_BLOCKED` | 同 `(switch_id, seq_no)` 插第二条 | 唯一键拒绝 | `UNIQUE(switch_id, seq_no)` |
| C5 | `C5_FREE_ZERO_OK` | 插 `rated_s = 0`（3 秒内免费） | 通过（零不是错） | `zero=1` |
| C6 | `C6_DEDUCT_OK` | 余额 10.00 扣 0.60 | 9.40 | `balance=9.40` |
| C7 | `C7_OVERDRAFT_BLOCKED` | 余额改 −1.50 | `RAISE ABORT` | `OVERDRAFT_LIMIT` |
| C8 | `C8_TXN_IDEMPOTENT` | 同 `(SW1, 100, DEDUCT)` 重投 | 唯一键拒绝 | `UNIQUE(switch_id, seq_no, kind)` |
| C9 | `C9_NEG_BILL_BLOCKED` | 账单 `ar_amt = -1` | CHECK 拒绝 | `CHECK(ar_amt >= 0)` |
| C10 | `C10_RA_DIRECTION_BLOCKED` | `DUP_DEDUCT` 写 `SHORT` | `RAISE ABORT` | `DIRECTION_MISMATCH` |
| C11 | `C11_NET_VS_GROSS` | 五行差异（短收 2 行 / 多收 3 行） | 净额 / 双向 / 两个方向 | `short=847.41 over=5796.02 net=-4948.61 gross=6643.43` |
| N1 | `N1_REVERSE_NO_TRIGGER_ALLOWS` | 影子库 `DROP TRIGGER trg_ra_direction` 后插同一条坏差异 | **能插进去**（n=1） | `n=1` |

**N1 是本页最重要的一条**：它不是「再测一次拦截」，而是**把拦截拆掉后证明东西确实能进来**——否则 C10 通过也可能只是因为「那条 INSERT 根本没走到」或「被别的东西拦住了」（比如 UNIQUE、CHECK、外键）。N1 用同一份 DDL、同一个连接、同一条 INSERT，唯一差别是 `DROP TRIGGER`，`n=1` 说明：

- 那条方向写反的差异**本身是合法 SQL**（不是语法错、不是 CHECK 拦的）；
- 拦截**确实来自 `trg_ra_direction`**（不是来自 `UNIQUE(shape, ref_key)` 或其它触发器）；
- 触发器不是「装饰」——它在挡事。

## 四、三条工程纪律

1. **DDL 用 `con.executescript()` 一次执行**。`split(';')` 会把触发器体 `BEGIN ... END;` 里的分号切开，报 `incomplete input`；SQLite 的 `executescript` 认 `BEGIN ... END`。
2. **`SUM()` 空集返回 `NULL`，不是 0**。对账 SQL 里一律 `COALESCE(SUM(amount), 0)`，否则「昨天没有差异」会得到 `None`，再做减法就静默变 `NULL`。
3. **判定落库，不落应用层**。脉冲取整、余额下限、差异方向都用 `RAISE(ABORT)` 写在触发器里——任何绕过应用的补数、重跑、DBA 直连，都会绕开应用层的 `if`。**数据库是最后一道、也是唯一绕不过的一道门**。

::: danger 四个易错点（逐条给正确写法）
1. **`executescript` 与 `execute` 混用**。错：`con.execute(DDL)` 一次塞多语句。对：`con.executescript(DDL)`，且 `PRAGMA foreign_keys = ON` 要单独执行（`executescript` 里的 PRAGMA 在事务外可能不生效）。
2. **把「免费话单」写成 `rated_s = 0` 被 `PULSE_NOT_60` 拦掉**。错：触发器条件只写 `NEW.rated_s % 60 <> 0`，于是 0 也被拦，3 秒内免费话单全批不了价。对：`WHEN NEW.rated_s > 0 AND NEW.rated_s % 60 <> 0`，并用 C5 专门钉住这条。
3. **反向探针删表而不是删触发器**。错：影子库 `DROP TABLE ra_diff` 再插，那测的是「表不存在」。对：只 `DROP TRIGGER`，同一 DDL、同一 INSERT，`n=1` 才说明问题。
4. **`C11` 只算净额不倒查每一行**。错：`SELECT SUM(CASE ...)` 一个数就断言完。对：同时断言短收 847.41、多收 5,796.02、净额 −4,948.61、双向 6,643.43 四个数，否则某个 `ELSE` 分支写反不会被发现。
:::

## 判据族 TBX-A ~ TBX-H（本页 8 条）

本页判据族 `TBX-A` ~ `TBX-H`，共 8 条。定义表如下。

| 编号 | 约定是什么 | 定错了会怎样 | 怎么验证没被破坏 |
| --- | --- | --- | --- |
| `TBX-A` | 9 表 + 3 触发器可由一份 DDL 一次建出 | 少一张表/触发器仍在跑 | C1 数 `sqlite_master` = 9 / 3 |
| `TBX-B` | 脉冲取整在入库时拦，不靠批价程序自觉 | 90 秒的计费秒能进库 | C2/C3 一进一拦，C5 钉住 0 秒合法 |
| `TBX-C` | 余额下限由 `RAISE(ABORT)` 兜底 | 余额可被扣成负数 | C6 扣后 9.40、C7 越界抛 `OVERDRAFT_LIMIT` |
| `TBX-D` | 差异方向与形状绑定由触发器拦 | 重复扣费记成少收 | C10 抛 `DIRECTION_MISMATCH` |
| `TBX-E` | 幂等由唯一键落库（话单、流水各一把） | 重投话单/补扣重复入账 | C4、C8 重投被 `UNIQUE` 拒 |
| `TBX-F` | 反向探针只拆触发器、不改 SQL | 证明不了拦截来源 | N1 `DROP TRIGGER` 后 `n=1` |
| `TBX-G` | 净额与双向在一条 SQL 里同时算出 | 只报净额 −4,948.61 掩盖方向 | C11 `net=-4948.61 gross=6643.43` |
| `TBX-H` | 12 条断言一次跑完、退出码 0 | 失败被跳过仍算过 | 输出 `RESULT: PASS / 12 passed / 0 failed` |

## 五、验证方式

```shell
python3 - << 'PY'
# 与 Practice 脚本同构的最小复跑：建表 -> 脉冲触发器 -> 一进一拦 -> 反向探针
import sqlite3
DDL = """
CREATE TABLE cdr_rated(switch_id TEXT, seq_no INTEGER, rated_s INTEGER,
  PRIMARY KEY(switch_id, seq_no));
CREATE TRIGGER trg_rated_pulse BEFORE INSERT ON cdr_rated
WHEN NEW.rated_s > 0 AND NEW.rated_s % 60 <> 0
BEGIN SELECT RAISE(ABORT, 'PULSE_NOT_60'); END;
"""
con = sqlite3.connect(":memory:"); con.executescript(DDL)
con.execute("INSERT INTO cdr_rated VALUES('SW1', 1, 120)")
try:
    con.execute("INSERT INTO cdr_rated VALUES('SW1', 2, 90)")
    blocked = False
except sqlite3.IntegrityError as e:
    blocked = "PULSE_NOT_60" in str(e)
sh = sqlite3.connect(":memory:"); sh.executescript(DDL); sh.execute("DROP TRIGGER trg_rated_pulse")
sh.execute("INSERT INTO cdr_rated VALUES('SW1', 2, 90)")
n = sh.execute("SELECT COUNT(*) FROM cdr_rated").fetchone()[0]
print("C3 blocked:", blocked, "| N1 n =", n)
PY
```

**预期输出**：`C3 blocked: True | N1 n = 1`

完整 12 条断言在 Practice 脚本（不入库）中的本机实测输出，与第三节表格逐条一致：

```text
PASS C1_SCHEMA_9T_3TRG tables=9 triggers=3
PASS C2_PULSE_OK rows=1
PASS C3_PULSE_BLOCKED PULSE_NOT_60
PASS C4_RAW_DUP_BLOCKED UNIQUE(switch_id, seq_no)
PASS C5_FREE_ZERO_OK zero=1
PASS C6_DEDUCT_OK balance=9.40
PASS C7_OVERDRAFT_BLOCKED OVERDRAFT_LIMIT
PASS C8_TXN_IDEMPOTENT UNIQUE(switch_id, seq_no, kind)
PASS C9_NEG_BILL_BLOCKED CHECK(ar_amt >= 0)
PASS C10_RA_DIRECTION_BLOCKED DIRECTION_MISMATCH
PASS C11_NET_VS_GROSS short=847.41 over=5796.02 net=-4948.61 gross=6643.43
PASS N1_REVERSE_NO_TRIGGER_ALLOWS n=1

RESULT: PASS / 12 passed / 0 failed
```

**预期输出**：`RESULT: PASS / 12 passed / 0 failed`、`EXIT=0`。

## 参考资料

- [SQLite 官方文档（触发器、`RAISE()`、`executescript`、`PRAGMA foreign_keys`）](https://www.sqlite.org/lang_createtrigger.html)
- [Python 官方文档（`sqlite3` 模块与 `executescript` 事务行为）](https://docs.python.org/3/library/sqlite3.html)
- [3GPP TS 32.298（CDR 字段与编码，话单里的 `rated_s` 口径）](https://www.3gpp.org/ftp/Specs/archive/32_series/32.298/)
