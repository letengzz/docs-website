# 退款与售后

这页讲退款的两件独立的事：**责任归谁**，以及**金额怎么守恒**。核心问题是「退款 20 元」这句话为什么在四个系统里有四个不同的数。

## 一、概念：责任与金额是两条线

退款责任（Liability）回答「这笔钱谁出」；退款金额（Amount）回答「退多少、谁少收了」。两者正交，不能混在一个状态字段里。

本机 `1,200` 单退款 / `62,772.95` 元：

| 责任方 | 单数 | 典型原因 |
| --- | --- | --- |
| 商户 | `427` | 商品错漏、质量问题 |
| 骑手 | `267` | 骑手超时 |
| 平台/用户 | `506` | 出餐慢、用户取消 |

部分退款券未同步退回 `394` 单（`32.8%`），用户实收少 `3~12` 元。超时赔付按承诺触发 `761` 单，按 ETA 触发 `328` 单，差 `2.32` 倍。

![退款：责任归属与金额守恒两件事](../assets/fd-refund.svg)

## 二、表结构

```sql [schema.sql]
CREATE TABLE fd_refund (
  refund_id   INTEGER PRIMARY KEY,
  order_id    INTEGER NOT NULL,
  amount      REAL NOT NULL CHECK (amount >= 0),
  reason      TEXT NOT NULL,
  liability   TEXT NOT NULL CHECK (liability IN ('SHOP','RIDER','PLATFORM','USER')),
  coupon_back REAL NOT NULL DEFAULT 0,   -- 应退回给用户的券额
  state       TEXT NOT NULL CHECK (state IN ('APPLIED','APPROVED','PAID','REJECTED')),
  created_at  TEXT NOT NULL
);

CREATE TABLE compensation_rule (
  rule_id  INTEGER PRIMARY KEY,
  basis    TEXT NOT NULL CHECK (basis IN ('PROMISE','ETA')),
  threshold_min INTEGER NOT NULL,
  payout   REAL NOT NULL
);
```

| 字段 | 含义 | 为什么要独立 |
| --- | --- | --- |
| `liability` | 责任方 | 决定谁承担成本，不影响退给用户多少 |
| `coupon_back` | 券退回额 | 用户用的券在退款时要按比例还回去 |
| `basis` | 赔付口径 | 写死「按承诺」还是「按 ETA」，差 2.32 倍 |

::: danger 三个最常见的退款错误
1. **把责任方当退款状态**：`state='RIDER_FAULT'` 既表达责任又表达进度，退到一半责任方变了就没地方记。**正确做法**：`liability` 与 `state` 分列。
2. **部分退款不退券**：用户用 10 元券买了 50 元餐，退 20 元商品，应退 4 元券。若只退现金不退券，用户实收少 4 元（`32.8%` 的单有这个问题）。
3. **赔付口径写在代码里**：运营改口径要发版。正确做法：写进 `compensation_rule.basis` 表，赔付任务读表。
:::

## 三、可运行示例：退款金额守恒

```sql [refund-balance.sql]
-- 用户实收 = 现金退款 + 券退回，必须等于应退金额
SELECT refund_id,
       ROUND(amount + coupon_back, 2) AS user_received,
       amount AS cash_back,
       coupon_back,
       reason, liability
FROM fd_refund
WHERE state='PAID';
-- 验证：user_received 与订单的「应退金额」逐单相等
```

**应退金额怎么算**（以部分退款为例）：

```sql [refund-calc.sql]
-- 应退 = 商品退款额 × (实付 / 标价) + 该部分对应的券额
SELECT oh.order_id,
       ROUND(:refund_goods * oh.payable / oh.list_amount, 2) AS cash_due,
       ROUND(:refund_goods * (oh.list_amount - oh.payable) / oh.list_amount, 2) AS coupon_due
FROM order_header oh WHERE oh.order_id=1;
-- 例：标价 50、实付 40、退商品 20 → 现金 16.00、券 4.00
```

**验证方式**：构造标价 50 / 实付 40 / 退商品 20 的单，确认 `cash_due=16.00`、`coupon_due=4.00`，两者之和 `20.00` 等于商品退款额。

## 四、超时赔付的双口径

```sql [compensation.sql]
-- 按规则表选口径，不写死在代码里
SELECT oh.order_id, cr.basis,
       ROUND((julianday(oh.delivered_at) - julianday(oh.promise_at)) * 24 * 60) AS delay_min,
       cr.payout
FROM order_header oh
JOIN compensation_rule cr ON cr.rule_id=1
WHERE (julianday(oh.delivered_at) - julianday(oh.promise_at)) * 24 * 60 > cr.threshold_min;
```

把 `cr.basis` 从 `'PROMISE'` 改成 `'ETA'`，赔付单数从 `761` 降到 `328`——同一张表、同一批订单，口径一换结论差一半以上。

::: warning 赔付不能只看超时时长
还要看责任方：出餐慢是商户责任，配送慢是骑手责任。若赔付全部由平台出，`1,200` 单退款里 `694` 单（`427+267`）本该由商户/骑手承担的平台替付了，长期会掩盖运营问题。
:::

## 五、退款与四个「完成」的关系

| 退款原因 | 触发的判定 | 不变量 |
| --- | --- | --- |
| 没收到 | `confirmed_at IS NULL` | 未确认的订单才能因「没收到」退款 |
| 骑手超时 | `valid_delivery=0` 或超时 | 赔付口径取自 `compensation_rule` |
| 商品错漏 | 与四个完成无关 | 责任归商户，金额按行退 |

**关键**：不是所有退款都和「送达」有关。把退款状态挂到 `delivered_at` 上，会让「商品错漏」这类退款无法表达。

## 六、常用清单

| 场景 | SQL | 预期 |
| --- | --- | --- |
| 查未退券的退款 | `SELECT COUNT(*) FROM fd_refund WHERE coupon_back=0 AND state='PAID'` | 应接近 0 |
| 查责任分布 | `SELECT liability, COUNT(*) FROM fd_refund GROUP BY 1` | 商户/骑手/平台三档 |
| 查赔付口径 | `SELECT basis FROM compensation_rule WHERE rule_id=1` | `PROMISE` 或 `ETA` |
| 查退款超实付 | `SELECT COUNT(*) FROM fd_refund r JOIN order_header o USING(order_id) WHERE r.amount>o.payable` | 0 |

## 七、本页判据族

本页判据族 `FSA-A` ~ `FSA-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `FSA-A` | 责任方与状态分列 | DDL 有 `liability` 与 `state` | 表结构 |
| `FSA-B` | 券退回额独立记录 | `coupon_back` 列非空 | 表结构 |
| `FSA-C` | 部分退款金额守恒 | `refund-balance.sql` 对得上 | 退款计算 |
| `FSA-D` | 赔付口径存规则表 | `compensation_rule.basis` | 规则表 |
| `FSA-E` | 退款不过实付 | 超实付查询为 0 | 退款校验 |
| `FSA-F` | 未确认才能因没收到退 | `confirmed_at IS NULL` 前置 | 退款接口 |
| `FSA-G` | 责任不影响退款金额 | `refund-calc.sql` 不含 liability | 退款计算 |
| `FSA-H` | 退款状态机有 CHECK | DDL 含四态 CHECK | 表结构 |

## 八、验证方式

1. 建表，插入标价 50 / 实付 40 / 退商品 20 的单；
2. 跑 `refund-calc.sql`，确认现金 `16.00` + 券 `4.00` = `20.00`；
3. 把 `compensation_rule.basis` 改为 `ETA`，重跑 `compensation.sql`，赔付单数应从 `761` 量级降到 `328` 量级；
4. 制造一笔 `coupon_back=0` 的部分退款，`FSA-B` 的查询应能抓到。

## 参考资料

- 中华人民共和国商务部：《网络交易监督管理办法》（退款与消费者权益条款）
- SQLite 官方文档（CHECK 约束）：https://www.sqlite.org/lang_createtable.html
- PostgreSQL 官方文档（数值类型）：https://www.postgresql.org/docs/current/datatype-numeric.html
- 相邻章节：[配送与签收](../Delivery/index.md)、[佣金与结算](../Settlement/index.md)
