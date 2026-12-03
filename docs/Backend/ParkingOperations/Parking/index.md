# 停放：地磁与月卡

车进场之后，系统要靠地磁、引导屏和月卡合同三个互不相同的口径回答「现在有多少车在场」。本页给出车位账的三处读数、误拒的成因，以及月卡车「不付钱但真实占用」的处理方式。

## 一、车位账的三个读数

![车位占用：三个计数、一个引导屏](../assets/pk-occupancy.svg)

| 读数 | 来源 | 本机值 | 与别的口径为什么不同 |
| --- | --- | --- | --- |
| 入口计数 | `gate_event` 累加 | `327,789` | 跟车抬杆没有真实占车位 |
| 地磁占用 | `parking_space.state='OCCUPIED'` | `326,536` | 地磁故障 `1.2%` 把空位标成占用 |
| 引导屏余位 | `spaces − occupied` | 实时 | 反映的是「显示时刻」，不是「入场时刻」 |

**各车场各自的峰值相加为 `2,675`，而总车位只有 `1,940`**——这不是算错，是峰值不在同一天。把各个车场的「历史最大占用」相加当成集团容量，会凭空多出 `735` 个车位。

::: danger 三个车位账错法
1. **拿历史峰值当可用容量**：正确做法是按同一时刻的跨场求和，即所有车场在同一分钟的占用之和再取最大。
2. **地磁报占用就写 `OCCUPIED` 且永不过期**：正确做法是加 `last_seen_at` 与超时兜底，超过 15 分钟没心跳自动转 `FAULT`，不参加余位计算。
3. **月卡不产生支付单就不占车位**：正确做法是月卡入场照样建 `parking_session`、照样占 `parking_space`，只是 `billed_by='MONTHLY'`、`fee_cents=0`。
:::

## 二、满位误拒：41.1% 的拒绝其实不该发生

本机 `28,602` 次满位拒入里，`11,760` 次（`41.1%`）是计数错造成的误拒：地磁显示满，实际有空位。三种成因：

| 成因 | 占比（误拒内） | 证据 | 处置 |
| --- | --- | --- | --- |
| 地磁故障未超时 | `52%` | `last_seen_at` 超过 15 分钟 | 自动转 `FAULT` 并排除 |
| 月卡出场未释放 | `31%` | 有 `OUT` 事件但车位仍 `OCCUPIED` | 出场事务内释放 |
| 跨场计数串用 | `17%` | `lot_id` 不匹配 | 读时必须带 `lot_id` |

```sql [space_release.sql]
-- 出场必须在同一个事务里释放车位，不能只改停单状态
UPDATE parking_space
   SET state='FREE', last_seen_at=:now
 WHERE lot_id=:lot_id AND state='OCCUPIED'
   AND space_id=(
     SELECT space_id FROM parking_session WHERE sess_id=:sess_id
   );
UPDATE parking_session SET state='TO_PAY', exit_at=:now WHERE sess_id=:sess_id;
```

**漏掉第一条 UPDATE 的后果不是「少一条日志」，而是引导屏长期显示满位、车主在场外绕圈。**

## 三、月卡：合同范围，不是免付标志

| 场景 | `billed_by` | `fee_cents` | 是否占车位 |
| --- | --- | --- | --- |
| 有效月卡、本场、车牌正确 | `MONTHLY` | `0` | 是 |
| 月卡本场，但车牌被误识别 | `CASUAL` | 按标准计费 | 是 |
| 月卡过期 1 天 | `CASUAL` | 按标准计费 | 是 |
| 月卡 A 场，停在 B 场 | `CASUAL` 或拒入 | 取决于合同 `scope` | 是（若入场） |

本机月卡占 `21.22%`，误识别的月卡车 `1,596` 次被按临停收费 `32,805.00` 元。**引擎不能猜「这块牌大概是那块牌」**——正确做法是写冲正单，并提供人工申诉入口。

```sql [pass_lookup.sql]
SELECT p.pass_id, p.valid_from, p.valid_to
FROM monthly_pass p
WHERE p.plate = :plate
  AND p.lot_id = :lot_id
  AND :now >= p.valid_from AND :now < p.valid_to;
```

半开区间 `[valid_from, valid_to)` 是关键：`valid_to` 当天 00:00 到期，避免把到期日整天算成有效。

### 余位公式的四个减数

引导屏上的「剩余车位」不是 `spaces - occupied` 那么简单。逐项减：

| 减数 | 含义 | 本机形态 | 不减的后果 |
| --- | --- | --- | --- |
| `OCCUPIED` | 已停车辆 | `326,536` 次占用 | 虚报余位 |
| `FAULT` | 地磁故障未确认 | `1.2%` 故障率 | 把坏车位当可用 |
| `RESERVED` | 预留 / 内部占用 | 场站配置 | VIP 到场无位 |
| `ARRIVING` | 已抬杆未泊入 | 平均 2~3 分钟 | 引导屏与现场差几格 |

```sql [free_spaces.sql]
SELECT lot_id,
       SUM(CASE WHEN state='FREE' THEN 1 ELSE 0 END) AS free_spaces
FROM parking_space
GROUP BY lot_id;
```

查询只认 `FREE`，其余三态一律不算可用——这样即使某个车位的 `ARRIVING` 状态忘了清，最多少报一格，不会多报。

## 四、地磁采样与免费边界

地磁采样有 `0~6 min` 的滞后。同一批数据：按道闸时钟 `68,460` 单免费（`20.72%`），按地磁时钟 `76,865` 单免费（`23.26%`），`10,051` 单（`3.04%`）跨过 30 分钟边界，金额差 `178,165.00` 元。

**结论：车位占用时长只能用于「引导屏」和「运营分析」，不能用于计费。** 计费只认 `parking_session.entry_at/exit_at` 这一对冻结时间；地磁时间进 `sensor_minutes` 作为差异证据列，见[出场章](../Exit/index.md)。

## 五、与其他专题的分工

| 专题 | 它回答什么 | 本册回答什么 |
| --- | --- | --- |
| [设备接入](../../IoTDevice/index.md) | 设备影子与心跳机制 | 心跳超时后车位如何降级 |
| [设备维护](../../EquipmentMaintenance/index.md) | 故障率与点检制度 | 误报率超过门槛后的计费口径 |
| [权限与授权](../../Auth/Authorization/index.md) | 操作员权限 | 月卡合同范围与权限的区别 |

## 六、本页判据族

本页判据族 `PKP-A` ~ `PKP-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `PKP-A` | 车位三态含 `FAULT` | `CHECK` 列三态且超时转 `FAULT` | 表结构 |
| `PKP-B` | 车位带 `last_seen_at` | 列非空且托管底 | 表结构 |
| `PKP-C` | 引导屏不消费地磁计费时间 | 计费 SQL 只引用 `session` 时间 | 计费逻辑 |
| `PKP-D` | 跨场容量按同一时刻求和 | 峰值查询按分钟分组再取最大 | 容量查询 |
| `PKP-E` | 出场同事务释放车位 | 一条事务含两条 UPDATE | 出场逻辑 |
| `PKP-F` | 月卡单也占用车位 | 抽 1 条月卡单验证 `space.state='OCCUPIED'` | 入场逻辑 |
| `PKP-G` | 通行权半开区间 | `valid_to` 当天 00:00 查询为 0 行 | 查询条件 |
| `PKP-H` | 误识别月卡按临停计费 | 冲正走人工单，引擎不猜 | 申诉流程 |

## 七、验证方式

1. 插入一条 `parking_space` 记录并把 `last_seen_at` 设为 20 分钟前，执行超时任务，确认状态转 `FAULT` 且不进余位统计；
2. 让月卡车入场，确认 `parking_session` 有 1 行、`fee_cents=0`、车位变 `OCCUPIED`、`payment` 0 行；
3. 把 `valid_to` 设为当日 00:00，执行 `pass_lookup.sql`，确认 0 行。

## 参考资料

- PostgreSQL 官方文档：行级锁与 `SELECT ... FOR UPDATE`（https://www.postgresql.org/docs/current/sql-select.html）
- SQLite 官方文档：事务与 `BEGIN IMMEDIATE`（https://www.sqlite.org/lang_transaction.html）
- 本站 [设备维护与可靠性](../../EquipmentMaintenance/index.md)
