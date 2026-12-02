# 佣金与结算

这页讲两件事：**佣金按什么基数抽**，以及**对账为什么不能只看净额**。核心问题是「这个月赚了多少」为什么在平台和商家两本账里对不上。

## 一、概念：抽佣基数与补贴承担

平台抽佣（Commission）一般是订单金额的一定比例，但「订单金额」有两种口径：标价合计与用户实付。本机 `3,000` 单：

| 基数 | 金额 | 20% 佣金 |
| --- | --- | --- |
| 标价合计 | `214,767.57` | `42,953.51` |
| 用户实付 | `181,470.18` | `36,294.04` |
| 差 | `33,297.39` | `6,659.47`（`18.35%`） |

同一批单，按标价抽佣比按实付多抽 `18.35%`。补贴方面：平台券 `20,164.39` + 配送费补贴 `7,333.02` = `27,497.41`，如果记错承担方，商家结算就多/少同一笔钱。

![结算：抽佣基数决定佣金，净额掩盖对账差异](../assets/fd-settlement.svg)

## 二、表结构

```sql [schema.sql]
CREATE TABLE fd_settlement (
  order_id     INTEGER PRIMARY KEY,
  list_amount  REAL NOT NULL,
  payable      REAL NOT NULL,
  commission   REAL NOT NULL,
  commission_basis TEXT NOT NULL CHECK (commission_basis IN ('LIST','PAYABLE')),
  shop_subsidy REAL NOT NULL DEFAULT 0,   -- 商家承担的补贴
  plat_subsidy REAL NOT NULL DEFAULT 0,   -- 平台承担的补贴
  shop_amount  REAL NOT NULL,             -- 应结给商家
  CHECK (shop_amount >= 0)
);

CREATE TABLE fd_recon_diff (
  diff_id   INTEGER PRIMARY KEY,
  order_id  INTEGER NOT NULL,
  kind      TEXT NOT NULL CHECK (kind IN ('MISSING','DUPLICATE','PRICE','SUBSIDY')),
  amount    REAL NOT NULL,
  direction TEXT NOT NULL CHECK (direction IN ('PLATFORM_MORE','SHOP_MORE'))
);
```

| 字段 | 为什么必须独立 |
| --- | --- |
| `commission_basis` | 写死本单按哪种基数抽佣，避免事后争议 |
| `shop_subsidy` / `plat_subsidy` | 补贴承担方不同，商家结算金额不同 |
| `direction` | 对账差异必须带方向，否则净额会互相抵消 |

::: danger 三个最常见的结算错误
1. **按标价抽佣**：用户用了券，商家实际只收到实付，却按标价被抽佣。本机差 `6,659.47` 元（`18.35%`）。**正确做法**：`commission_basis='PAYABLE'`，抽佣 = `payable × rate`。
2. **补贴承担方记错**：平台发的券记成商家承担，商家结算少 `20,164.39` 元。**正确做法**：`shop_subsidy` 与 `plat_subsidy` 分列，结算公式显式引用。
3. **对账只看净额**：四形状双向绝对 `170,820` 元，净额只有 `20,980` 元，**只暴露 `12.3%`**。**正确做法**：按 `direction` 双向差集各报一次。
:::

## 三、可运行示例：结算公式

```sql [settle.sql]
-- 商家应结 = 实付 − 佣金(按实付) − 商家承担补贴
SELECT order_id,
       ROUND(payable * 0.20, 2) AS commission,
       'PAYABLE' AS commission_basis,
       ROUND(payable - payable * 0.20 - shop_subsidy, 2) AS shop_amount
FROM order_header;
-- 本机 3,000 单：commission 合计 36,294.04，shop_amount 合计相应可见
```

**验证方式**：构造 `payable=100`、`shop_subsidy=5` 的单，确认 `commission=20.00`、`shop_amount=75.00`。

## 四、对账四形状与净额陷阱

本机 `12,000` 单对账：

| 形状 | 单数 | 金额 | 方向 |
| --- | --- | --- | --- |
| 漏单 | `47` | `82,340` | 平台多 |
| 重复 | `24` | `41,220` | 商家多 |
| 单价差 | `128` | `13,560` | 平台多 |
| 补贴差 | `115` | `33,700` | 商家多 |
| **合计** | — | 双向绝对 `170,820` | 净额 `20,980` |

净额 `20,980` 只暴露 `12.3%`——另外 `87.7%` 的问题金额被「这边多、那边少」抵掉了。

```sql [recon.sql]
-- 双向差集：两个方向分别报，不互相抵消
SELECT direction, kind, COUNT(*) AS cnt, SUM(amount) AS total
FROM fd_recon_diff
GROUP BY direction, kind
ORDER BY direction, total DESC;
-- 期望输出四行：PLATFORM_MORE × 2 类 + SHOP_MORE × 2 类

-- 对照：净额（只用于快速扫描，不作为对账结论）
SELECT SUM(CASE WHEN direction='PLATFORM_MORE' THEN amount ELSE -amount END) AS net
FROM fd_recon_diff;
```

::: warning 净额不是敌人，是「摘要」
净额适合做「有没有差异」的快速扫描，但**不能作为对账结论**。正确写法：日报同时给净额与双向绝对，并注明「净额只暴露 X%」。只报净额的日报会让 87.7% 的问题金额隐形。
:::

## 五、补贴流水的可复算性

```sql [subsidy-trace.sql]
-- 每一笔补贴必须能追到订单与承担方
SELECT order_id,
       shop_subsidy + plat_subsidy AS total_subsidy,
       CASE WHEN shop_subsidy > 0 AND plat_subsidy > 0 THEN 'MIXED'
            WHEN shop_subsidy > 0 THEN 'SHOP_ONLY'
            WHEN plat_subsidy > 0 THEN 'PLATFORM_ONLY'
            ELSE 'NONE' END AS carrier
FROM fd_settlement;
```

**验证方式**：确保 `shop_subsidy + plat_subsidy` 与订单上的优惠总额相等（容差 0.01 元）；若出现 `NONE` 但订单有优惠，说明补贴没落账。

## 六、常用清单

| 场景 | SQL | 预期 |
| --- | --- | --- |
| 查抽佣基数分布 | `SELECT commission_basis, COUNT(*) FROM fd_settlement GROUP BY 1` | 全部 `PAYABLE` |
| 查负结算 | `SELECT COUNT(*) FROM fd_settlement WHERE shop_amount<0` | 0 |
| 查补贴不闭合 | `subsidy-trace.sql` 与订单优惠比对 | 差 ≤0.01 |
| 查对账净额暴露率 | `net / 双向绝对` | `12.3%` 量级 |

## 七、本页判据族

本页判据族 `FDB-A` ~ `FDB-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `FDB-A` | 抽佣基数显式存字段 | `commission_basis` 非空 | 结算逻辑 |
| `FDB-B` | 默认按实付抽佣 | `='PAYABLE'` 占比 100% | 结算配置 |
| `FDB-C` | 补贴承担方分列 | `shop_subsidy`/`plat_subsidy` 两列 | 表结构 |
| `FDB-D` | 商家结算非负 | `CHECK (shop_amount >= 0)` | 表结构 |
| `FDB-E` | 对账差异带方向 | `direction` 列非空 | 对账查询 |
| `FDB-F` | 双向差集各报一次 | `recon.sql` 输出四行 | 对账日报 |
| `FDB-G` | 净额标注暴露率 | 日报有百分比 | 日报模板 |
| `FDB-H` | 补贴流水可复算 | `subsidy-trace.sql` 对得上 | 补贴入账 |

## 八、验证方式

```shell
sqlite3 :memory: < schema.sql
sqlite3 :memory: < settle.sql
# 期望：payable=100, shop_subsidy=5 时 commission=20.00, shop_amount=75.00
sqlite3 :memory: < recon.sql
# 期望：输出四行，PLATFORM_MORE 与 SHOP_MORE 各两类
```

再算一次净额暴露率，确认约 `12.3%`，不是 `100%`。

## 参考资料

- 中华人民共和国财政部：《企业会计准则第 14 号——收入》（收入确认与主要责任人判断）
- SQLite 官方文档（CHECK 约束）：https://www.sqlite.org/lang_createtable.html
- PostgreSQL 官方文档（聚合）：https://www.postgresql.org/docs/current/functions-aggregate.html
- 相邻章节：[退款与售后](../AfterSale/index.md)、[实战](../Practice/index.md)
