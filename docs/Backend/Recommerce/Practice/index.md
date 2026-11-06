# 实战：十张表、四个触发器、十八条断言

这一页把前面八页的结论压成一份**能直接跑起来的最小库**：11 张表、4 个触发器、1 个视图、18 条断言（9 正 9 负）。全部代码在本机 Python 3.13.12 + SQLite 3.50.4 上实测通过，`EXIT=0`。

![十张表与四个触发器](../assets/rc-practice.svg)

::: tip 为什么要「负向断言」
正向断言证明「正确的能进去」，负向断言证明「错误的进不去」。只写正向的系统，约束是装饰品——你永远不知道触发器到底有没有生效。本页 18 条里有一半是负向的，它们各自对应一个真实事故。
:::

## 一、建库

```sql
-- 1. 型号与基准价：基准价按 A 档、无扣减，是全库唯一的「外部输入」
CREATE TABLE model(
  model_code TEXT PRIMARY KEY,
  name       TEXT NOT NULL,
  new_price  INTEGER NOT NULL CHECK (new_price > 0),
  base_price INTEGER NOT NULL CHECK (base_price > 0)
);

-- 2. 设备：一物一码，所有业务的主语
CREATE TABLE device(
  sn           TEXT PRIMARY KEY,
  model_code   TEXT NOT NULL REFERENCES model(model_code),
  intake_at    TEXT NOT NULL,
  channel      TEXT NOT NULL CHECK (channel IN ('STORE','DOOR','MAIL','TRADE_IN')),
  state        TEXT NOT NULL DEFAULT 'QUOTED'
               CHECK (state IN ('QUOTED','INSPECTED','SETTLED','REFURB','LISTED','SOLD','SCRAP','RETURNED')),
  grade        TEXT CHECK (grade IN ('A','B','C','D')),
  cost         INTEGER NOT NULL DEFAULT 0,
  lock_hit     INTEGER NOT NULL DEFAULT 0 CHECK (lock_hit IN (0,1)),
  wipe_ok      INTEGER NOT NULL DEFAULT 0 CHECK (wipe_ok IN (0,1))   -- 默认 0，见 RCZ-A
);

-- 3. 报价：只增不改，改价开新单
CREATE TABLE quote(
  quote_no   INTEGER PRIMARY KEY,
  sn         TEXT NOT NULL REFERENCES device(sn),
  amount     INTEGER NOT NULL CHECK (amount >= 0),
  grade_seen TEXT NOT NULL CHECK (grade_seen IN ('A','B','C','D')),
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  state      TEXT NOT NULL DEFAULT 'OPEN' CHECK (state IN ('OPEN','USED','EXPIRED')),
  UNIQUE (sn, created_at)
);

-- 4. 报价的四项扣减：可归因的关键
CREATE TABLE quote_deduction(
  quote_no INTEGER NOT NULL REFERENCES quote(quote_no),
  item     TEXT NOT NULL CHECK (item IN ('SCREEN','BATTERY','FUNCTION','COSMETIC')),
  amount   INTEGER NOT NULL CHECK (amount >= 0),
  PRIMARY KEY (quote_no, item)
);

-- 5. 质检：档位 + 人 + 时间，三个都不可空
CREATE TABLE inspection(
  insp_no    INTEGER PRIMARY KEY,
  sn         TEXT NOT NULL REFERENCES device(sn),
  grade_real TEXT NOT NULL CHECK (grade_real IN ('A','B','C','D')),
  inspector  TEXT NOT NULL,
  done_at    TEXT NOT NULL,
  note       TEXT
);

-- 6. 结算：一台一次
CREATE TABLE settlement(
  settle_no   INTEGER PRIMARY KEY,
  sn          TEXT NOT NULL REFERENCES device(sn),
  quote_no    INTEGER NOT NULL REFERENCES quote(quote_no),
  amount      INTEGER NOT NULL CHECK (amount >= 0),
  pay_channel TEXT NOT NULL CHECK (pay_channel IN ('CASH','TRANSFER','COUPON')),
  paid_at     TEXT NOT NULL,
  UNIQUE (sn)
);

-- 7. 抵扣券：负债，不是收入
CREATE TABLE coupon(
  coupon_no  TEXT PRIMARY KEY,
  sn         TEXT NOT NULL REFERENCES device(sn),
  face_value INTEGER NOT NULL CHECK (face_value > 0),
  used_on    TEXT,
  expires_at TEXT NOT NULL
);

-- 8. 翻新工单：三种结局
CREATE TABLE refurb_order(
  order_no   INTEGER PRIMARY KEY,
  sn         TEXT NOT NULL REFERENCES device(sn),
  parts_cost INTEGER NOT NULL CHECK (parts_cost >= 0),
  labor_min  INTEGER NOT NULL CHECK (labor_min >= 0),
  result     TEXT NOT NULL CHECK (result IN ('GOOD','PARTS','SCRAP')),
  done_at    TEXT
);

-- 9. 上架：一台上架位
CREATE TABLE listing(
  listing_no INTEGER PRIMARY KEY,
  sn         TEXT NOT NULL REFERENCES device(sn),
  price      INTEGER NOT NULL CHECK (price > 0),
  grade      TEXT NOT NULL CHECK (grade IN ('A','B','C','D')),
  state      TEXT NOT NULL DEFAULT 'ON' CHECK (state IN ('ON','OFF','SOLD')),
  listed_at  TEXT NOT NULL,
  UNIQUE (sn)
);

-- 10. 再售：一台只能卖一次
CREATE TABLE sale(
  sale_no       INTEGER PRIMARY KEY,
  sn            TEXT NOT NULL REFERENCES device(sn),
  price         INTEGER NOT NULL CHECK (price > 0),
  warranty_days INTEGER NOT NULL CHECK (warranty_days BETWEEN 0 AND 365),
  sold_at       TEXT NOT NULL,
  UNIQUE (sn)
);

-- 11. 擦除：证据链
CREATE TABLE wipe_log(
  wipe_no INTEGER PRIMARY KEY,
  sn      TEXT NOT NULL REFERENCES device(sn),
  method  TEXT NOT NULL CHECK (method IN ('CRYPTO_ERASE','OVERWRITE','FACTORY')),
  result  TEXT NOT NULL CHECK (result IN ('OK','FAIL')),
  witness TEXT NOT NULL,
  done_at TEXT NOT NULL,
  UNIQUE (sn, done_at)
);
```

## 二、四个触发器

```sql
-- T1 结算不得超过有效报价（注意 COALESCE 哨兵，否则过期报价会被静默放过）
CREATE TRIGGER trg_settle_ceiling BEFORE INSERT ON settlement
BEGIN
  SELECT CASE
    WHEN NEW.amount > COALESCE((SELECT amount FROM quote
        WHERE quote_no = NEW.quote_no AND sn = NEW.sn AND state = 'OPEN'), -1)
    THEN RAISE(ABORT, 'SETTLE_OVER_QUOTE')
  END;
END;

-- T2 带锁或未擦除不可上架（两个独立闸门写在同一个触发器里，报错码分开）
CREATE TRIGGER trg_list_lock BEFORE INSERT ON listing
BEGIN
  SELECT CASE
    WHEN (SELECT lock_hit FROM device WHERE sn = NEW.sn) = 1
    THEN RAISE(ABORT, 'LIST_WITH_ACTIVATION_LOCK')
    WHEN (SELECT wipe_ok FROM device WHERE sn = NEW.sn) = 0
    THEN RAISE(ABORT, 'LIST_WITHOUT_WIPE')
  END;
END;

-- T3 券只能核销一次（判 OLD，不判 NEW，否则换个订单号就能绕过）
CREATE TRIGGER trg_coupon_face BEFORE UPDATE OF used_on ON coupon
BEGIN
  SELECT CASE
    WHEN OLD.used_on IS NOT NULL
    THEN RAISE(ABORT, 'COUPON_REUSE')
  END;
END;

-- T4 成本只增不减
CREATE TRIGGER trg_cost_monotonic BEFORE UPDATE OF cost ON device
BEGIN
  SELECT CASE
    WHEN NEW.cost < OLD.cost THEN RAISE(ABORT, 'COST_DECREASE')
  END;
END;
```

::: danger 三个写触发器时最容易犯的错
1. **`CASE WHEN` 里出现 `NULL` 比较**：`amount > NULL` 是 `UNKNOWN`，`WHEN UNKNOWN` 不触发 —— 必须给哨兵值（`COALESCE(..., -1)`）。
2. **判 `NEW` 不判 `OLD`**：防「重复核销」必须看 `OLD.used_on IS NOT NULL`，看 `NEW = OLD` 只能挡「改成同一个值」。
3. **把两个闸门写成一条 `OR`**：`WHEN a=1 OR b=0 THEN RAISE('BAD')` 报错码只有一个，排障时不知道是锁还是擦除 —— 分成两个 `WHEN`，两个错误码。
:::

## 三、毛利视图

```sql
CREATE VIEW v_device_pnl AS
SELECT d.sn, d.model_code, d.grade, d.cost,
       l.price AS list_price,
       s.price AS sale_price,
       COALESCE(s.price, l.price) - d.cost AS margin,
       ROUND((COALESCE(s.price, l.price) - d.cost) * 100.0 / COALESCE(s.price, l.price), 2) AS margin_pct
FROM device d
LEFT JOIN listing l ON l.sn = d.sn
LEFT JOIN sale s ON s.sn = d.sn;
```

视图的意义是**让「毛利」只有一个定义**。如果每个报表各写一遍 `price - cost`，早晚会出现三个版本的毛利。

## 四、断言：9 正 9 负

| 编号 | 类型 | 断言 | 期望 |
| --- | --- | --- | --- |
| `C1` | 正 | 全流程六态走通 | `state = SOLD` |
| `C2` | 正 | 成本 = 结算 + 翻新 | `2220` |
| `C3` | 正 | 毛利与毛利率 | `730 / 24.75%` |
| `C4` | 正 | 报价四项扣减齐全 | `COUNT = 4` |
| `C5` | 正 | 擦除有见证人 | `witness = 'insp-07'` |
| `C6` | 正 | 有 `sale` 行必为 `SOLD` | `COUNT = 0` |
| `C7` | 正 | 扣减合计 352 / 结算等于报价 | `352` 且两数相等 |
| `C8` | 正 | 库存成本 = 结算 + 翻新 | `1800` |
| `C9` | 正 | 缺扣减项的报价被识别 | `COUNT = 1` |
| `N1` | 负 | 结算超报价 | `SETTLE_OVER_QUOTE` |
| `N2` | 负 | 同一台重复结算 | `UNIQUE settlement.sn` |
| `N3` | 负 | 带激活锁上架 | `LIST_WITH_ACTIVATION_LOCK` |
| `N4` | 负 | 未擦除上架 | `LIST_WITHOUT_WIPE` |
| `N5` | 负 | 同一台卖两次 | `UNIQUE sale.sn` |
| `N6` | 负 | 成本回退 | `COST_DECREASE` |
| `N7` | 负 | 状态值域外 | `CHECK state` |
| `N8` | 负 | 渠道值域外 | `CHECK channel` |
| `N10` | 负 | 抵扣券重复核销 | `COUPON_REUSE` |

> 编号跳过 `N9`：原计划的一条「报价缺扣减项」无法在纯 SQL 层拦截（它是业务闸门，不是约束），改成正向断言 `C9` 用查询识别，编号让位给 `N10`。

## 五、实测输出

```text
== 正例 ==
PASS C1 全流程六态走通
PASS C2 成本 = 结算 + 翻新
PASS C3 毛利 730 / 24.75%  实测 730 / 24.75%
PASS C4 报价四项扣减齐全
PASS C5 擦除有见证人
== 负例：必须被拦住 ==
PASS N1 结算超报价  <- IntegrityError: SETTLE_OVER_QUOTE
PASS N2 同一台重复结算  <- IntegrityError: UNIQUE constraint failed: settlement.sn
PASS N3 带激活锁上架  <- IntegrityError: LIST_WITH_ACTIVATION_LOCK
PASS N4 未擦除上架  <- IntegrityError: LIST_WITHOUT_WIPE
PASS N5 同一台卖两次  <- IntegrityError: UNIQUE constraint failed: sale.sn
PASS N6 成本回退  <- IntegrityError: COST_DECREASE
PASS N7 非法状态跃迁（值域外）  <- IntegrityError: CHECK constraint failed: state IN ('QUOTED','INSPECTED','SETTLED','REFURB','LISTED','SOLD','SCRAP','RETURNED')
PASS N8 渠道值域外  <- IntegrityError: CHECK constraint failed: channel IN ('STORE','DOOR','MAIL','TRADE_IN')
PASS N10 抵扣券重复核销  <- IntegrityError: COUPON_REUSE
== 口径对账 ==
PASS C6 有 sale 行的设备 state 必为 SOLD
PASS C7 扣减四项合计 352 / 结算等于报价 2100
PASS C9 缺扣减项的报价被闸门识别
PASS C8 库存成本 = 结算 + 翻新（未售部分）

FAIL=0
```

退出码 0。样例机器的账：结算 2,100 + 翻新 120 = 成本 2,220；售出 2,950；毛利 **730**，毛利率 **24.75%**。

## 六、三个刻意让步

这份最小库不是生产方案，三处明确让步：

| 让步 | 简化了什么 | 生产上要补什么 |
| --- | --- | --- |
| 单进程 SQLite | 没有并发写入 | 换 PostgreSQL，`settlement` 用 `INSERT ... ON CONFLICT DO NOTHING` + 行锁 |
| 状态用 `CHECK` 不做迁移表 | 只防值域外，不防「跳步」（如 `QUOTED → SOLD`） | 加迁移表或触发器白名单 |
| 无用户表 | 结算只记 `sn`，不记卖给谁 | 加 `seller` 表，身份信息脱敏与留存期管理 |

## 七、四个覆盖不到的缺口

诚实列出这份库证明不了的事：

1. **并发**：两个门店同时给同一台机器结算，靠 `UNIQUE(sn)` 只有一个能成功——但「失败的那一方前端有没有正确提示」不在 SQL 层。
2. **跨表事务**：`INSERT listing` 与 `UPDATE device.state` 必须在同一事务，SQLite 单进程下天然成立，生产上要显式包事务。
3. **金额精度**：全部用整数元，实际有分（角）的报价时要用 `NUMERIC(12,2)` 或整数分。
4. **时间与时区**：全部用 ISO 8601 字符串，没有校验时区；跨时区门店要用 `TIMESTAMPTZ`。

## 八、本页判据族（`RCY-A` ~ `RCY-H`）

| 编号 | 判据 | 判定方式 |
| --- | --- | --- |
| `RCY-A` | 建库脚本一次执行成功，无语法错误 | `python3 rc_practice.py` 首个 `== 正例 ==` 前无异常 |
| `RCY-B` | 11 张表、4 个触发器、1 个视图全部创建 | `SELECT COUNT(*) FROM sqlite_master` 按类型分组 |
| `RCY-C` | 9 条正向断言全部 `PASS` | 输出无 `FAIL` 行 |
| `RCY-D` | 9 条负向断言全部被拦 | 每条都打印 `IntegrityError` 或自定义 `RAISE` |
| `RCY-E` | 退出码为 0 | `echo $?` |
| `RCY-F` | 毛利视图与手算一致 | `margin = 2950 − 2220 = 730` |
| `RCY-G` | 触发器错误码唯一且可读 | 四个码：`SETTLE_OVER_QUOTE` / `LIST_WITH_*` / `COUPON_REUSE` / `COST_DECREASE` |
| `RCY-H` | 让步与缺口在页面上显式列出 | 本文第六、七节存在且非空 |

## 九、验证方式

```shell
cd /tmp && python3 rc_practice.py; echo "EXIT=$?"
```

预期最后两行：

```text
FAIL=0
EXIT=0
```

如果 `EXIT=1`，先看哪一条 `FAIL`：

| 失败项 | 最可能的原因 |
| --- | --- |
| `N1` | 触发器漏了 `COALESCE(..., -1)` |
| `N10` | 触发器判了 `NEW` 而不是 `OLD` |
| `N3` / `N4` | 两个闸门写成了一条 `OR`，第一个条件先命中 |
| `C3` | 成本没算翻新，或毛利率用了未取整的值 |

## 参考资料

- SQLite 官方文档：`CREATE TRIGGER`、`RAISE`、部分唯一索引与 `CHECK` 约束的语义。
- PostgreSQL 官方文档：`ON CONFLICT`、`SERIALIZABLE` 隔离级别与 `SELECT ... FOR UPDATE`——生产环境替换 SQLite 时必读。
- 库内[幂等状态机](../../Backend/IdempotencyStateMachine/IdempotencyKey/index.md)：请求层幂等与单台唯一键的分工，本页只做「单台唯一」，不做「请求幂等」。
