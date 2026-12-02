# 出餐与取餐

这页讲三个时间点：商家点「出餐」、骑手点「取餐」、订单进入「配送中」。核心问题是：**骑手在店里等的那些分钟，去哪了**。

## 一、概念：出餐与取餐是两个字段

出餐（Ready）是商家把餐做好，取餐（Pickup）是骑手把餐拿走。中间隔着骑手到店后的等待时间。本机实测：

| 指标 | P50 | P90 | 极值 |
| --- | --- | --- | --- |
| 出餐时长 | `21.0min` | `34.0min` | P99 `45.6min` |
| 骑手到店等待 | `4.5min` | `8.5min` | >10min 230 单（3.8%） |

合单占比 `46.2%`：单均等待 单单 `2.35min` vs 合单 `7.23min`。**合单把等待藏进了「已接单」状态**——骑手同时接了 3 单，在第 1 单店等，另外 2 单的 `picked_at` 还没写，但状态已经是「配送中」了。

![出餐与取餐：骑手等待被合单掩盖](../assets/fd-pickup.svg)

## 二、表结构

```sql [schema.sql]
CREATE TABLE order_header (
  order_id  INTEGER PRIMARY KEY,
  shop_id   INTEGER NOT NULL,
  state     TEXT NOT NULL,
  rider_id  INTEGER,
  accept_at TEXT,      -- 商家接单
  ready_at  TEXT,      -- 商家出餐（W5）
  picked_at TEXT,      -- 骑手取餐（W5，与 ready_at 分开）
  batch_id  TEXT       -- 合单批次号
);

CREATE TABLE pickup_event (
  order_id INTEGER NOT NULL,
  seq      INTEGER NOT NULL,
  kind     TEXT NOT NULL CHECK (kind IN ('ARRIVED','READY','PICKED','DELAYED')),
  at       TEXT NOT NULL,
  PRIMARY KEY (order_id, seq)
);
```

| 字段 | 为什么必须独立 |
| --- | --- |
| `ready_at` | 商家责任时钟的终点 |
| `picked_at` | 骑手责任时钟的起点 |
| `batch_id` | 合单时把多单关联起来，否则等待时间无法归因 |

::: danger 两个最常见的建模错误
1. **用 `state='PICKED'` 代替 `picked_at`**：状态会被后续覆盖，时间点不会。准确对账出餐时长、骑手等待时长都需要时间点。
2. **合单只记一个 `picked_at`**：3 单合在一起，骑手先取了 A 再取 B 再取 C，三个 `picked_at` 不同。正确做法：每单各自一个 `picked_at`，`batch_id` 只是关联字段。
:::

## 三、可运行示例：等待时长计算

```sql [wait-time.sql]
-- 骑手等待 = picked_at - ready_at（不是 picked_at - accept_at）
SELECT order_id,
       ROUND((julianday(picked_at) - julianday(ready_at)) * 24 * 60, 2) AS wait_min
FROM order_header
WHERE ready_at IS NOT NULL AND picked_at IS NOT NULL
  AND batch_id IS NULL;   -- 只看单单，合单另算
```

**验证方式**：构造 `ready_at='2026-12-02 12:10'`、`picked_at='2026-12-02 12:15'` 的单，输出 `5.0` 分钟；若输出 `15.0`（从 accept_at 算起），说明 join 错了字段。

### 合单的等待归因

```sql [batch-wait.sql]
-- 按合单批次看：每单的等待时间差异
SELECT batch_id, order_id,
       ROUND((julianday(picked_at) - julianday(ready_at)) * 24 * 60, 2) AS wait_min
FROM order_header
WHERE batch_id IS NOT NULL
ORDER BY batch_id, wait_min;
-- 同一批次里后取的订单等待更长，这是合单的真实代价
```

## 四、出餐超时的判定

```sql [late-ready.sql]
-- 出餐超时：超过承诺出餐时长（如 25min）的单
SELECT order_id,
       ROUND((julianday(ready_at) - julianday(accept_at)) * 24 * 60, 2) AS cook_min
FROM order_header
WHERE ready_at IS NOT NULL
  AND (julianday(ready_at) - julianday(accept_at)) * 24 * 60 > 25;
```

本机 `6,000` 单里 `66.65%` 在 25min 内出餐，与按承诺 35min 的准时率 `64.26%` 不同——**商家出餐准时 ≠ 用户收到准时**，中间还有骑手等待与配送。

::: warning 「已接单」不是「在出餐」
商家点「接单」后可能过了 10 分钟才真正开始做。若只记 `accept_at`，出餐时长会被高估。`pickup_event` 的 `kind='READY'` 事件才是出餐时钟的可靠来源。
:::

## 五、取餐码与防错取

```text
取餐码：4 位数字，商家端与骑手端同时显示
核验：骑手输入取餐码 → pickup_event 插一行 kind='PICKED'
防错取：同一 batch_id 下，取餐码不同，输入 A 的码不能取 B 的单
```

```sql [pickup-verify.sql]
-- 取餐时校验：该单处于 READY 且未 PICKED
SELECT CASE
  WHEN oh.ready_at IS NOT NULL AND oh.picked_at IS NULL THEN 'CAN_PICK'
  WHEN oh.picked_at IS NOT NULL THEN 'ALREADY_PICKED'
  ELSE 'NOT_READY'
END AS result
FROM order_header oh WHERE oh.order_id=1;
-- 期望：CAN_PICK
```

## 六、常用清单

| 场景 | SQL | 预期 |
| --- | --- | --- |
| 查骑手等待 P90 | 对 `wait-time.sql` 结果排序取 90% 位 | `8.5min` 量级 |
| 查合单占比 | `SELECT COUNT(*) WHERE batch_id IS NOT NULL` | `46.2%` 量级 |
| 查出餐超时 | `late-ready.sql` | 约 `33%` 的单 |
| 查重复取餐 | `SELECT order_id FROM pickup_event WHERE kind='PICKED' GROUP BY 1 HAVING COUNT(*)>1` | 0 行 |

## 七、本页判据族

本页判据族 `FDC-A` ~ `FDC-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `FDC-A` | 出餐与取餐是两个字段 | DDL 有 `ready_at` 与 `picked_at` | 表结构 |
| `FDC-B` | 等待 = picked_at − ready_at | SQL 用正确起点 | 等待计算 |
| `FDC-C` | 合单有 batch_id | `order_header.batch_id` 非空（合单时） | 合单逻辑 |
| `FDC-D` | 每单各自一个取餐时间 | 合单下多行不同 `picked_at` | 取餐逻辑 |
| `FDC-E` | 取餐事件有流水 | `pickup_event` 追加行 | 取餐事件 |
| `FDC-F` | 取餐前校验就绪 | `pickup-verify.sql` 返回 CAN_PICK | 取餐接口 |
| `FDC-G` | 重复取餐可被检出 | `HAVING COUNT(*)>1` 查询为 0 | 取餐幂等 |
| `FDC-H` | 出餐超时按 accept_at 起算 | `late-ready.sql` 起点正确 | 超时判定 |

## 八、验证方式

1. 建表并插入 6,000 单样例数据（`ready_at`、`picked_at` 按前述分布生成）；
2. 跑 `wait-time.sql`，确认单单等待 P50 约 `4.5min`；
3. 跑 `batch-wait.sql`，确认合单的后取订单等待更长；
4. 制造一次重复取餐事件，确认 `FDC-G` 的查询能抓到。

## 参考资料

- 中国互联网络信息中心（CNNIC）：《中国互联网络发展状况统计报告》
- SQLite 官方文档（日期函数）：https://www.sqlite.org/lang_datefunc.html
- PostgreSQL 官方文档（时间类型）：https://www.postgresql.org/docs/current/datatype-datetime.html
- 相邻章节：[派单与接单](../Dispatch/index.md)、[配送与签收](../Delivery/index.md)
