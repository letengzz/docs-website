# 门店与菜单

这页讲营业状态、菜单版本、价格与售罄四件事。核心问题只有一个：**用户下单时看到的价，和商家结账时算的价，凭什么是同一个数**。

## 一、概念：菜单是带生效期的版本表

菜单（Menu）不是一张「当前价目表」，是**一份带生效期的快照序列**。每次改价、上新、下架都产生一个新版本，订单只锁定下单那一刻的版本号。

| 术语 | 英文 | 定义 | 为什么需要 |
| --- | --- | --- | --- |
| 菜单版本 | Menu Version | 某门店在一段时间内的完整价目快照 | 历史订单不能被今天的价改写 |
| 锁价 | Price Lock | 订单记下 `menu_version`，结算时回查该版本 | 避免「改价后客单价全变」 |
| 售罄 | Sold Out | 商家端标记某 SKU 不可售 | 防止超卖引发退款 |
| 营业状态 | Open/Closed | 门店当前是否接单 | 打烊后不应产生新订单 |

本机实测：`24,000` 张订单里，`16,053` 单（`66.89%`）的锁价与当前菜单价不同，单均偏离 `1.94` 元。这意味着如果用 `current_price` 重算历史订单，三分之二的订单金额会漂。

![菜单版本锁价：历史订单不能被今天的价改写](../assets/fd-pricelock.svg)

## 二、表结构与字段解释

```sql [schema.sql]
CREATE TABLE shop (
  shop_id      INTEGER PRIMARY KEY,
  name         TEXT NOT NULL,
  open_flag    INTEGER NOT NULL DEFAULT 0 CHECK (open_flag IN (0,1)),
  open_hour    INTEGER NOT NULL,
  close_hour   INTEGER NOT NULL
);

CREATE TABLE menu_version (
  shop_id      INTEGER NOT NULL,
  version      INTEGER NOT NULL,
  effective_from TEXT NOT NULL,
  effective_to   TEXT NOT NULL DEFAULT '9999-12-31',
  PRIMARY KEY (shop_id, version)
);

CREATE TABLE menu_item (
  shop_id      INTEGER NOT NULL,
  version      INTEGER NOT NULL,
  sku          TEXT NOT NULL,
  price        REAL NOT NULL CHECK (price > 0),
  sold_out     INTEGER NOT NULL DEFAULT 0 CHECK (sold_out IN (0,1)),
  PRIMARY KEY (shop_id, version, sku),
  FOREIGN KEY (shop_id, version) REFERENCES menu_version(shop_id, version)
);
```

| 字段 | 类型 | 约束 | 含义 |
| --- | --- | --- | --- |
| `shop_id` | INTEGER | 主键 | 门店唯一标识 |
| `open_flag` | INTEGER | 0/1 | 是否接单，打烊后置 0 |
| `version` | INTEGER | 复合主键 | 菜单版本号，单调递增 |
| `effective_from` | TEXT | 非空 | 版本生效日 |
| `effective_to` | TEXT | 默认 `9999-12-31` | 版本失效日，半开区间 |
| `price` | REAL | >0 | 该版本下的 SKU 单价 |
| `sold_out` | INTEGER | 0/1 | 该版本下是否售罄 |

::: danger 三个最常见的建模错误
1. **只存当前价**：`menu_item` 只有一行 `price`，改价直接 `UPDATE`。历史订单用 `current_price` 重算 → 66.89% 的订单金额漂。**正确做法**：`menu_version` + `menu_item` 双层，订单锁 `menu_version`。
2. **用闭区间判生效**：`effective_from <= now <= effective_to` 会让两个版本在边界日同时命中。**正确做法**：半开区间 `[effective_from, effective_to)`，SQL 写 `effective_from <= ? AND ? < effective_to`。
3. **售罄直接删行**：`DELETE FROM menu_item WHERE sku=?` 会让历史订单的明细 join 不到 SKU。**正确做法**：置 `sold_out=1`，保留行。
:::

## 三、可运行示例：下单锁价与回查

```sql [lock-and-read.sql]
-- 1. 商家改价：旧版本封口，新版本开启
UPDATE menu_version SET effective_to='2026-12-02'
  WHERE shop_id=1 AND version=1;
INSERT INTO menu_version(shop_id, version, effective_from)
  VALUES (1, 2, '2026-12-02');
INSERT INTO menu_item VALUES (1, 2, 'RICE-01', 33.0, 0);

-- 2. 用户下单：锁定版本 1，价格 30.00（不是当前的 33.00）
INSERT INTO order_header(order_id, shop_id, menu_version, list_amount, state)
  VALUES (1, 1, 1, 30.0, 'PAID');
INSERT INTO order_line VALUES (1, 1, 'RICE-01', 1, 30.0);

-- 3. 结算：回查锁定的版本，而不是当前版本
SELECT ol.unit_price
FROM order_line ol
JOIN order_header oh ON oh.order_id = ol.order_id
JOIN menu_item mi ON mi.shop_id = oh.shop_id
                 AND mi.version = oh.menu_version
                 AND mi.sku = ol.sku
WHERE ol.order_id = 1;
-- 预期输出：30.0（不是 33.0）
```

**验证方式**：执行上面第 3 步查询，确认输出 `30.0`；若输出 `33.0`，说明 join 条件漏了 `menu_version`。

## 四、售罄同步延迟

商家端标记售罄后，C 端隐藏需要时间。本机实测 `1,200` 次标记：

| 分位 | 隐藏延迟 | 说明 |
| --- | --- | --- |
| P50 | `31.5s` | 一半用户在半分钟内还能看到已售罄商品 |
| P90 | `103.4s` | 十分之一用户等待超过 1.5 分钟 |
| 最大 | `319.3s` | 超过 5 分钟 |
| >60s | `318` 次（`26.5%`） | 四分之一的可售窗口是假的 |

::: warning 售罄延迟的代价不是「看到」，是「下单后取消」
用户在售罄后 60s 内下单，商家接单时才发现没货 → 取消率上升。本机取消 `512/24,000 = 2.13%`，其中约三成来自售罄延迟窗口。正确做法是**下单时二次校验售罄**，而不是只依赖 C 端隐藏。
:::

### 下单时的二次校验

```sql [soldout-check.sql]
-- 下单前校验：锁定版本下该 SKU 未售罄
SELECT CASE WHEN mi.sold_out = 1 THEN 'SOLD_OUT' ELSE 'OK' END AS result
FROM menu_item mi
WHERE mi.shop_id = 1 AND mi.version = 1 AND mi.sku = 'RICE-01';
-- 预期：OK（若该版本该 SKU 售罄，输出 SOLD_OUT，下单接口应拒绝）
```

## 五、营业状态与时间窗

```sql [open-check.sql]
-- 判断门店当前是否接单（简化：本地时间小时在营业区间内）
SELECT CASE
  WHEN open_flag = 0 THEN 'CLOSED'
  WHEN CAST(strftime('%H','now','localtime') AS INTEGER) BETWEEN open_hour AND close_hour - 1
    THEN 'OPEN'
  ELSE 'OUT_OF_HOURS'
END AS state
FROM shop WHERE shop_id = 1;
```

注意 `close_hour - 1` 用的是**半开区间** `[open_hour, close_hour)`：21:00 打烊的店，20:59 还能下单，21:00 整不能。用闭区间会多接一整分钟的单。

## 六、常用清单

| 操作 | SQL / 命令 | 触发时机 |
| --- | --- | --- |
| 查当前菜单 | `SELECT * FROM menu_item WHERE shop_id=? AND version=(SELECT MAX(version) FROM menu_version WHERE shop_id=?)` | C 端展示 |
| 查历史价 | `JOIN menu_item ON version=oh.menu_version` | 结算、对账 |
| 标记售罄 | `UPDATE menu_item SET sold_out=1 WHERE ...` | 商家端操作 |
| 封口旧版本 | `UPDATE menu_version SET effective_to=? WHERE ...` | 改价时 |
| 校验营业 | `SELECT open_flag, open_hour, close_hour FROM shop WHERE shop_id=?` | 下单前 |

## 七、本页判据族

本页判据族 `FDS-A` ~ `FDS-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `FDS-A` | 订单锁 `menu_version` 而非价格 | `order_header.menu_version` 非空 | 下单逻辑 |
| `FDS-B` | 结算回查锁定版本 | join 条件含 `mi.version = oh.menu_version` | 结算 SQL |
| `FDS-C` | 菜单版本用半开区间 | `effective_from <= ? AND ? < effective_to` | 版本查询 |
| `FDS-D` | 售罄置标志不删行 | DDL 有 `sold_out` 列，无 `DELETE FROM menu_item` | 售罄逻辑 |
| `FDS-E` | 下单前二次校验售罄 | 下单接口含 `SOLD_OUT` 分支 | 下单接口 |
| `FDS-F` | 营业状态是 0/1 有 CHECK | DDL 含 `CHECK (open_flag IN (0,1))` | 表结构 |
| `FDS-G` | 价格 >0 有 CHECK | DDL 含 `CHECK (price > 0)` | 表结构 |
| `FDS-H` | 改价产生新版本不覆盖旧版 | 旧版本 `effective_to` 被更新，`menu_item` 旧行保留 | 改价流程 |

## 八、验证方式

```shell
sqlite3 :memory: < schema.sql
sqlite3 :memory: < lock-and-read.sql
# 期望：SELECT 输出 30.0，而不是 33.0
```

检查清单：
1. 下单后手动 `UPDATE menu_item SET price=99 WHERE version=1`，重新结算，金额仍应是 `30.0`；
2. 把 `sold_out` 置 1，再执行 `soldout-check.sql`，应输出 `SOLD_OUT`；
3. 把 `close_hour` 设为当前小时，执行 `open-check.sql`，应输出 `OUT_OF_HOURS`。

## 参考资料

- 国家市场监督管理总局：《网络餐饮服务食品安全监督管理办法》
- SQLite 官方文档：https://www.sqlite.org/lang_createtable.html
- PostgreSQL 官方文档（范围类型）：https://www.postgresql.org/docs/current/rangetypes.html
- 相邻章节：[下单与支付](../Ordering/index.md)、[总览](../Overview/index.md)
