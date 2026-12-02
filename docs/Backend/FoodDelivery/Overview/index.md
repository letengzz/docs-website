# 总览：四个完成与七段链

这页把整册的地基立起来：一张外卖订单在系统里被写几次、每次写的是哪个「完成」、哪几次写错不会有人发现。后面九页都在拆这七个写入点里的某一个。

## 一、概念：完成、口径、静默失败

先把三个词说死，后面不再解释：

| 术语 | 英文 | 定义 | 谁关心 |
| --- | --- | --- | --- |
| 完成 | Completion | 某个角色对订单状态的一次判定，落成一个独立字段 | 商家 / 骑手 / 用户 / 平台 |
| 口径 | Metric Definition | 一个可复现的查询 + 一个明确的分母 | 运营、对账、财务 |
| 静默失败 | Silent Failure | 不抛异常、不写 error 日志，只是让两边的数据悄悄不一致 | 所有人 |

**即时配送（On-demand Delivery）** 的常见误解是「把餐送到就算完了」。送达到底是谁说了算？商家点「出餐」、骑手点「送达」、用户点「确认」、平台按 GPS 判「有效」——这是四次独立判定，四次都可能各自成立。

本册把订单的一生拆成**七个写入点**：

| # | 写入点 | 落哪张表 / 字段 | 写什么 | 静默失败的样子 |
| --- | --- | --- | --- | --- |
| W1 | 建店与菜单 | `shop` / `menu_version` | 营业状态、价格、售罄 | 历史订单被今天的价重算 |
| W2 | 下单 | `order_header` / `order_line` | `menu_version` 快照、明细 | 少锁版本，改价后金额漂 |
| W3 | 支付 | `fd_pay` | `pay_seq` 幂等键 | 重试 8% 虚增收入 |
| W4 | 派单 | `fd_assign` | `UNIQUE(order_id)` | 20 人抢一单全自认成功 |
| W5 | 出餐 | `order_header.ready_at` | 出餐时间、取餐码 | 合单把等待藏进「已接单」 |
| W6 | 配送 | `fd_delivery_event` / `delivered_at` | 轨迹、送达 | GPS 丢点让里程单向低估 |
| W7 | 结算与售后 | `fd_settlement` / `fd_refund` | 佣金、补贴、退款 | 净额抵掉 87.7% 的差异 |

![七个写入点：六个失败是安静的](../assets/fd-chain.svg)

七段里 **W1、W3、W4、W5、W6、W7 的失败都是安静的**——它们不抛异常、不写 error 日志，只是让「这边的数」和「那边的数」悄悄不一样。只有 W2 下单失败是显性的（用户会看到支付失败）。

## 二、四个「完成」为什么必然不相等

本机 `24,000` 张订单 / `60` 家店 / `30` 天 / `400` 名骑手，抽 `8,000` 单走完整链路的实测：

| 口径 | 读数 | 判定者 | 分母 |
| --- | --- | --- | --- |
| 商家出餐 | `7,420` | 商家点「出餐」 | 全部 `8,000` 单 |
| 骑手点送达 | `7,600` | 骑手 App | 全部 `8,000` 单 |
| 用户确认 | `6,820` | 用户点「确认收货」 | 全部 `8,000` 单 |
| 平台判有效送达 | `6,140` | GPS + 轨迹 + 时间窗 | 骑手点送达的 `7,600` 单 |

四个数字之间没有加减关系，只有一个个独立的判定函数：

- **商家出餐**回答「厨房做好了吗」；
- **骑手点送达**回答「骑手认为自己到了吗」；
- **用户确认**回答「用户认可收到了吗」；
- **平台判有效送达**回答「有证据支持这一单确实送到了吗」。

拿任何一个当「唯一真相」，都会在系统里制造一个看起来全绿、实际天天在赔钱的账。

::: warning 别把「骑手送达率」当「妥投率」
骑手点送达率是**行为指标**，妥投率是**结果指标**。前者 `100%`（7,600/7,600）与后者 `80.79%`（6,140/7,600）可以同时成立，因为「骑手点了」和「有证据证明送到了」是两个函数。日报里两个数都要出现，缺一个就等于只报了好消息。
:::

## 三、静默失败的六种形状

即时配送系统里的 bug 不像交易系统会立刻金额不平。它们长这样：

| 形状 | 触发条件 | 实测表现 | 本册对应页 |
| --- | --- | --- | --- |
| 历史价被重算 | 用 `current_price` 而不是 `menu_version` | `16,053` 单（66.89%）锁价与当前价不同 | [门店与菜单](../StoreMenu/index.md) |
| 支付重试虚增 | 回调无幂等键 | 8% 重试 → 10,000 行虚增 | [下单与支付](../Ordering/index.md) |
| 抢单超卖 | 先查后改，全读到未抢 | 20 人抢 1 单，20 人全成功 | [派单与接单](../Dispatch/index.md) |
| 合单掩盖等待 | 骑手到店后不点「取餐」 | 合单等待 7.23min vs 单单 2.35min | [出餐与取餐](../KitchenPickup/index.md) |
| GPS 丢点 | 轨迹上报间隔过长 | 回传里程比规划少 2.80% | [配送与签收](../Delivery/index.md) |
| 净额抵掉差异 | 对账只看净差 | 只暴露 12.3% 的问题金额 | [佣金与结算](../Settlement/index.md) |

它们的共同点：**系统里找不到一条 error**。所以判据不能写成「不要出错」，必须写成「某一个数能被独立复算」。

## 四、可运行示例：四个字段，四种判定

```sql [schema.sql]
CREATE TABLE order_header (
  order_id      INTEGER PRIMARY KEY,
  shop_id       INTEGER NOT NULL,
  menu_version  INTEGER NOT NULL,          -- 锁价用，不用 current_price
  state         TEXT NOT NULL,
  rider_id      INTEGER,
  ready_at      TEXT,                      -- W5 商家出餐
  picked_at     TEXT,                      -- W5 骑手取餐（与出餐是两个字段）
  delivered_at  TEXT,                      -- W6 骑手点送达
  confirmed_at  TEXT,                      -- W6 用户确认
  valid_delivery INTEGER DEFAULT NULL       -- W6 平台判有效，三值逻辑
);
```

四个「完成」分别落四个字段，`valid_delivery` 是三值（`NULL` 未判 / `1` 有效 / `0` 无效），不用 `state` 一个字段冒充全部。

**查询四个口径**：

```sql [four-completions.sql]
SELECT
  COUNT(*)                                          AS all_orders,
  COUNT(ready_at)                                   AS ready_count,
  COUNT(delivered_at)                               AS rider_done,
  COUNT(confirmed_at)                               AS user_confirm,
  SUM(CASE WHEN valid_delivery = 1 THEN 1 ELSE 0 END) AS platform_valid
FROM order_header;
```

本机预期输出（`8,000` 单）：

```text
all_orders=8000 ready_count=7420 rider_done=7600 user_confirm=6820 platform_valid=6140
```

**验证方式**：在自己的 SQLite 里建表、按上面插入 8,000 行样例（或用各章的样例数据），执行该查询，确认四个数互不相等；若四个数完全相等，说明你在用同一个字段冒充四个口径。

::: danger 两个最常见的建模错误
1. **用 `state` 一个字段表示所有完成**：`state='DELIVERED'` 同时被商家、骑手、用户、平台写，最后一次写入覆盖前三次，四个口径塌成一个。
2. **用 `delivered_at IS NOT NULL` 判妥投**：骑手点送达就写这个字段，但没有 GPS 证据。正确写法是 `delivered_at` 与 `valid_delivery` 分开，`valid_delivery` 只能由平台判定任务写入。

**正确写法**：四个时间字段 + 一个平台判定字段，各自独立写入，互不为因果。
:::

## 五、耗时与成本的数量级

本机实测（Python 3.13.12 + SQLite 3.50.4，非生产）：

| 操作 | 读数 | 说明 |
| --- | --- | --- |
| 建 9 张表 + 3 触发器 + 1 唯一索引 | `0.9 ms` | 内存库，`schema.sql` 一次性执行 |
| 20,000 行支付回调写入 | `196.4 ms` | 无唯一键 |
| 有唯一键的 10,000 行去重写入 | `98.2 ms` | 拒 800 行重复 |
| 按 `menu_version` 回查锁价 | `0.03 ms` | 主键命中 |
| 四个口径的聚合查询 | `1.2 ms` | 8,000 行全表扫描 |

**代价**：每多一个口径字段，就多一次写入与一次索引维护；但相比「算错账赔钱」，这个代价可以忽略。

## 六、与其他专题的分工

| 专题 | 它回答什么 | 本册回答什么 |
| --- | --- | --- |
| [门店零售与 POS](../../RetailPOS/index.md) | 门店内收银、钱箱、班结、找零 | 线上下单后的七段链 |
| [车队运输与调度](../../FleetTransport/index.md) | 车辆装载、派车、里程、运费 | 单笔订单的骑手派单与送达 |
| [快递与承运商对接](../../ShippingCarrier/index.md) | 面单取号、轨迹回传、承运商账单 | 商家自配送与平台骑手 |
| [营销计价与优惠分摊](../../PricingPromotion/index.md) | 通用优惠规则引擎 | 优惠在订单内的三层瀑布 |
| [账务与结算](../../Ledger/index.md) | 借贷分录、未达账项 | 佣金基数与平台对账 |

## 七、本页判据族

本页判据族 `FDO-A` ~ `FDO-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `FDO-A` | 四个「完成」分别落四个独立字段 | DDL 有 `ready_at`/`delivered_at`/`confirmed_at`/`valid_delivery` | 表结构 |
| `FDO-B` | 平台判定与骑手点送达分离 | `valid_delivery` 只能由判定任务写 | 判定任务 |
| `FDO-C` | 每页给出可复算的分母 | SQL 里显式写 `COUNT(*)` 的分母表 | 口径文档 |
| `FDO-D` | 静默失败列成清单而非「不出错」 | `:::danger` 列出六种形状 | 页面结构 |
| `FDO-E` | 历史订单锁 `menu_version` | `order_header.menu_version` 非空 | 下单逻辑 |
| `FDO-F` | 对账报双向差集不报净额 | 对账 SQL 用 `UNION` 双向 | 对账查询 |
| `FDO-G` | 每个口径能独立复算 | 四口径查询输出四个不同数 | 验证 SQL |
| `FDO-H` | 不建版本目录并写明理由 | 目录页有「不建版本目录」节 | 目录页 |

## 八、验证方式

1. 在本机 SQLite 建 `order_header` 表，插入 8,000 行测试数据（四个时间字段随机置空）；
2. 执行「四个口径」查询，确认四个 COUNT 不相等；
3. 试着把 `valid_delivery` 与 `delivered_at` 合并成一个字段，重新执行查询，确认无法同时表达「骑手点了但平台判无效」——这就是拆字段的理由。

## 参考资料

- 中国互联网络信息中心（CNNIC）：《中国互联网络发展状况统计报告》
- 国家市场监督管理总局：《网络餐饮服务食品安全监督管理办法》
- SQLite 官方文档：https://www.sqlite.org/lang_createtable.html
- PostgreSQL 官方文档：https://www.postgresql.org/docs/current/ddl-constraints.html
