# 实战：九表三触发器十二断言

这一页把前面六章的判据落成一套**可运行、可证伪**的 SQLite 库：9 张表 + 3 个触发器 + 12 条断言（11 正 + 1 反向探针）。全部在本机实测通过（`RESULT: PASS / 12 passed / 0 failed`、`EXIT=0`）。判据族 `FUX`。

**一句话定位**：**判据要能被机器拦住才算数——泵码倒退、卡透支、卸油超差这三件事，不是写在制度里的，是写在 `RAISE(ABORT)` 里的；而「删掉触发器就会放过」这条反向探针，是唯一能证明拦截真的来自数据库、而不是来自代码里某句 `if` 的办法。**

![实战：9 张表 + 3 个触发器 + 12 条断言](../assets/fu-schema.svg)

## 一、库表全景

::: info 运行环境（非生产压测）
Python 3.13.12 + SQLite 3.50.4，`sqlite3.connect(":memory:")`，`PRAGMA foreign_keys = ON`。DDL 用 `con.executescript()` 一次执行（不要 `split(';')`，触发器体内的分号会被切碎）。脚本不入库，读者在自己的工程里复现。
:::

| 表 | 作用 | 主键 / 唯一键 | 关键 CHECK |
| --- | --- | --- | --- |
| `station` | 站点 | `station_id` | `name`/`region` NOT NULL |
| `tank` | 油罐（含死区） | `tank_id` | `product IN ('92#','95#','0#')`、`capacity_l >= 10000`、`dead_l >= 0` |
| `delivery` | 配送单（出库/卸入/温度） | `delivery_id` | `dispatch_std > 0`、`unload_std > 0`、`temp_c BETWEEN -30 AND 60` |
| `nozzle` | 油枪（挂罐） | `nozzle_id` | `product` 三值 |
| `shift_log` | 班次抄码 | `shift_id` + `UNIQUE(nozzle_id, shift_start)` | `start/end_reading >= 0`、`reset_note` 可空 |
| `tank_day` | 日罐存/泵码/税控 | `(tank_id, biz_date)` | 四个量 `>= 0` |
| `card_account` | 卡账户 | `card_no` | `balance >= 0`、`status IN ('ACTIVE','FROZEN')` |
| `card_txn` | 卡交易 | `txn_id` | `liters > 0`、`amount >= 0` |
| `recon_diff` | 对账差异 | `diff_id` 自增 | `dim IN ('TRANSPORT','RETAIL')`、`shape IN ('SHORT','OVER')` |

```sql [九张表完整 DDL]
PRAGMA foreign_keys = ON;
CREATE TABLE station(
  station_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  region TEXT NOT NULL
);
CREATE TABLE tank(
  tank_id TEXT PRIMARY KEY,
  station_id TEXT NOT NULL REFERENCES station(station_id),
  product TEXT NOT NULL CHECK(product IN ('92#','95#','0#')),
  capacity_l REAL NOT NULL CHECK(capacity_l >= 10000),
  dead_l REAL NOT NULL DEFAULT 600 CHECK(dead_l >= 0)
);
CREATE TABLE delivery(
  delivery_id TEXT PRIMARY KEY,
  tank_id TEXT NOT NULL REFERENCES tank(tank_id),
  deliver_date TEXT NOT NULL,
  dispatch_std REAL NOT NULL CHECK(dispatch_std > 0),
  unload_std REAL NOT NULL CHECK(unload_std > 0),
  temp_c REAL NOT NULL CHECK(temp_c BETWEEN -30 AND 60)
);
CREATE TABLE nozzle(
  nozzle_id TEXT PRIMARY KEY,
  tank_id TEXT NOT NULL REFERENCES tank(tank_id),
  product TEXT NOT NULL CHECK(product IN ('92#','95#','0#'))
);
CREATE TABLE shift_log(
  shift_id TEXT PRIMARY KEY,
  nozzle_id TEXT NOT NULL REFERENCES nozzle(nozzle_id),
  shift_start TEXT NOT NULL,
  start_reading REAL NOT NULL CHECK(start_reading >= 0),
  end_reading REAL NOT NULL CHECK(end_reading >= 0),
  reset_note TEXT,
  UNIQUE(nozzle_id, shift_start)      -- 同枪同班次只能抄一次
);
CREATE TABLE tank_day(
  tank_id TEXT NOT NULL REFERENCES tank(tank_id),
  biz_date TEXT NOT NULL,
  open_std REAL NOT NULL CHECK(open_std >= 0),
  close_std REAL NOT NULL CHECK(close_std >= 0),
  storage_loss_std REAL NOT NULL DEFAULT 0 CHECK(storage_loss_std >= 0),
  pump_std REAL NOT NULL DEFAULT 0 CHECK(pump_std >= 0),
  tax_std REAL NOT NULL DEFAULT 0 CHECK(tax_std >= 0),
  PRIMARY KEY(tank_id, biz_date)
);
CREATE TABLE card_account(
  card_no TEXT PRIMARY KEY,
  balance REAL NOT NULL CHECK(balance >= 0),
  status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE','FROZEN'))
);
CREATE TABLE card_txn(
  txn_id TEXT PRIMARY KEY,
  card_no TEXT NOT NULL REFERENCES card_account(card_no),
  nozzle_id TEXT NOT NULL REFERENCES nozzle(nozzle_id),
  liters REAL NOT NULL CHECK(liters > 0),
  amount REAL NOT NULL CHECK(amount >= 0),
  created_at TEXT NOT NULL
);
CREATE TABLE recon_diff(
  diff_id INTEGER PRIMARY KEY AUTOINCREMENT,
  tank_id TEXT NOT NULL REFERENCES tank(tank_id),
  biz_date TEXT NOT NULL,
  dim TEXT NOT NULL CHECK(dim IN ('TRANSPORT','RETAIL')),
  shape TEXT NOT NULL CHECK(shape IN ('SHORT','OVER')),
  delta_l REAL NOT NULL
);
```

## 二、三个触发器：把三条判据落到数据库

```sql [trg_shift_monotonic 累计量不可倒退]
CREATE TRIGGER trg_shift_monotonic BEFORE INSERT ON shift_log
WHEN NEW.end_reading < NEW.start_reading
BEGIN
  SELECT RAISE(ABORT, 'METER_ROLLBACK');
END;
```

```sql [trg_card_overdraft 卡余额不得为负]
CREATE TRIGGER trg_card_overdraft BEFORE UPDATE OF balance ON card_account
WHEN NEW.balance < 0
BEGIN
  SELECT RAISE(ABORT, 'INSUFFICIENT_BALANCE');
END;
```

```sql [trg_delivery_diff 卸油超 0.30% 自动落差异]
CREATE TRIGGER trg_delivery_diff AFTER INSERT ON delivery
WHEN abs(NEW.unload_std - NEW.dispatch_std) > 0.003 * NEW.dispatch_std
BEGIN
  INSERT INTO recon_diff(tank_id, biz_date, dim, shape, delta_l)
  VALUES(NEW.tank_id, NEW.deliver_date, 'TRANSPORT',
         CASE WHEN NEW.unload_std < NEW.dispatch_std THEN 'SHORT' ELSE 'OVER' END,
         NEW.dispatch_std - NEW.unload_std);
END;
```

三条触发器的分工是「**方向 / 余额 / 差异**」：一个拦物理上不可能（累计倒退），一个拦资金上不允许（透支），一个把超差翻译成可对账的记录（`delta_l` 带符号，`SHORT` 为正、`OVER` 为负）。

C11 的意义在「净额与双向差集同时算出」：只报净额 50 会让人以为只差 50，而双向差集 250 才是问题总量（暴露 20%）。

## 三、12 条断言：11 正 + 1 反向探针

| # | 断言 | 动作 | 期望 | 本机输出 |
| --- | --- | --- | --- | --- |
| C1 | `C1_SCHEMA_9T_3TRG` | 数 `sqlite_master` | 9 表 / 3 触发器 | `tables=9 triggers=3` |
| C2 | `C2_NORMAL_NO_DIFF` | 卸油差 24 L（0.12%） | 不写差异 | `rows=0` |
| C3 | `C3_SHORT_AUTO_RECORD` | 出库 20,000 / 卸入 19,850 | 写 `SHORT` 150 | `('TRANSPORT','SHORT',150.0)` |
| C4 | `C4_OVER_AUTO_RECORD` | 出库 20,000 / 卸入 20,100 | 写 `OVER` −100 | `('TRANSPORT','OVER',-100.0)` |
| C5 | `C5_METER_ROLLBACK_BLOCKED` | 抄码 50,000 → 49,880 | `RAISE ABORT` | `METER_ROLLBACK` |
| C6 | `C6_DUP_SHIFT_UNIQUE` | 同枪同班次插第二条 | 唯一键拒绝 | `UNIQUE(nozzle_id, shift_start)` |
| C7 | `C7_CARD_OVERDRAFT_BLOCKED` | 余额改 −1 | `RAISE ABORT` | `INSUFFICIENT_BALANCE` |
| C8 | `C8_CARD_DEDUCT_OK` | 扣 300（余额 500） | 200.00 | `balance=200.00` |
| C9 | `C9_METER_RESET_ARITH` | 换表：旧末码 50,000 → 新表 0→120 | 增量 120 L，且天真相减 < 0 | `new=120L` |
| C10 | `C10_VAT_SPLIT` | 53,382,017.21 ÷ 1.13 分离 | 不含税 + 税 = 含税 | `excl=47,240,723.19 vat=6,141,294.02` |
| C11 | `C11_NET_VS_GROSS` | 150 与 −100 两条差异 | 净额 50 / 双向 250 / 暴露 20% | `net=50 gross=250 expose=20%` |
| N1 | `N1_REVERSE_NO_TRIGGER_ALLOWS` | 影子库 `DROP TRIGGER trg_shift_monotonic` 后插同一条坏抄码 | **能插进去**（n=1） | `n=1` |

**N1 是本页最重要的一条**：它不是「再测一次拦截」，而是**把拦截拆掉后证明东西确实能进来**——否则 C5 通过也可能只是因为「那张表根本没插进去」（比如 INSERT 语句写错、表名拼错）。N1 用同一份 DDL、同一个连接、同一条 INSERT，唯一差别是 `DROP TRIGGER`，`n=1` 说明：

- 那条坏抄码**本身是合法 SQL**（不是语法错）；
- 拦截**确实来自 `trg_shift_monotonic`**（不是来自 `UNIQUE`、不是来自 `CHECK`）；
- 触发器不是「装饰」——它在挡事。

## 四、三条工程纪律

1. **DDL 用 `con.executescript()` 一次执行**。`split(';')` 会把触发器体 `BEGIN ... END;` 里的分号切开，报 `incomplete input`；SQLite 的 `executescript` 认 `BEGIN ... END`。
2. **`SUM()` 空集返回 `NULL`，不是 0**。对账 SQL 里一律 `COALESCE(SUM(delta_l), 0)`，否则「本月无差异」会得到 `None`，除以 `NULL` 还会静默变 `NULL`。
3. **判定落库，不落应用层**。`METER_ROLLBACK`、`INSUFFICIENT_BALANCE` 都用 `RAISE(ABORT)` 写在触发器里——因为任何绕过应用的导入、补数、DBA 直连，都会绕开应用层的 `if`。**数据库是最后一道、也是唯一绕不过的一道门**。

::: danger 四个易错点（逐条给正确写法）
1. **`executescript` 与 `execute` 混用**。错：`con.execute(DDL)` 一次塞多语句。对：`con.executescript(DDL)`，且 `PRAGMA foreign_keys = ON` 要单独执行（`executescript` 里的 PRAGMA 在事务外可能不生效）。
2. **用 `end − start` 判换表**。错：C9 里把 `120 − 0` 写完就以为过了换表。对：同时断言「天真相减 `new_end − prev_total < 0`」——这证明**天真算法确实会错**，修正才是必要的。
3. **反向探针删表而不是删触发器**。错：影子库 `DROP TABLE shift_log` 再插，那测的是「表不存在」。对：只 `DROP TRIGGER`，同一 DDL、同一 INSERT，`n=1` 才说明问题。
4. **`C3`/`C4` 只断言 shape 不断言 `delta_l`**。错：只查 `shape='SHORT'`。对：同时断言 `delta_l = 150.0` 与 `−100.0`（带符号），否则正负号写反不会被发现。
:::

## 判据族 FUX-A ~ FUX-H（本页 8 条）

本页判据族 `FUX-A` ~ `FUX-H`，共 8 条。定义表如下。

| 编号 | 约定是什么 | 定错了会怎样 | 怎么验证没被破坏 |
| --- | --- | --- | --- |
| `FUX-A` | 9 表 + 3 触发器可由一份 DDL 一次建出 | 少一张表/触发器仍在跑 | C1 数 `sqlite_master` = 9 / 3 |
| `FUX-B` | 差异由触发器落库，不靠应用代码补 | 绕开应用就漏记 | C3/C4 插配送单即自动写差异 |
| `FUX-C` | 累计量倒退、卡透支由 `RAISE(ABORT)` 拦 | 坏数据可入库 | C5/C7 抛 `METER_ROLLBACK`/`INSUFFICIENT_BALANCE` |
| `FUX-D` | 换表回零用 `reset_offset` 而非负增量 | −49,880 当销量 | C9 断言 120 L 且天真相减 < 0 |
| `FUX-E` | 反向探针只拆触发器、不改 SQL | 证明不了拦截来源 | N1 `DROP TRIGGER` 后 n=1 |
| `FUX-F` | 净额与双向在 SQL 里同时算出 | 只报净额 50 | C11 net=50 gross=250 expose=20% |
| `FUX-G` | 空集用 `COALESCE(SUM(),0)`/`NULLIF` 防 NULL 与除零 | 无差异行报错或报 100% | SQL 里 `NULLIF(SUM(ABS()),0)` |
| `FUX-H` | 断言 12 条一次跑完、`EXIT=0` | 失败被跳过仍算过 | 输出 `RESULT: PASS / 12 passed / 0 failed` |

## 五、验证方式

```shell
python3 - << 'PY'
# 与 Practice 脚本同构的最小复跑：建库 -> 三条触发器 -> 12 条断言
import sqlite3
DDL = """
CREATE TABLE shift_log(shift_id TEXT PRIMARY KEY, nozzle_id TEXT, shift_start TEXT,
  start_reading REAL, end_reading REAL, UNIQUE(nozzle_id, shift_start));
CREATE TRIGGER trg_shift_monotonic BEFORE INSERT ON shift_log
WHEN NEW.end_reading < NEW.start_reading
BEGIN SELECT RAISE(ABORT,'METER_ROLLBACK'); END;
"""
con = sqlite3.connect(":memory:"); con.executescript(DDL)
con.execute("INSERT INTO shift_log VALUES('SH-1','N1','2026-06-21T07:00',49900,51000)")
try:
    con.execute("INSERT INTO shift_log VALUES('SH-BAD','N1','2026-06-22T07:00',50000,49880)")
    blocked = False
except sqlite3.IntegrityError as e:
    blocked = 'METER_ROLLBACK' in str(e)
sh = sqlite3.connect(":memory:"); sh.executescript(DDL); sh.execute("DROP TRIGGER trg_shift_monotonic")
sh.execute("INSERT INTO shift_log VALUES('SH-BAD','N1','2026-06-22T07:00',50000,49880)")
print("C5 blocked:", blocked, "| N1 n =", sh.execute("SELECT COUNT(*) FROM shift_log").fetchone()[0])
PY
```

**预期输出**：`C5 blocked: True | N1 n = 1`

完整 12 条断言在 Practice 脚本（不入库）中的输出，与第三列表格逐条一致：

```text
PASS C1_SCHEMA_9T_3TRG tables=9 triggers=3
PASS C11_NET_VS_GROSS net=50 gross=250 expose=20%
PASS N1_REVERSE_NO_TRIGGER_ALLOWS n=1

RESULT: PASS / 12 passed / 0 failed
```

**预期输出**：`RESULT: PASS / 12 passed / 0 failed`、`EXIT=0`。

## 参考资料

- [SQLite 官方文档（触发器、`RAISE()`、`executescript`、`PRAGMA foreign_keys`）](https://www.sqlite.org/lang_createtrigger.html)
- [Python 官方文档（`sqlite3` 模块与 `executescript` 事务行为）](https://docs.python.org/3/library/sqlite3.html)
- [国家市场监督管理总局（JJG 443-2023《燃油加油机检定规程（试行）》）](https://www.samr.gov.cn/)
