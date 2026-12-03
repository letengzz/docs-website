# 核心概念与数据模型

停车系统有四个稳定实体——车场、车位、车辆、通行权——和一条会走的停单。本页把实体边界、停单三态与「快照不可变」的纪律写清楚，避免后面每一章都在同一处返工。

## 一、四个实体与一条停单

| 实体 | 英文 | 稳定身份 | 会变的部分 | 不进这张表的东西 |
| --- | --- | --- | --- | --- |
| 车场 | `lot` | `lot_id` | 车位数、费率版本 | 具体某次停车的事件 |
| 车位 | `parking_space` | `space_id` | `FREE`/`OCCUPIED`/`FAULT` | 车牌（车位不认识车） |
| 车辆 | `vehicle` | `plate` | 车辆类型、颜色 | 本次入场时间 |
| 通行权 | `monthly_pass` | `pass_id` | 生效区间、可停场范围 | 每次消费的金额 |
| 停单 | `parking_session` | `sess_id` | `state`、`exit_at`、`fee_cents` | 已经冻结的入场时间与费率 |

![免费边界：口径不同，答案不同](../assets/pk-boundary.svg)

这张图不是装饰：同一批数据按道闸时钟有 `68,460` 单（`20.72%`）免费，按地磁时钟有 `76,865` 单（`23.26%`）免费，`10,051` 单（`3.04%`）跨边界，金额差 `178,165.00` 元——免费单 `0.00` 元、跨一步 `10.00` 元。四个模型之所以必须各自保留自己的时间字段，原因就在这里。

**车场与车位是一对多；车辆与通行权是一对多（一人多牌、一场多卡）；停单是唯一把车辆与车场在某个时间段绑起来的事实表。** 任何「没有停单却有在场」的状态，都要能解释成三种合法情形之一：跟车抬杆、月卡异常、设备事件延迟。

## 二、停单三态与单向迁移

状态迁移写成三条不变量，而不是一张 ASCII 图：

- 出场事件把 `PARKING` 推进到 `TO_PAY`，逾期关单也推进到 `TO_PAY`；
- 支付成功把 `TO_PAY` 推进到 `PAID`；
- `PAID` 是终态，不允许再回到 `PARKING` 或 `TO_PAY`。

三态各自的可写入字段：

| 状态 | 可写 | 禁写 |
| --- | --- | --- |
| `PARKING` | `entry_at`、`plate`、`billed_by` | `fee_cents`、`exit_at` |
| `TO_PAY` | `exit_at`、`fee_cents`、`fee_snapshot` | `entry_at`、`plate` |
| `PAID` | 无（费用与状态均冻结） | 一切金额与状态字段 |

用数据库约束把方向写死，比在应用层写 `if` 可靠：

```sql [session_invariants.sql]
CREATE UNIQUE INDEX ux_active_session
  ON parking_session(plate, lot_id)
  WHERE state IN ('PARKING','TO_PAY');

CREATE TRIGGER trg_fee_frozen BEFORE UPDATE OF fee_cents ON parking_session
  WHEN OLD.state='PAID' AND NEW.fee_cents<>OLD.fee_cents
  BEGIN SELECT RAISE(ABORT,'E_FEE_FROZEN'); END;

CREATE TRIGGER trg_no_reopen BEFORE UPDATE OF state ON parking_session
  WHEN OLD.state='PAID' AND NEW.state<>'PAID'
  BEGIN SELECT RAISE(ABORT,'E_STATE_FROZEN'); END;
```

::: danger 三个模型层的错法
1. **用一列 `state` 表达四个「在场」命题**：月卡车没有 `PAID` 但仍真实占用车位，必须让 `parking_session` 与 `payment` 分表；见[总览](../Overview/index.md)。
2. **用普通唯一键 `(plate, lot_id)` 代替部分唯一索引**：那样第二笔历史停单再也写不进去，取消后重停也失败。正确做法是加 `WHERE state IN (...)` 的部分唯一索引。
3. **把费率写死在代码常量里**：费率一改，历史账单重算就失去依据。正确做法是停单上存 `fee_snapshot`（规则版本 + 免费分钟 + 阶梯 + 封顶 + 券顺序）。

**正确写法**：身份字段只在入场时写一次；金额与状态在 `TO_PAY` 时一次写完；`PAID` 后只追加支付与差异记录。
:::

## 三、快照不可变：三样东西必须冻结

| 快照 | 何时冻结 | 为什么不能回查当前值 |
| --- | --- | --- |
| `entry_at` / `exit_at` | 出场生成账单时 | 设备补传会改原始事件时间 |
| `rate_snapshot` | 出场生成账单时 | 费率在月中涨价，历史单不能重算 |
| `discount_order` | 优惠计算前 | 时长券与金额券换序，`28,831` 单（`22.07%`）金额不同 |

```sql [fee_snapshot.sql]
ALTER TABLE parking_session ADD COLUMN fee_snapshot TEXT;
-- 写入形态（完整内容见实战章）：
-- {"rule_version":"2026-09","free_min":30,"first_yuan":10,
--  "step_yuan":5,"step_min":60,"daily_cap":60,"discount_order":"TIME_FIRST"}
```

`fee_snapshot` 是 JSON 文本而不是外键，原因是费率行的展示形态会变（增删一列），而历史单必须逐字保留当时的口径。**快照是审计证据，不是配置引用。**

### 字段写入权限矩阵

一张停单的字段不是谁都能改。把「什么时候谁写哪一列」列出来，比在代码里散落 `if` 更可维护：

| 字段 | 入场服务 | 出场服务 | 费率引擎 | 支付回调 | 运营冲正 |
| --- | --- | --- | --- | --- | --- |
| `plate` / `entry_at` | 写 | 只读 | 只读 | 只读 | 只读（另留证据） |
| `exit_at` | 空 | 写一次 | 只读 | 只读 | 只读 |
| `fee_cents` / `fee_snapshot` | 空 | 触发计算 | 写一次 | 只读 | 追加差异单 |
| `state` | `PARKING` | `TO_PAY` | 只读 | `PAID` | 只写冲正记录 |
| `billed_by` | 初判 | 复核 | 可改（未付前） | 只读 | 人工申诉后另记 |

`PAID` 后所有业务字段只读，运营要改只能追加冲正与差异——这是[支付与对账](../Payment/index.md)章费用冻结触发器的依据。

## 四、通行权不是权限点

月卡回答的是「这段时间内、这个车场、这块车牌能不能免费停」，属于合同范围；权限点回答「这个操作员能不能改费率」。两者不能合并：

| 问题 | 归属 | 表 |
| --- | --- | --- |
| 车牌 A 在 9 月能在车场 1 停吗 | 合同范围 | `monthly_pass(plate, lot_id, valid_from, valid_to)` |
| 操作员能改车场 1 的费率吗 | 权限 | 见 [权限与授权](../../Auth/Authorization/index.md) |
| 误识别的车牌 B 能享受 A 的月卡吗 | **不能** | 按 `plate` 精确匹配，不按车辆类型推断 |

本机误识别的月卡车 `1,596` 次被按临停收费 `32,805.00` 元——这是**正确行为**，因为系统当时看到的是另一块牌；处置方式是人工申诉后冲正，而不是让引擎猜。

## 五、与其他专题的分工

| 专题 | 它回答什么 | 本册回答什么 |
| --- | --- | --- |
| [订单状态机](../../Ecommerce/OrderStateMachine/index.md) | 交易状态怎么推进 | 停单三态与费用冻结 |
| [主数据与标准](../../../DB/DataGovernance/StandardsMasterData/index.md) | 主数据怎么建标准 | 车场 / 车位 / 车辆的稳定身份 |
| [权限与授权](../../Auth/Authorization/index.md) | 操作员能做什么 | 月卡权益是什么范围 |

## 六、本页判据族

本页判据族 `PKC-A` ~ `PKC-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `PKC-A` | 四个实体各有稳定主键 | DDL 五表各有 `*_id` 或 `plate` 主键 | 表结构 |
| `PKC-B` | 车位不存车牌 | `parking_space` 无 `plate` 列 | 表结构 |
| `PKC-C` | 停单状态严格三态 | `CHECK` 只列三态 | 约束 |
| `PKC-D` | 同一车同场只有一张在场单 | 部分唯一索引存在且反向探针成功 | 索引 |
| `PKC-E` | 费用在 `TO_PAY` 冻结 | 触发器 `E_FEE_FROZEN` 生效 | 触发器 |
| `PKC-F` | 费率快照逐字保存 | `fee_snapshot` 非空且含 `discount_order` | 账单写入 |
| `PKC-G` | 通行权按车牌精确匹配 | 误识别月卡被按 `CASUAL` 计费 | 计费分流 |
| `PKC-H` | 通行权与权限分表 | 页面分工表说明两者边界 | 架构文档 |

## 七、验证方式

1. 建表后插入同一车牌两张 `PARKING` 停单，确认第二张被部分唯一索引拒绝；
2. 把第一张改为 `PAID` 后，再插入同车牌第二张 `PARKING`，确认成功（这正是「取消后重停」成立）；
3. 尝试把 `PAID` 单的费用改为 0，确认抛 `E_FEE_FROZEN`。

## 参考资料

- SQLite 官方文档：部分唯一索引（https://www.sqlite.org/partialindex.html）
- SQLite 官方文档：触发器与 `RAISE()`（https://www.sqlite.org/lang_createtrigger.html）
- 本站 [停车与停车计费工程](../index.md) 的版本组织说明
