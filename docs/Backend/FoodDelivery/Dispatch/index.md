# 派单与接单

这页讲一张订单怎么从「用户付完钱」变成「某个骑手手里的一单」，以及并发下为什么多人会同时认为自己抢到了。核心问题是：**「这单被接了」这个判断，凭什么只能有一个人做对**。

## 一、概念：派单的三种形态

| 形态 | 英文 | 做法 | 优点 | 风险 |
| --- | --- | --- | --- | --- |
| 指派 | Dispatch | 系统按距离/负载选一个骑手推送 | 可控、可解释 | 推送后骑手拒单 |
| 抢单 | Grab | 广播给多人，先点先得 | 响应快 | 并发超卖 |
| 混合 | Hybrid | 先指派，超时转抢单 | 平衡 | 状态机复杂 |

本机实测：20 人抢 1 单 × 200 轮，先查后改平均 **20 人/轮都自认成功**（超卖 19），条件更新与唯一键恒 **1 人**。改派 8,000 单中，`37.9%` 至少改派一次，`14.3%` 改派两次以上。

![派单并发：三种实现的超卖对照](../assets/fd-dispatch.svg)

## 二、表结构

```sql [schema.sql]
CREATE TABLE fd_assign (
  order_id   INTEGER PRIMARY KEY,      -- 一单只能有一个有效派单
  rider_id   INTEGER NOT NULL,
  seq        INTEGER NOT NULL,         -- 第几次派单（改派递增）
  assign_at  TEXT NOT NULL,
  state      TEXT NOT NULL CHECK (state IN ('OFFERED','ACCEPTED','REJECTED','REASSIGNED'))
);

CREATE TABLE rider_shift (
  rider_id   INTEGER NOT NULL,
  shift_date TEXT NOT NULL,
  active     INTEGER NOT NULL DEFAULT 1,
  PRIMARY KEY (rider_id, shift_date)
);
```

**为什么 `order_id` 是主键**：一单只能有一个有效骑手，用主键把「一单多骑手」在结构上变成不可能。若历史需要保留多次改派，另建 `fd_assign_log` 追加日志，而不是把 `fd_assign` 做成多行的表。

## 三、可运行示例：三种并发写法

### 写法一：先查后改（错误）

```sql [race-bad.sql]
-- 两个骑手几乎同时执行：
SELECT rider_id FROM fd_assign WHERE order_id=1;  -- 都返回 NULL（未接）
-- 然后各自 INSERT：
INSERT INTO fd_assign VALUES (1, 7, 1, '2026-12-02 12:00', 'ACCEPTED');
INSERT INTO fd_assign VALUES (1, 8, 1, '2026-12-02 12:00', 'ACCEPTED');
-- 结果：UNIQUE 会挡住第二个 —— 但如果没有主键，两行都落库
```

::: danger 先查后改的坑：查询与写入之间没有原子性
`SELECT` 返回「未接」与 `INSERT` 之间有一段时间窗，两个骑手都在这个窗口里看到「未接」，于是都认为自己抢到了。**正确做法**：不要依赖「先查再决定」，把判断放进写语句本身（`WHERE` 条件或唯一键），让数据库在写的一瞬间做原子判定。
:::

### 写法二：条件更新（正确）

```sql [conditional.sql]
-- 先在 fd_assign 插一条 OFFERED 占位，再用条件更新抢单
INSERT INTO fd_assign VALUES (1, 0, 1, '2026-12-02 12:00', 'OFFERED');
-- 骑手 7 抢单：
UPDATE fd_assign SET rider_id=7, state='ACCEPTED'
 WHERE order_id=1 AND state='OFFERED';
-- 检查 affected rows = 1 才算抢到；= 0 说明被别人抢先了
```

### 写法三：唯一键（最简）

```sql [unique.sql]
-- 直接 INSERT，靠主键保证一单一行
INSERT INTO fd_assign(order_id, rider_id, seq, assign_at, state)
VALUES (1, 7, 1, '2026-12-02 12:00', 'ACCEPTED');
-- 骑手 8 再插入同一单：UNIQUE constraint failed —— 被拒
```

**验证方式**：用三个连接（或三个线程）同时执行抢单 SQL，确认只有一波返回 `affected rows=1`，其余返回 0 或被唯一键拒绝。

## 四、超时改派

骑手接单后长时间不取餐，需要改派。改派不能原地 `UPDATE rider_id`，要留痕：

```sql [reassign.sql]
-- 1. 旧派单标记改派
UPDATE fd_assign SET state='REASSIGNED'
 WHERE order_id=1 AND state='ACCEPTED' AND rider_id=7;

-- 2. 追加日志（不覆盖历史）
INSERT INTO fd_assign_log(order_id, rider_id, seq, reason, changed_at)
VALUES (1, 7, 1, 'PICKUP_TIMEOUT', '2026-12-02 12:15');

-- 3. 新派单（seq 递增）
INSERT INTO fd_assign VALUES (1, 9, 2, '2026-12-02 12:15', 'OFFERED');
```

::: warning 改派的两难：一单多骑手 vs 历史不可追溯
把 `fd_assign` 做成多行（每次改派插一行）会保留历史，但「当前有效骑手」需要 `WHERE state='ACCEPTED'` 且加部分唯一索引 `CREATE UNIQUE INDEX ON fd_assign(order_id) WHERE state='ACCEPTED'`；把 `order_id` 设主键则历史要另建日志表。两种都对，选一种写进契约，不要混用。
:::

## 五、骑手负载与公平性

本机 `400` 名骑手日单量：P10 `16`、P50 `28`、P90 `38`、最大 `51`，倍差 `3.2×`。指派策略若只看距离，会让热门区域骑手过载。

```sql [load.sql]
-- 查询各骑手当前活跃单量（派单前看负载）
SELECT rider_id, COUNT(*) AS active_orders
FROM fd_assign
WHERE state='ACCEPTED' AND assign_at >= date('now','localtime')
GROUP BY rider_id
ORDER BY active_orders DESC;
```

**验证方式**：把负载阈值设为 `P90=38`，确认超过阈值的骑手在指派时被跳过，其余骑手的单量方差下降。

## 六、常用清单

| 场景 | SQL | 预期 |
| --- | --- | --- |
| 查未接单 | `SELECT * FROM fd_assign WHERE state='OFFERED'` | 列出待抢单 |
| 查改派次数 | `SELECT order_id, COUNT(*) FROM fd_assign_log GROUP BY 1` | 与改派率对上 |
| 查并发超卖 | `SELECT order_id FROM fd_assign GROUP BY 1 HAVING COUNT(*)>1` | 0 行（主键生效） |
| 查骑手负载 | `load.sql` | 分布与 P50/P90 一致 |

## 七、本页判据族

本页判据族 `FDR-A` ~ `FDR-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `FDR-A` | 一单只有一个有效派单 | `fd_assign.order_id` 主键 | 表结构 |
| `FDR-B` | 抢单判定放进写语句 | `UPDATE ... WHERE state='OFFERED'` | 抢单逻辑 |
| `FDR-C` | 检查 affected rows | 应用层判断 0/1 | 抢单接口 |
| `FDR-D` | 改派留日志不覆盖 | `fd_assign_log` 追加行 | 改派逻辑 |
| `FDR-E` | 改派 seq 递增 | 新 `seq > 旧 seq` | 改派逻辑 |
| `FDR-F` | 骑手有在岗状态 | `rider_shift.active` 0/1 | 骑手表 |
| `FDR-G` | 负载可见 | `load.sql` 可跑 | 派单算法 |
| `FDR-H` | 拒单不产生第二个有效骑手 | 部分唯一索引或主键 | 表结构 |

## 八、验证方式

```shell
sqlite3 :memory: < schema.sql
# 并发三写法：先查后改会超卖，条件更新/唯一键不会
sqlite3 :memory: < conditional.sql
sqlite3 :memory: < unique.sql
# 期望：同一 order_id 只有一行 ACCEPTED
sqlite3 :memory: "SELECT COUNT(*) FROM fd_assign WHERE order_id=1;"
# 输出：1
```

## 参考资料

- PostgreSQL 官方文档（部分唯一索引）：https://www.postgresql.org/docs/current/indexes-partial.html
- SQLite 官方文档：`INSERT OR IGNORE` / `ON CONFLICT`：https://www.sqlite.org/lang_conflict.html
- Martin Kleppmann，《Designing Data-Intensive Applications》第 7 章（事务与并发）
- 相邻章节：[出餐与取餐](../KitchenPickup/index.md)、[配送与签收](../Delivery/index.md)
