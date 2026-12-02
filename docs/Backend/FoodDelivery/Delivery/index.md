# 配送与签收

这页讲 ETA、GPS 轨迹和「送达」的三个判定。核心问题是：**骑手说到了、用户说没到、平台说不算到，三个判断凭什么能同时存在**。

## 一、概念：三个送达判定

| 判定 | 英文 | 写入者 | 字段 | 语义 |
| --- | --- | --- | --- | --- |
| 骑手送达 | Rider Delivered | 骑手 App | `delivered_at` | 骑手认为自己到了 |
| 用户确认 | User Confirmed | 用户 | `confirmed_at` | 用户认可收到了 |
| 平台判有效 | Platform Valid | 平台判定任务 | `valid_delivery` | 有证据支持送达 |

本机 `8,000` 单：骑手点送达 `7,600`、用户确认 `6,820`、平台判有效 `6,140`。骑手送达看似 `100%`，平台判有效只有 `80.79%`（`6,140/7,600`）。

![四个「完成」：同一订单的四个分母](../assets/fd-fourdone.svg)

## 二、ETA 与承诺时效

**ETA（Estimated Time of Arrival）** 是骑手接单时给出的预计送达时间；**承诺时效**是平台对用户承诺的送达时间。本机 `8,000` 单：

| 口径 | 准时率 | 分母 |
| --- | --- | --- |
| 按承诺 35min | `64.26%` | 全部订单 |
| 按骑手 ETA | `68.31%` | 有 ETA 的订单 |
| 商家出餐 ≤25min | `66.65%` | 有出餐时间的订单 |

三个数相差 `4.05` 点，都对，但量的不是同一件事。超时赔付按承诺触发 `761` 单，按 ETA 触发 `328` 单，差 `2.32` 倍。

![三口径准时率：分母不同，结论不同](../assets/fd-eta.svg)

::: danger 赔付口径必须写进规则表
用「承诺时效」赔付，`761` 单要赔；用「骑手 ETA」赔付，只有 `328` 单。若规则表里没写清按哪个，运营与财务会各按各的理解算，月底对账差一倍的赔付金额。**正确做法**：`compensation_rule.basis` 字段显式写 `'PROMISE'` 或 `'ETA'`，赔付任务只读这个字段。
:::

## 三、GPS 轨迹与里程低估

本机 `4,000` 单：规划里程 `21,118.5 km`，GPS 回传 `20,527.9 km`，差 `590.6 km`（`-2.80%`）。原因是轨迹上报间隔过长导致丢点，**丢点只会让里程单向低估**——骑手实际跑得更远，系统记录的更短。

![GPS 丢点：里程的单向低估](../assets/fd-gps.svg)

```sql [schema.sql]
CREATE TABLE fd_delivery_event (
  order_id INTEGER NOT NULL,
  seq      INTEGER NOT NULL,
  lat      REAL,
  lng      REAL,
  kind     TEXT NOT NULL CHECK (kind IN ('PICK','ENROUTE','ARRIVE','LOST')),
  at       TEXT NOT NULL,
  PRIMARY KEY (order_id, seq)
);

CREATE TABLE route_metric (
  order_id       INTEGER PRIMARY KEY,
  planned_km     REAL NOT NULL,
  gps_km         REAL NOT NULL,
  lost_points    INTEGER NOT NULL,
  loss_rate      REAL GENERATED ALWAYS AS
    (CASE WHEN planned_km > 0 THEN (planned_km - gps_km) / planned_km ELSE 0 END) STORED
);
```

| 字段 | 含义 | 为什么需要 |
| --- | --- | --- |
| `planned_km` | 规划里程 | 结算基准，不受丢点影响 |
| `gps_km` | GPS 回传里程 | 用于检测异常绕路 |
| `lost_points` | 丢点数 | 判定轨迹质量 |
| `loss_rate` | 丢点率 | 超过阈值时以规划里程为准 |

::: warning 「里程越短越好」是错的直觉
GPS 里程比规划短，不是骑手抄近路，更可能是**丢点**。用 GPS 里程结算运费，骑手实际跑了 10km 系统只记 9.7km，骑手吃亏、平台占便宜，长期会导致骑手流失。正确做法：以规划里程结算，把 `loss_rate` 纳入轨迹质量分。
:::

## 四、可运行示例：三判定的独立写入

```sql [three-deliveries.sql]
-- W6-1：骑手点送达
UPDATE order_header
SET delivered_at='2026-12-02 12:40'
WHERE order_id=1 AND rider_id IS NOT NULL AND delivered_at IS NULL;

-- W6-2：用户确认（可与骑手送达先后无关）
UPDATE order_header
SET confirmed_at='2026-12-02 12:42'
WHERE order_id=1 AND confirmed_at IS NULL;

-- W6-3：平台判有效（由判定任务写，独立于前两者）
UPDATE order_header
SET valid_delivery=1
WHERE order_id=1
  AND EXISTS (SELECT 1 FROM fd_delivery_event
              WHERE order_id=1 AND kind='ARRIVE'
                AND at BETWEEN '2026-12-02 12:30' AND '2026-12-02 12:45')
  AND (julianday(delivered_at) - julianday(picked_at)) * 24 * 60 <= 120;
```

**验证方式**：把骑手点送达时间改到轨迹时间窗外，`valid_delivery` 应保持 `NULL` 或 `0`，而不是跟着变成 `1`——这就是三个判定独立的证据。

## 五、送达证据的四要素

平台判有效需要四条证据同时满足：

| 要素 | 判定 | 不满足时 |
| --- | --- | --- |
| 轨迹到达点 | `EXISTS(kind='ARRIVE')` | 无法证明骑手到过 |
| 时间窗 | 到达时间在 ETA ± N 分钟内 | 提前点送达 |
| 停留时长 | 到达点后有停留（非瞬间） | 路过点一下 |
| 取餐关联 | `picked_at` 存在且早于到达 | 没取餐就送达 |

```sql [evidence.sql]
SELECT order_id,
       CASE WHEN has_arrive=1 AND in_window=1 AND has_dwell=1 AND has_pick=1
            THEN 1 ELSE 0 END AS valid_delivery_calc
FROM (
  SELECT oh.order_id,
    MAX(CASE WHEN e.kind='ARRIVE' THEN 1 ELSE 0 END) AS has_arrive,
    MAX(CASE WHEN e.kind='ARRIVE' AND e.at BETWEEN oh.eta_from AND oh.eta_to THEN 1 ELSE 0 END) AS in_window,
    MAX(CASE WHEN e.kind='DWELL' THEN 1 ELSE 0 END) AS has_dwell,
    MAX(CASE WHEN oh.picked_at IS NOT NULL THEN 1 ELSE 0 END) AS has_pick
  FROM order_header oh LEFT JOIN fd_delivery_event e USING(order_id)
  GROUP BY oh.order_id
);
```

## 六、本页判据族

本页判据族 `FDT-A` ~ `FDT-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `FDT-A` | 三送达落三字段 | DDL 有 `delivered_at`/`confirmed_at`/`valid_delivery` | 表结构 |
| `FDT-B` | 平台判定不写骑手字段 | 判定任务只写 `valid_delivery` | 判定任务 |
| `FDT-C` | 赔付口径显式存字段 | `compensation_rule.basis` | 规则表 |
| `FDT-D` | 轨迹事件有流水 | `fd_delivery_event` 追加行 | 轨迹上报 |
| `FDT-E` | 里程以规划为准 | 结算 SQL 用 `planned_km` | 结算逻辑 |
| `FDT-F` | 丢点率可计算 | `loss_rate` 生成列 | 表结构 |
| `FDT-G` | 有效送达需四要素 | `evidence.sql` 全 1 | 判定任务 |
| `FDT-H` | 未取餐不得送达 | `picked_at IS NOT NULL` 前置 | 送达接口 |

## 七、验证方式

```shell
sqlite3 :memory: < schema.sql
sqlite3 :memory: < three-deliveries.sql
# 查三个字段各自独立
sqlite3 :memory: "SELECT delivered_at, confirmed_at, valid_delivery FROM order_header WHERE order_id=1;"
# 期望：三列各有独立值，不是同一个字段的三次别名
```

再跑 `evidence.sql`，确认四要素缺一即 `valid_delivery_calc=0`。

## 参考资料

- 国家市场监督管理总局：《网络餐饮服务食品安全监督管理办法》（送餐封签条款）
- SQLite 官方文档（生成列）：https://www.sqlite.org/gencol.html
- PostgreSQL 官方文档（PostGIS 距离计算）：https://postgis.net/docs/ST_Distance.html
- 相邻章节：[出餐与取餐](../KitchenPickup/index.md)、[退款与售后](../AfterSale/index.md)
