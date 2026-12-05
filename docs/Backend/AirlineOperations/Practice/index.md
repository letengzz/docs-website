# 实战：9 表 3 触发器的票务账本

本页给出一份**可本地跑通**的 SQLite 票务账本：9 张表、3 个触发器、1 个部分唯一索引、14 条断言。它把前八章的判据落到 DDL 与约束上，每条断言都对应一个真实业务意图。

## 一、一句话定位

跑到最后应看到 **14/14 PASS、EXIT=0**。这不是「示例代码」，而是把「订座≠出票≠登机≠里程」四个完成、支付幂等、里程双计、对账净额陷阱变成数据库层可执行约束的最小实现。

![9 表关系与判据落点](../assets/av-schema.svg)

## 二、环境与前提

- Python 3.13.12（内置 `sqlite3`）
- SQLite 3.50.4
- 脚本保存在本地（**本仓不提交可执行副本**，按仓库规则只放 Markdown + 配图）

::: danger 一个先于一切配置的坑
连接必须设 `con.isolation_level = None` 关闭 Python `sqlite3` 的隐式事务。否则 `rollback()` 会把建表与种子数据一起回滚，于是「前 7 条 PASS 是假的、第 8 条 FAIL 才是真的」。实测脚本第一行就是关掉它。
:::

## 三、完整 DDL（9 表 + 3 触发器 + 1 部分唯一索引）

```sql
CREATE TABLE flight (
  flight_id INTEGER PRIMARY KEY,
  flight_no TEXT NOT NULL,
  dep_date TEXT NOT NULL,             -- 航季日（本地）
  route TEXT NOT NULL,
  distance_km INTEGER NOT NULL CHECK(distance_km > 0),
  seats INTEGER NOT NULL CHECK(seats > 0),
  oversell_pct REAL NOT NULL DEFAULT 0 CHECK(oversell_pct >= 0 AND oversell_pct <= 0.15)
);
CREATE TABLE pnr (
  pnr_id INTEGER PRIMARY KEY,
  flight_id INTEGER NOT NULL REFERENCES flight(flight_id),
  cabin TEXT NOT NULL CHECK(cabin IN ('Y','B','M','Q','L','U','T')),
  pax_name TEXT NOT NULL,
  created_at TEXT NOT NULL,
  state TEXT NOT NULL DEFAULT 'BOOKED' CHECK(state IN ('BOOKED','TICKETED','CANCELLED'))
);
CREATE TABLE ticket (
  ticket_id INTEGER PRIMARY KEY,
  pnr_id INTEGER NOT NULL UNIQUE REFERENCES pnr(pnr_id),
  fare_basis TEXT NOT NULL,
  base_fare REAL NOT NULL CHECK(base_fare >= 0),
  tax REAL NOT NULL CHECK(tax >= 0),
  fuel REAL NOT NULL CHECK(fuel >= 0),
  total REAL NOT NULL CHECK(total >= 0),
  voided INTEGER NOT NULL DEFAULT 0 CHECK(voided IN (0,1))
);
CREATE TABLE payment (
  pay_id INTEGER PRIMARY KEY,
  ticket_id INTEGER NOT NULL REFERENCES ticket(ticket_id),
  amount REAL NOT NULL,
  channel TEXT NOT NULL,
  idempotency_key TEXT NOT NULL,
  UNIQUE(ticket_id, idempotency_key)
);
CREATE TABLE checkin (
  checkin_id INTEGER PRIMARY KEY,
  ticket_id INTEGER NOT NULL UNIQUE REFERENCES ticket(ticket_id),
  seat_no TEXT,
  checked_at TEXT NOT NULL
);
CREATE TABLE boarding (
  board_id INTEGER PRIMARY KEY,
  ticket_id INTEGER NOT NULL UNIQUE REFERENCES ticket(ticket_id),
  boarded_at TEXT NOT NULL
);
CREATE TABLE ffp_account (
  ffp_id INTEGER PRIMARY KEY,
  pax_name TEXT NOT NULL UNIQUE,
  tier TEXT NOT NULL DEFAULT 'MEMBER'
);
CREATE TABLE mileage_ledger (
  led_id INTEGER PRIMARY KEY,
  ffp_id INTEGER NOT NULL REFERENCES ffp_account(ffp_id),
  ticket_id INTEGER NOT NULL REFERENCES ticket(ticket_id),
  kind TEXT NOT NULL CHECK(kind IN ('EARN','REDEEM','EXPIRE','ADJUST')),
  miles INTEGER NOT NULL CHECK(miles > 0),   -- 方向用 kind 表达，禁止负里程
  source TEXT NOT NULL,               -- OPERATING / MARKETING / MANUAL
  created_at TEXT NOT NULL
);
CREATE TABLE settlement_diff (
  diff_id INTEGER PRIMARY KEY,
  flight_id INTEGER NOT NULL REFERENCES flight(flight_id),
  shape TEXT NOT NULL CHECK(shape IN ('MISSING','DUPLICATE','AMOUNT','TIMING')),
  amount REAL NOT NULL,
  month TEXT NOT NULL,
  resolved INTEGER NOT NULL DEFAULT 0
);

-- 部分唯一索引：同票同来源的 EARN 只允许一条（防同来源双计）
CREATE UNIQUE INDEX ux_earn_once
  ON mileage_ledger(ticket_id, source) WHERE kind = 'EARN';

-- 触发器1：支付金额必须等于票面总额
CREATE TRIGGER trg_pay_amount BEFORE INSERT ON payment
WHEN NEW.amount <> (SELECT total FROM ticket WHERE ticket_id = NEW.ticket_id)
BEGIN
  SELECT RAISE(ABORT, 'E_PAY_AMOUNT_MISMATCH');
END;

-- 触发器2：登机必须先值机
CREATE TRIGGER trg_board_after_checkin BEFORE INSERT ON boarding
WHEN NOT EXISTS (SELECT 1 FROM checkin WHERE ticket_id = NEW.ticket_id)
BEGIN
  SELECT RAISE(ABORT, 'E_BOARD_WITHOUT_CHECKIN');
END;

-- 触发器3：废票不得登机
CREATE TRIGGER trg_no_void_board BEFORE INSERT ON boarding
WHEN EXISTS (SELECT 1 FROM ticket WHERE ticket_id = NEW.ticket_id AND voided = 1)
BEGIN
  SELECT RAISE(ABORT, 'E_VOIDED_TICKET_BOARD');
END;
```

**执行**：`cur.executescript(DDL)` —— 不要按 `;` 切分，否则触发器的 `BEGIN...END;` 会被切断（这是历史专题踩过的坑）。

## 四、14 条断言与实测输出

| 断言 | 意图 | 期望 | 实测 |
| --- | --- | --- | --- |
| C1 | 支付金额≠票面总额 | 报 `E_PAY_AMOUNT_MISMATCH` | PASS |
| C2 | 同票同幂等键重投 | `UNIQUE` 拒绝 | PASS |
| C3 | 未值机先登机 | 报 `E_BOARD_WITHOUT_CHECKIN` | PASS |
| C4 | 已值机正常登机 | 成功 | PASS |
| C5 | 首次里程入账 | 成功 | PASS |
| C6 | 同票同来源双计 | `UNIQUE` 拒绝 | PASS |
| C7 | **反向探针**：换 source 后双计可插入 | 成功（证明拦截来自 source 键） | PASS |
| C8 | 废票登机 | 报 `E_VOIDED_TICKET_BOARD` | PASS |
| C9 | 对账净额≠双向绝对差 | 净 800 / 双向 2,800 | PASS |
| C10 | `SUM()` 空集 | 返回 `NULL` 非 0 | PASS |
| C11 | 实付=票价+税+燃油 | 1200=1000+90+110 | PASS |
| C12 | 超售 >15% | `CHECK` 拒绝 | PASS |
| C13 | 负里程 | `CHECK` 拒绝 | PASS |
| C14 | 正向兑换（REDEEM） | 可多次入账 | PASS |

实测输出（本机 `seed=20261206` 对应脚本）：

```text
PASS C1 支付金额≠票面总额被拦  E_PAY_AMOUNT_MISMATCH
PASS C2 同票同幂等键重放被拦  UNIQUE constraint failed: payment.ticket_id, payment.idempotency_key
PASS C3 未值机先登机被拦  E_BOARD_WITHOUT_CHECKIN
PASS C4 已值机正常登机成功
PASS C5 首次里程入账成功
PASS C6 同票同来源里程双计被拦  UNIQUE constraint failed: mileage_ledger.ticket_id, mileage_ledger.source
PASS C7 反向探针：换来源后双计可插入（证明拦截来自 source 键而非 kind）
PASS C8 废票登机被拦  E_VOIDED_TICKET_BOARD
PASS C9 对账净额 800.0 ≠ 双向绝对差 2800.0（净额只暴露 28.6%）
PASS C10 SUM() 空集返回 NULL 而非 0  value=None
PASS C11 实付=票价+税+燃油（1200.00=1000.00+90.00+110.00）
PASS C12 超售超过 15% 被 CHECK 拦  CHECK constraint failed: oversell_pct >= 0 AND oversell_pct <= 0.15
PASS C13 负里程被 CHECK 拦（方向用 kind 表示）  CHECK constraint failed: miles > 0
PASS C14 正向兑换（REDEEM）可入账  OK

结果：14/14 PASS
```

## 五、三处返工记录（真实踩坑）

1. **C13 首版失败**：DDL 里 `miles` 没有 CHECK，负里程插入成功，13/14 PASS。补上 `CHECK(miles > 0)` 并改写断言后 14/14。**教训：断言要测数据库约束，不是测「业务上不应该」。**
2. **C9 口径**：净额 800 是「漏 + 金额差 − 重复 − 跨期」的结果，双向 2,800 是四形状绝对值之和——只有分列四项才有意义，塞成一个 `amount` 字段就丢了方向。
3. **反向探针 C7 不可省**：如果只测 C6（拦），无法区分「拦截来自 source 键」还是「拦截来自 ticket 键」。C7 用「换 source 必须能插入」证明键的粒度正确——这是所有唯一索引断言的标准写法。

## 六、方言坑（换 PostgreSQL 必改）

| SQLite 写法 | PostgreSQL 等价 | 注意 |
| --- | --- | --- |
| `RAISE(ABORT, 'msg')` | `RAISE EXCEPTION 'msg'` | 触发器语法不同 |
| `datetime('now')` | `NOW()` | 时区语义不同 |
| `INTEGER PRIMARY KEY` | `GENERATED ALWAYS AS IDENTITY` | 自增语法不同 |
| `UNIQUE ... WHERE` | 部分唯一索引同样支持 | PG 9.0+ 支持 |

## 七、本页判据族

本页判据族 `AVX-A` ~ `AVX-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `AVX-A` | 9 表 DDL 完整 | 每张表有主键与 CHECK | 三、节 |
| `AVX-B` | 3 触发器齐备 | 金额/前置/废票三个触发器 | 三、节 |
| `AVX-C` | 部分唯一索引 | `ux_earn_once ... WHERE kind='EARN'` | 三、节 |
| `AVX-D` | 14 条断言全 PASS | 输出含 `14/14 PASS` | 四、节 |
| `AVX-E` | 反向探针存在 | C7 证明拦截来自 source 键 | 四、五节 |
| `AVX-F` | 三处返工记录 | 负里程/净额口径/反向探针各一条 | 五、节 |
| `AVX-G` | 方言坑表给出 | SQLite↔PG 四项对照 | 六、节 |
| `AVX-H` | 退出码可验证 | `echo EXIT=$?` 预期 0 | 七、节 |

## 八、验证方式（三条命令）

```shell
# 1. 四口径读数
python3 av_measure.py | sed -n '/四口径/,/身份/p'

# 2. 断言全绿
python3 av_practice.py; echo "EXIT=$?"   # 14/14 PASS、EXIT=0

# 3. 判据前缀无撞号（仓库根目录）
grep -roh 'AV[OSRTCPMBXQ]-[A-H]' docs project | sort | uniq -c | head
```

## 九、下一步

- 两代分销的版本目录 → [LegacyGDS](../LegacyGDS/index.md) / [ModernNDC](../ModernNDC/index.md)
- 常见问题 → [FAQ](../FAQ/index.md)

## 参考资料

- SQLite, *CREATE TRIGGER* — https://www.sqlite.org/lang_createtrigger.html
- PostgreSQL, *Partial Indexes* — https://www.postgresql.org/docs/current/indexes-partial.html
