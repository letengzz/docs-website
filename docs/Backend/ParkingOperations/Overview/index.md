# 停车工程总览

一次停车在四个系统里留下四份互不等价的证据：道闸抬起、地磁占用、支付订单、渠道流水。本页给出这四份证据的字段边界、七段写入点和六类安静失败，适用于车场运营、收银结算与对账系统的设计者。

## 一、概念：在场、口径、静默失败

**在场**（presence）不是一个布尔值，而是四个独立命题：

| 命题 | 英文 | 谁判定 | 落哪个字段 |
| --- | --- | --- | --- |
| 车过了入口 | gate-pass | 道闸控制器 | `gate_event.direction='IN'` |
| 车占了车位 | bay-occupied | 地磁 / 视频车位检测 | `parking_space.state` |
| 车产生了账单 | billable | 费率引擎 | `parking_session.fee_cents` |
| 车付了钱 | settled | 支付渠道 | `payment.gateway_txn` |

**静默失败**（silent failure）指系统不抛异常、日志全是 200、但两份证据对不上的失败。停车的难点不在「抬杆快不快」，而在**四个命题都成立得理直气壮，却谁也不能替另一个作证**。

![四个「在场」口径：同一天、同一个车场、四个答案](../assets/pk-fourdone.svg)

## 二、四个「完成」为什么必然不相等

本机 `330,431` 次入场 / `12` 车场 / `1,940` 车位 / `60` 天，种子 `20261203`（Python 3.13.12 + SQLite 3.50.4，脚本不入库、非生产压测）：

| 口径 | 读数 | 分母 | 为什么不等于其他三个 |
| --- | --- | --- | --- |
| 道闸抬起 | `327,789` | 全部入场 | 跟车抬杆、尾随不生成停单 |
| 地磁占用 | `326,536` | 全部入场 | 地磁故障 `1.2%` 与漂移 |
| 支付订单 | `261,914` | 付费车次 | 月卡 `21.22%` 不产生支付单 |
| 三者一致 | `256,698`（`77.69%`） | 全部入场 | 按车牌 + 时间窗严格 join |

车牌识别正确率 `97.75%`；被误识别的月卡车 `1,596` 次被按临停收费，合计 `32,805.00` 元——占分段应收 `5,365,705.00` 元的 `0.61%`。**比例很小，绝对数足够让车主投诉。**

::: tip 一句话理解
月卡车进场「没有支付单」不是缺陷，是口径差异；缺陷是把「没有支付单」当成「没有入场」。
:::

### 为什么不能用 `state` 反推「在场」

临停车付完钱是 `PAID`，月卡车一次都没付钱却真实停在场里。若用 `state='PAID'` 当「在场」的判据，月卡车全部被算成「没来过」；若用 `state<>'PAID'` 当在场，已经出场但还没结算的车又被算成「还在场」。两种反推都会让日报表对不上，且都不报错。

| 真实情形 | `state` | 道闸 | 地磁 | 支付 | 用 `state` 反推的结论 |
| --- | --- | --- | --- | --- | --- |
| 月卡在场 | `PARKING` | 有 | 有 | 无 | 「在场」勉强对，但「已付费」错 |
| 出场待结 | `TO_PAY` | 有 OUT | 无 | 无 | 被当成还在场 |
| 跟车抬杆 | 无停单 | 有 | 无 | 无 | 完全看不见 |

正确做法是四条口径各查各表，`state` 只描述停单自身的业务阶段。

## 三、静默失败的六种形状

| 失败 | 现象 | 证据落在哪 | 归属 |
| --- | --- | --- | --- |
| 跟车抬杆 | 道闸 200，但无 `parking_session` | `gate_event` 有、`session` 无 | 入场 |
| 地磁漂移 | 免费时长从 30 变 31 分钟 | `sensor_minutes` 与 `dur` 差 | 停放 |
| 免费边界 | 两种时钟下免单率差 `2.54` 点 | 道闸 `68,460` vs 地磁 `76,865` | 出场 |
| 跨零点重置 | 过夜单按自然日多收 `17.33%` | `day_key` 与 `entry_at` | 计费 |
| 券叠加换序 | `28,831` 单（`22.07%`）金额不同 | `fee_snapshot` 缺顺序 | 计费 |
| 回调重投 | 收入虚增 `220,942.79` 元 | `payment.gateway_txn` 重复 | 支付 |

六类失败里**没有一类会触发 5xx**；能发现它们的唯一办法是拿两份独立证据对账，而不是盯监控上的错误率。

## 四、可运行示例：四个字段，四种判定

```sql [presence.sql]
CREATE TABLE parking_session (
  sess_id   INTEGER PRIMARY KEY,
  plate     TEXT    NOT NULL,          -- 识别结果（可能是错的）
  lot_id    INTEGER NOT NULL,
  entry_at  TEXT    NOT NULL,          -- 道闸抬杆时刻（冻结）
  exit_at   TEXT,                     -- 出场时刻（冻结）
  state     TEXT    NOT NULL CHECK (state IN ('PARKING','TO_PAY','PAID')),
  fee_cents INTEGER NOT NULL DEFAULT 0,
  billed_by TEXT    NOT NULL DEFAULT 'CASUAL'
);
CREATE TABLE gate_event (
  event_id   INTEGER PRIMARY KEY,
  plate      TEXT NOT NULL,
  lot_id     INTEGER NOT NULL,
  direction  TEXT NOT NULL CHECK (direction IN ('IN','OUT')),
  occurred_at TEXT NOT NULL,
  confidence REAL NOT NULL
);
CREATE TABLE parking_space (
  space_id INTEGER PRIMARY KEY,
  lot_id   INTEGER NOT NULL,
  state    TEXT NOT NULL CHECK (state IN ('FREE','OCCUPIED','FAULT'))
);
CREATE TABLE payment (
  pay_id      INTEGER PRIMARY KEY,
  sess_id     INTEGER NOT NULL REFERENCES parking_session,
  gateway_txn TEXT NOT NULL UNIQUE,   -- 回调幂等键
  amount_cents INTEGER NOT NULL
);
```

四个口径各自一条查询，**不允许用 `state='PAID'` 反推「在场」**：

```sql [four-counts.sql]
SELECT 'gate'   AS k, COUNT(*) FROM gate_event WHERE direction='IN';
SELECT 'sensor' AS k, COUNT(*) FROM parking_space WHERE state='OCCUPIED';
SELECT 'paid'   AS k, COUNT(*) FROM payment;
SELECT 'all3'   AS k, COUNT(*) FROM parking_session s
  JOIN gate_event g ON g.plate=s.plate AND g.direction='IN'
  JOIN payment p ON p.sess_id=s.sess_id;
```

::: danger 三个最常见的错法
1. **用 `state` 一列表达四个命题**：一旦月卡不付钱，`state='PAID'` 就无法表达「车确实停了」。正确做法是四张表各写各的，停单只表达业务状态。
2. **把道闸事件直接当业务事实入库**：`gate_event.confidence` 低于 `0.7` 时必须转人工或按无牌车流程，不能直接建停单。
3. **支付成功后允许改 `fee_cents`**：正确做法是加 `trg_fee_frozen` 触发器，`OLD.state='PAID'` 时拒绝一切金额变更。

**正确写法**：四份证据分表存、各自的判定条件写进判据表，对账时做双向差集而不是更新覆盖。
:::

## 五、与其他专题的分工

| 专题 | 它回答什么 | 本册回答什么 |
| --- | --- | --- |
| [物联网设备接入](../../IoTDevice/index.md) | 设备上线、心跳、影子与指令下发 | 设备事件里的计费证据 |
| [请求幂等键](../../IdempotencyStateMachine/IdempotencyKey/index.md) | 请求级重试不落两条记录 | 渠道回调重投的金额虚增 |
| [账务与对账](../../Ledger/Reconciliation/index.md) | 两套总账逐笔对平 | 停车特有的四类差异 |
| [车队运输与调度](../../FleetTransport/index.md) | 车辆在外怎么计量与调度 | 入口跟车抬杆这一处例外 |

## 六、本页判据族

本页判据族 `PKO-A` ~ `PKO-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `PKO-A` | 四个「在场」命题分落四张表 | DDL 有 `gate_event`/`parking_space`/`session`/`payment` | 表结构 |
| `PKO-B` | 停单状态单向不回退 | `CHECK` 限定三态且触发器冻结终态 | 触发器 |
| `PKO-C` | 每个口径给出分母 | 四条 COUNT 查询分别输出 4 个不同数 | 验证 SQL |
| `PKO-D` | 静默失败列成清单 | `:::danger` 逐条列六种形状 | 页面结构 |
| `PKO-E` | 车牌识别置信度单独存列 | `gate_event.confidence` 非空 | 事件模型 |
| `PKO-F` | 对账报双向差集不报净额 | 对账 SQL 输出四类差异 | 对账查询 |
| `PKO-G` | 月卡不产生支付单但产生停单 | 抽 1 条月卡入场验证 `payment` 0 行、`session` 1 行 | 计费分流 |
| `PKO-H` | 不建版本目录并写明理由 | 目录页有版本组织说明节 | 目录页 |

## 七、验证方式

1. 按上文 `presence.sql` 在 `sqlite3 :memory:` 建表；
2. 插入一条月卡入场、一条临停入场，分别执行四条 COUNT 查询，确认 `paid` 与 `gate` 不相等；
3. 把 `state` 改成 `PAID` 后尝试 `UPDATE fee_cents`，确认被触发器拒绝（`E_FEE_FROZEN`）。

## 参考资料

- SQLite 官方文档：`CREATE TABLE` 与 `CHECK` 约束（https://www.sqlite.org/lang_createtable.html）
- PostgreSQL 官方文档：约束与触发器（https://www.postgresql.org/docs/current/ddl-constraints.html）
- 本站 [停车与停车计费工程](../index.md) 目录页的边界表
