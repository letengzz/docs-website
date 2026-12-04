# 偏差处置：隔离、评估、放行与留证

超标不等于报废，但「不报废」必须有理由、有数量、有签字。这页把一次偏差从触发到关闭写成四步可验收的流程。

## 一、一句话定位

**偏差处理的产物不是一张「合格/不合格」的标签，而是一份能回答「哪几箱、凭什么、谁批的、后来怎么处置」的证据包。** 任何一步缺字段，事后都无法向监管或客户解释。

## 二、四步流程

![偏差处置：隔离 → 评估 → 放行/报废 → 留证](../assets/cc-excursion.svg)

| 步 | 动作 | 落库字段 | 验收条件 |
| --- | --- | --- | --- |
| ① 隔离 | 运单状态置 `BLOCKED` | `shipment.state` | 拒收后 5 分钟内不可出库 |
| ② 评估 | 质量负责人看货温峰值 + 稳定性数据 | `deviation.kind` / `opened_at` | 案子必须有开启时间 |
| ③ 处置 | `RELEASE` 或 `SCRAP` | `released_qty` / `scrapped_qty` | 两者之和 = `affected_qty` |
| ④ 留证 | 签字位 + 原始采样 | `deviation` 关联采样 | 任一签字位为空不得关闭 |

## 三、本机偏差分布

| 指标 | 读数 | 说明 |
| --- | --- | --- |
| 货温峰值 P50 | `8.41 ℃` | 一半运单越线 |
| 货温峰值 P90 | `10.27 ℃` | 高位尾部很厚 |
| 货温峰值最大 | `12.24 ℃` | 制冷故障 + 开门叠加 |
| 超 8 ℃ 分钟 P50 | `20` | 短峰为主 |
| 超 8 ℃ 分钟 P90 | `80` | 需要个案评估 |
| 冻结运单 | `12 / 480 = 2.50%` | 货温 <2 ℃，蛋白制剂不可逆 |

**冻结比超温更难救**：超温可以用稳定性数据证明仍然有效，冻结对蛋白类药物是不可逆的。所以判据里 `<2 ℃` 与 `>8 ℃` 必须分成两个标签，不能合成一个「偏离 2~8 ℃」。

## 四、数量守恒的数据库门

```sql [excursion.sql]
CREATE TRIGGER trg_deviation_conservation BEFORE UPDATE OF decision ON deviation
WHEN NEW.decision IN('RELEASE','SCRAP')
 AND NEW.released_qty + NEW.scrapped_qty <> NEW.affected_qty
BEGIN SELECT RAISE(ABORT,'E_DISPOSITION_NOT_CONSERVED'); END;

-- 反例：放行 6 + 报废 3 ≠ 受影响 10 —— 必须被拒
UPDATE deviation SET decision='RELEASE', released_qty=6, scrapped_qty=3
WHERE case_id='DEV-S1';

-- 正例：6 + 4 = 10 —— 成功
UPDATE deviation SET decision='RELEASE', released_qty=6, scrapped_qty=4
WHERE case_id='DEV-S1';
```

**为什么放在触发器而不是应用层**：处置界面可以只提交一个 `RELEASE` 按钮，把 `scrapped_qty` 留在默认值 0；应用层如果 forgot 校验，数据库会静默接受。触发器让「数量不守恒」在写入时失败。

::: danger 偏差处置的四个坑
1. **先放行后补理由**：状态已经是 `RELEASE`，理由字段还空着。正确：理由与数量同事务写入。
2. **把 `<2 ℃` 和 `>8 ℃` 合成一个标签**：冻结与高温的处置结论完全不同。正确：两类分开统计。
3. **处置后删采样**：为了「案子干净」把超标那几行删了。正确：采样只追加不删除。
4. **只关案不留签字位**：`decision='RELEASE'` 但没人签字，监管来检查时无法举证。正确：签字位齐全才允许关闭。
:::

::: tip 一句话记住这页
**偏差案的价值不在判对了多少，而在半年后还能逐箱复算当时的判断**——所以数量守恒与原始采样比结论更重要。
:::

## 五、与其他专题的分工

| 专题 | 那册 | 本册 |
| --- | --- | --- |
| [QualityManagement](../../QualityManagement/index.md) | 质量体系通用流程 | 温度偏差的四态与守恒 |
| [EventSourcing](../../EventSourcing/index.md) | 事件溯源的通用机制 | 采样只追加不删除 |
| [Arrival](../Arrival/index.md) | 拒收触发偏差 | 偏差如何进入索赔 |

## 六、本页判据族

本页判据族 `COV-A` ~ `COV-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `COV-A` | 四步流程落字段 | `state`/`decision`/`qty`/签字位 | 数据模型 |
| `COV-B` | 拒收自动开案 | `C6` 输出 `DEV-S1` | 触发器 |
| `COV-C` | 数量守恒触发 | `C7` 拒绝 6+3≠10 | 触发器 |
| `COV-D` | 正例守恒通过 | `C8` 输出 (RELEASE,6,4) | 触发器 |
| `COV-E` | 峰值分位可查 | 8.41 / 10.27 / 12.24 | 分析 SQL |
| `COV-F` | 冻结单独标签 | 12 / 480 = 2.50% | 标签口径 |
| `COV-G` | 采样只追加 | 无 `DELETE` 路径 | 写入纪律 |
| `COV-H` | 签字位齐全才关案 | 关闭前 `COUNT(*)=8` | 关闭闸门 |

## 七、验证方式

1. 插入一条 `REJECT` 签收，确认自动开案且 `affected_qty=10`；
2. 执行反例 `UPDATE`，确认返回 `E_DISPOSITION_NOT_CONSERVED`；
3. 执行正例 `UPDATE`，确认状态变为 `RELEASE` 且数量 6+4=10；
4. 运行 `python3 /tmp/cc_practice.py`，确认 `C6`/`C7`/`C8`/`C14_REVERSE` 全 PASS（反向探针删触发器后不再自动开案）。

## 参考资料

- WHO GDP：温度偏差的隔离、评估与质量负责人放行。
- GSP 附录《冷藏、冷冻药品储存与运输管理》。
