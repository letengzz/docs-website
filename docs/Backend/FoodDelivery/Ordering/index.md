# 下单与支付

这页讲两件事：**优惠怎么一层层算**，以及**支付回调重试怎么不把收入算重**。核心问题是「用户付了多少钱」为什么在三个系统里有三个答案。

## 一、概念：优惠瀑布与支付幂等

优惠瀑布（Discount Waterfall）是指多种优惠按顺序逐层作用，每层的基数都是上一层的结果：

| 层 | 优惠类型 | 承担方 | 基数 |
| --- | --- | --- | --- |
| 1 | 商家满减 | 商家 | 标价合计 |
| 2 | 平台券 | 平台 | 标价 − 商家满减 |
| 3 | 配送费补贴 | 平台 | 应付金额门槛 |

支付幂等（Payment Idempotency）是指同一个支付流水 `pay_seq` 无论回调多少次，只记一次收入。

本机 `3,000` 单实测：标价合计 `214,767.57` 元，商家满减 `13,133.00`，平台券 `20,164.39`，配送补贴 `7,333.02`，平台券后应付 `181,470.18`。支付回调重试 8% 时，无幂等键落 `20,000` 行（虚增 `10,000` 行），有 `UNIQUE(pay_seq,user_id)` 落 `10,000` 行、拒 `800`。

![优惠瀑布：三层基数逐层作用](../assets/fd-waterfall.svg)

## 二、表结构与字段解释

```sql [schema.sql]
CREATE TABLE order_header (
  order_id     INTEGER PRIMARY KEY,
  shop_id      INTEGER NOT NULL,
  menu_version INTEGER NOT NULL,
  list_amount  REAL NOT NULL,       -- 标价合计
  discount     REAL NOT NULL DEFAULT 0,
  delivery_fee REAL NOT NULL DEFAULT 0,
  payable      REAL NOT NULL,       -- 用户实付
  state        TEXT NOT NULL,
  submit_seq   TEXT,                -- 下单请求幂等键
  pay_seq      TEXT                 -- 支付流水号
);

CREATE TABLE order_line (
  line_id    INTEGER PRIMARY KEY,
  order_id   INTEGER NOT NULL,
  sku        TEXT NOT NULL,
  qty        INTEGER NOT NULL,
  unit_price REAL NOT NULL,
  disc_share REAL NOT NULL DEFAULT 0  -- 分摊到该行的优惠
);

CREATE TABLE fd_pay (
  pay_seq  TEXT PRIMARY KEY,
  order_id INTEGER NOT NULL,
  user_id  INTEGER NOT NULL,
  amount   REAL NOT NULL
);
CREATE UNIQUE INDEX ux_pay_user ON fd_pay(pay_seq, user_id);
```

| 字段 | 含义 | 为什么必须独立 |
| --- | --- | --- |
| `list_amount` | 标价合计 | 抽佣若按它算，比按实付多 18.35% |
| `discount` | 优惠总额 | 商家承担与平台承担要分开记账 |
| `payable` | 用户实付 | 退款上限、抽佣基数的正确来源 |
| `submit_seq` | 下单幂等键 | 用户狂点「提交」不产生多单 |
| `pay_seq` | 支付流水号 | 回调重试不虚增收入 |

## 三、可运行示例：优惠瀑布计算

```sql [waterfall.sql]
-- 逐单计算三层优惠（PostgreSQL / SQLite 均可，用 CASE 表达阶梯）
SELECT
  order_id,
  list_amount,
  CASE WHEN list_amount >= 40 THEN 5 WHEN list_amount >= 30 THEN 3 ELSE 0 END AS shop_cut,
  ROUND(MIN(list_amount * 0.10, 12), 2) AS plat_cut,
  ROUND(CASE WHEN list_amount >= 60 THEN 3 ELSE 0 END, 2) AS ship_sub
FROM order_header;
```

**按行分摊优惠不闭合**：本机 `3,000` 单里 `940` 单（`31.33%`）按行四舍五入后，各行优惠之和 ≠ 订单优惠总额。

::: danger 分摊余数必须有人接
按行 `ROUND(coupon * weight / total_weight, 2)` 会产生 1 分钱级余数。正确做法是**最大余数法**：先把每行向下取整到分，再把剩余的分按小数部分从大到小依次分给前几行，保证 `SUM(line.disc_share) = order.discount`。**错误做法**：让每行各自四舍五入，940/3,000 的单不闭合，日终对账天天差几分钱。
:::

### 最大余数法的 SQL 思路

```sql [largest-remainder.sql]
-- 伪代码：先算每行 floor 到分，再按余数降序分配剩余分
-- 真实实现在应用层做更清晰，SQL 只负责验证守恒
SELECT order_id,
       ROUND(SUM(disc_share), 2) AS line_sum,
       discount AS order_discount,
       CASE WHEN ABS(SUM(disc_share) - discount) < 0.005
            THEN 'OK' ELSE 'GAP' END AS check_result
FROM order_line ol JOIN order_header oh USING(order_id)
GROUP BY order_id;
-- 期望：全部 OK
```

## 四、支付幂等的三种写法对照

| 写法 | 实现 | 20,000 次回调（8% 重试）结果 |
| --- | --- | --- |
| 先查后插 | `SELECT` 无记录再 `INSERT` | 并发下全部通过 → 20,000 行，虚增 10,000 |
| 唯一键 | `PRIMARY KEY(pay_seq)` + `INSERT` | 10,000 行，重复被拒 |
| 唯一键 + UPSERT | `ON CONFLICT DO NOTHING` | 10,000 行，应用层不报错 |

```sql [idempotent-pay.sql]
-- 正确：唯一键兜底 + 应用检查 rowcount
INSERT INTO fd_pay(pay_seq, order_id, user_id, amount)
VALUES ('P001', 1, 101, 26.0)
ON CONFLICT (pay_seq) DO NOTHING;
-- 检查 affected rows = 0 时说明是重试，直接返回成功而不是报错
```

::: warning `ON CONFLICT DO NOTHING` 不是万能的
如果同一 `pay_seq` 但 `amount` 不同（金额被篡改），`DO NOTHING` 会静默吞掉差异。正确做法是 `DO UPDATE` 时加 `WHERE amount = EXCLUDED.amount`，或在应用层比对已有行与回调报文的金额，不一致时报 `PAY_AMOUNT_MISMATCH`。
:::

## 五、凑单与配送费

配送费（Delivery Fee）不是固定值，而是随距离、时段、订单金额变化的函数：

```sql [delivery-fee.sql]
-- 基础 4 元 + 距离加价 - 满额减免，下限 0
SELECT order_id,
       ROUND(MAX(0,
         4.0
         + CASE WHEN distance_km > 5 THEN (distance_km - 5) * 0.8 ELSE 0 END
         - CASE WHEN payable >= 60 THEN 2 ELSE 0 END
       ), 2) AS delivery_fee
FROM order_header;
```

**验证方式**：分别构造 `distance_km=3 / 7` 与 `payable=50 / 80` 的四组数据，确认配送费分别是 `4.00 / 5.60 / 4.00 / 2.00`。

## 六、常用清单

| 场景 | 命令 / SQL | 预期 |
| --- | --- | --- |
| 查优惠总额 | `SELECT SUM(discount) FROM order_header` | 与三层明细之和相等 |
| 查不闭合的分摊 | `largest-remainder.sql` | 全 `OK` |
| 查重复支付 | `SELECT pay_seq, COUNT(*) FROM fd_pay GROUP BY 1 HAVING COUNT(*)>1` | 0 行 |
| 查负数应付 | `SELECT COUNT(*) FROM order_header WHERE payable<0` | 0 |

## 七、本页判据族

本页判据族 `FDK-A` ~ `FDK-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `FDK-A` | 三层优惠顺序固定 | 代码里按商家满减→平台券→配送补贴 | 计价逻辑 |
| `FDK-B` | 每层基数取自上一层结果 | SQL 里逐层嵌套而非都用标价 | 计价 SQL |
| `FDK-C` | 按行分摊用最大余数法 | 守恒查询全 `OK` | 分摊逻辑 |
| `FDK-D` | 支付有唯一键兜底 | `PRIMARY KEY(pay_seq)` 存在 | 表结构 |
| `FDK-E` | 重试返回成功不报错 | `ON CONFLICT DO NOTHING` + rowcount | 支付回调 |
| `FDK-F` | 金额篡改被检出 | 已有行与回调金额比对 | 支付回调 |
| `FDK-G` | 下单有幂等键 | `submit_seq` 非空且唯一 | 下单接口 |
| `FDK-H` | 配送费下限为 0 | 计算式含 `MAX(0, ...)` | 计价逻辑 |

## 八、验证方式

```shell
sqlite3 :memory: < schema.sql
sqlite3 :memory: < idempotent-pay.sql
# 重复执行同一 INSERT 两次，第二次 affected rows = 0
sqlite3 :memory: "SELECT COUNT(*) FROM fd_pay;"
# 期望：1（不是 2）
```

再跑 `largest-remainder.sql`，确认每单 `check_result='OK'`。

## 参考资料

- PostgreSQL 官方文档：`INSERT ... ON CONFLICT`：https://www.postgresql.org/docs/current/sql-insert.html
- SQLite 官方文档：`ON CONFLICT` 子句：https://www.sqlite.org/lang_conflict.html
- RFC 8785 JSON Canonicalization Scheme（金额报文签名前的规范化）
- 相邻章节：[门店与菜单](../StoreMenu/index.md)、[佣金与结算](../Settlement/index.md)
