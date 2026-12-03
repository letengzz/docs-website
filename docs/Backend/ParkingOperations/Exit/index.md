# 出场：免费边界与跨零点

出场那一刻要做两个判断：这单免费吗？这单算哪一天？两个判断都涉及「谁的表在计时」。本页用实测读数说明为什么 30 与 31 分钟之间能差出 178,165.00 元，以及跨零点为什么让过夜单多收 17.33%。

## 一、免费时长：两个时钟，两个答案

![免费时长的边界：30 与 31 分钟之间](../assets/pk-boundary.svg)

规则：30 分钟内免费，超过 30 分钟按首小时 10 元起算。两种时钟读数：

| 时钟 | 免费单数 | 占比 | 分母 |
| --- | --- | --- | --- |
| 道闸 `entry_at/exit_at` | `68,460` | `20.72%` | `330,431` 次入场 |
| 地磁 `sensor_minutes` | `76,865` | `23.26%` | 同上 |
| 跨边界（一边免一边不免） | `10,051` | `3.04%` | 同上 |

金额差 `178,165.00` 元，平均每个跨边界单约 `17.72` 元。图的右端写着 `0.00` 与 `10.00` 两个金额——**这不是「差 1 分钟收 10 元」的四舍五入问题，而是两套时间源在真实停车里的系统性分歧。**

```python [free_boundary.py]
FREE_MIN = 30
def fee_cents(duration_min: int) -> int:
    if duration_min <= FREE_MIN:
        return 0
    # 首小时 10 元；超出后每满 60 分钟加 5 元；单日封顶 60 元
    extra = max(0, -(-(duration_min - FREE_MIN) // 60) - 1)
    return min(6000, 1000 + 500 * extra)
```

`45 → 1,000` 分、`120 → 1,500` 分、`25h → 6,000` 分。边界是**闭区间** `≤30` 免费，`31` 开始收费；写成 `<30` 会让正好 30 分钟的单收费。

::: danger 三个出场错法
1. **用 `sensor_minutes` 计费**：地磁滞后 `0~6 min` 且故障时会多报 `20~240 min`，免费单被误收。正确做法：计费只用 `session.entry_at/exit_at`，地磁时长存 `sensor_minutes` 供差异查询。
2. **把边界写成 `< FREE_MIN`**：正好 30 分钟的单会被收费。正确做法：`<=`。
3. **出场事件到达时才算 `exit_at`，却用设备上报时间覆盖**：补传会把已经冻结的账改掉。正确做法：`TO_PAY` 之后 `exit_at` 只读，补传写 `exit_event` 表并留痕。
:::

## 二、跨零点：同一夜两套封顶

![跨零点：同一夜，两套封顶](../assets/pk-midnight.svg)

费率有「单日封顶 60 元」。两种解释：

| 口径 | 做法 | 本机读数 |
| --- | --- | --- |
| 自然日切 | 过零点重新计一次封顶 | `2,945,880.00` 元 |
| 滚动 24h | 一次入场一个周期，只封顶一次 | `2,510,685.00` 元 |

过夜单 `51,740` 笔（`15.66%`），两口径相差 `17.33%`。再叠加相机时钟漂移：最大 `90 s` 的偏差让 `4,035` 笔（`7.8%` 的过夜单）被归到错误的 `day_key`，日报表在 00:00~00:02 之间系统性偏低。

```sql [day_key.sql]
-- day_key 由应用按 UTC+8 显式计算，不能让 SQLite 自己猜
UPDATE parking_session
   SET day_key = strftime('%Y-%m-%d', entry_at, '+8 hours')
 WHERE day_key IS NULL AND entry_at IS NOT NULL;
```

::: tip 一条纪律
**封顶口径写进 `fee_snapshot`，不写在代码注释里。** 同一个车场在不同月份换过口径时，历史账单必须按当时的口径可复算。
:::

## 三、出场的四步写入

| 步 | 动作 | 约束 |
| --- | --- | --- |
| ① 落出场事件 | `exit_event(plate, lot, at, source)` | 原始时间不覆盖 |
| ② 冻结时间 | `session.exit_at = :normalized_utc` | 只在 `PARKING` 状态可写 |
| ③ 生成账单 | `fee_cents` + `fee_snapshot` 一次写完 | `TO_PAY` 状态 |
| ④ 释放车位 | 同事务 `parking_space.state='FREE'` | 见[停放章](../Parking/index.md) |

第 ② 与第 ④ 必须在同一个事务里；分开写会出现「账已生成但车位还满着」的误拒，本机这类误拒占满位拒绝的 `31%`。

### 三个时区写法对照

同一个 `2026-09-01 16:30:00`，放在不同时区语义下属于不同的一天：

| 写法 | 存储含义 | 日切结果 | 评价 |
| --- | --- | --- | --- |
| 设备本地时间直接存 | 无时区标记 | 设备漂移 90 s 就归错日 | 不可用 |
| UTC 存储 + 展示层转 +8 | 时刻唯一 | 16:30 UTC = 次日 00:30 北京 | 正确但需显式 `day_key` |
| 带 offset 的 `timestamptz` | 时刻唯一 | 由会话时区决定展示 | 生产 PG 推荐 |

SQLite 没有 `timestamptz`，本册统一用 UTC 文本 + 显式 `day_key`；生产换 PostgreSQL 18 后把 `entry_at` 改为 `timestamptz`，查询仍按 UTC 比较，展示层才转 Asia/Shanghai。

## 四、可复核的读数怎么取

```sql [boundary_audit.sql]
SELECT
  SUM(CASE WHEN CAST(julianday(exit_at)-julianday(entry_at) AS REAL)*1440 <= 30
           THEN 1 ELSE 0 END) AS free_by_gate,
  SUM(CASE WHEN sensor_minutes <= 30 THEN 1 ELSE 0 END) AS free_by_sensor,
  SUM(CASE WHEN (CAST(julianday(exit_at)-julianday(entry_at) AS REAL)*1440 <= 30)
              <> (sensor_minutes <= 30) THEN 1 ELSE 0 END) AS crossed
FROM parking_session
WHERE exit_at IS NOT NULL;
```

预期输出（本机）：`68460 | 76865 | 10051`。若三列相等，说明数据里没有注入地磁差异，读数不可用于验证本章。

## 五、与其他专题的分工

| 专题 | 它回答什么 | 本册回答什么 |
| --- | --- | --- |
| [时间同步与时钟治理](../../../Ops/ClockSync/Overview/index.md) | 校时、闰秒与回拨 | 归日与封顶用哪只表 |
| [营销计价与优惠分摊](../../PricingPromotion/Overview/index.md) | 优惠在商品行间分摊 | 时长券与金额券的先后 |
| [账务与差异归因](../../Ledger/Reconciliation/index.md) | 未达账项怎么调节 | 跨日形状在停车里的表现 |

## 六、本页判据族

本页判据族 `PKX-A` ~ `PKX-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `PKX-A` | 免费边界为闭区间 | 30 分钟免费 / 31 分钟收费 | 计费函数 |
| `PKX-B` | 计费只用冻结时间 | 计费 SQL 不引用 `sensor_minutes` | 计费逻辑 |
| `PKX-C` | 地磁差异有独立列 | `sensor_minutes` 非空可查 | 表结构 |
| `PKX-D` | `TO_PAY` 后 `exit_at` 只读 | 补传写 `exit_event` 不改停单 | 触发器 |
| `PKX-E` | `day_key` 显式计算 | SQL 按 `+8 hours` 计算 | 日切任务 |
| `PKX-F` | 封顶口径写进快照 | `fee_snapshot` 含 `cap_basis` | 账单写入 |
| `PKX-G` | 出场与释放同事务 | 两条 UPDATE 在一个事务内 | 出场逻辑 |
| `PKX-H` | 跨边界单数可复核 | 审计 SQL 输出 68,460 / 76,865 / 10,051 | 验证 SQL |

## 七、验证方式

1. 执行 `boundary_audit.sql`，确认三列分别为 `68460 / 76865 / 10051`；
2. 调用 `fee_cents(30)` 与 `fee_cents(31)`，确认输出 `0` 与 `1000`；
3. 把一条 `TO_PAY` 单的 `exit_at` 改为更早时间，确认被触发器或状态守卫拒绝。

## 参考资料

- SQLite 官方文档：日期与时间函数 `strftime` / `julianday`（https://www.sqlite.org/lang_datefunc.html）
- IANA 时区数据库：Asia/Shanghai 的 UTC+8 固定偏移（https://www.iana.org/time-zones）
- 本站 [时间同步与时钟治理](../../../Ops/ClockSync/Overview/index.md)
