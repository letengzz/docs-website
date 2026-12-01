# 对账四形状与净额陷阱

跑完一次全量对账，日报写「净差 `2,200` 条，基本收敛」。这句话几乎总是**错的**——本机同一批数据的双向差集是 `5,112` 条，净额只暴露了 `43.0%`。这一页讲差异为什么要分成四种形状，以及为什么净额不能当收敛判据。

## 一、四种差异形状

对账是逐 `(entity_id, sys)` 比对「应有值」与「实际值」：

| 形状 | 判定条件 | 本机条数 | 典型成因 | 修法 |
| --- | --- | --- | --- | --- |
| 漏 MISSING | 下游没有这一行 / 版本为 0 | `113` | 投递丢失、从未订阅 | 补投 |
| 重 DUPLICATE | 下游版本比源还新 | `968` | 回声广播、重复投递生效 | 抑制回声、幂等键 |
| 值不同 VALUE | 版本一致，字段值不一致 | `1223` | ACK 幽灵、全量覆盖抹字段 | 修消费端 |
| 版本不同 VERSION | 下游版本落后 | `2808` | 乱序回退、慢消费者、丢失 | 查回执与顺序 |
| 一致 | 版本一致且值可复核 | `82592` | — | — |

差异率 `13.97%`（分母 `12,000 × 8`）。**四形状不能合并成一个数**：漏要补投、重要抑制回声、值不同要改消费端、版本不同要查顺序，四条修复路径互不相干。

![对账四形状：净额只暴露部分问题](../assets/mdh-recon.svg)

## 二、净额为什么会骗人

净额把「多一条」记为 `+1`、「少一条」记为 `−1` 后求和。本机：

| 口径 | 读数 |
| --- | --- |
| 双向差集（`SUM(ABS(diff))`） | `5,112` |
| 净额（`ABS(SUM(diff))`） | `2,200` |
| 净额暴露比例 | `43.0%` |

也就是说 **57% 的问题金额被正负抵消藏起来了**。这与[指标平台](../../MetricPlatform/index.md)里「净额与毛额只差 0.20 元，极差却有 4.07%」是同一类陷阱：净额回答「账平不平」，双向回答「有多少处不一样」，主数据对账要的是后者。

```sql [queries/recon.sql]
-- 反例：只报净额，抵消掉一半问题
-- SELECT SUM(expected_ver - actual_ver) FROM md_recon_diff;

-- 正例：四形状分别计数 + 双向差集 + 净额，三个数都出现在日报
SELECT
  shape,
  COUNT(*)                              AS rows,
  SUM(ABS(COALESCE(expected_ver,0) - COALESCE(actual_ver,0))) AS gross
FROM md_recon_diff
GROUP BY shape
ORDER BY shape;

SELECT
  SUM(ABS(COALESCE(expected_ver,0) - COALESCE(actual_ver,0))) AS gross_total,
  ABS(SUM(COALESCE(expected_ver,0) - COALESCE(actual_ver,0))) AS net_total
FROM md_recon_diff;
```

```sql [schema/recon_diff.sql]
CREATE TABLE md_recon_diff (
  entity_id    TEXT NOT NULL,
  sys          TEXT NOT NULL,
  shape        TEXT NOT NULL
               CHECK (shape IN ('MISSING','DUPLICATE','VALUE','VERSION')),
  expected_ver INTEGER NOT NULL,
  actual_ver   INTEGER,
  detected_at  INTEGER NOT NULL DEFAULT (unixepoch()),
  PRIMARY KEY (entity_id, sys, shape)
);
-- 同一 (entity, sys, shape) 只留一条，避免重跑对账把差异数翻倍
```

::: danger 四个对账实现的真坑
1. **用净额当收敛判据**：见上，正确写法是双向差集 + 四形状分组。
2. **对账按 `src_key` 比对**：源系统迁移换号后凭空多出一批「漏」。正确写法：主语永远是 `entity_id`（见[标识建模](../IdentityModeling/index.md)）。
3. **重跑对账直接 `INSERT`**：同一差异被记两次，日报翻倍。正确写法：主键含 `shape`，`INSERT ... ON CONFLICT DO UPDATE`，或先按 `detected_at` 清当天分区。
4. **只比版本号不比字段值**：ACK 幽灵（`4,235` 条）版本号是对的，值一个没动，完全看不见。正确写法：`VERSION` 通过后还要用 `apply_hash` 复核字段（见[回执页](../AckReceipt/index.md)）。
:::

## 三、对账的四个时间点

| 时机 | 频率 | 抓什么 | 抓不到的 |
| --- | --- | --- | --- |
| 投递即时校验 | 每条消息 | 幂等、版本单调、摘要 | 慢消费者、批处理下游 |
| 增量对账 | 每 5~15 分钟 | 最近窗口的漏 / 重 | 历史遗留差异 |
| 全量对账 | 每日 / 每周 | 值不同、版本不同、复活 | 窗口之外的瞬时抖动 |
| 按需重述对账 | 规则变更后 | 按新口径重算历史 | — |

**增量对账不能替代全量对账**：本机 `1738` 秒的收敛 P90 意味着 10% 的实体要近半小时才稳定，5 分钟窗口会把它们全判成「漏」，补投一次反而制造「重」。窗口必须 ≥ P99（`1810` s），否则补投本身就是差异来源。

## 四、综合案例：从一条差异追到根因

日报显示 `E001 / WMS / VERSION / expected_ver=7 / actual_ver=6`。按下面的顺序查，不要一上来就补投：

| 步 | 查什么 | 可能结论 | 动作 |
| --- | --- | --- | --- |
| 1 | `md_delivery` 有没有 v7 这条 | 没有 → 投递丢失 | 补投 |
| 2 | `md_ack.apply_hash` 有没有 | 空 → ACK 幽灵 | 修消费端，重跑回执 |
| 3 | `applied_ver` 是不是被后到的 v6 覆盖 | 是 → 乱序回退 | 加版本单调约束 |
| 4 | 该下游是不是 BI / Legacy | 是 → 批处理 SLA 内 | 不补投，标为「在途」 |

第 4 步最容易被忽略：**「还没到」和「到了没生效」是两件事**，对账表里要分开（`PENDING` vs `FAILED`），否则批处理下游每天都会被误补投。

::: tip 一句话记住这页
日报里「双向差集」与「净额」必须并列，只留一个就等于没对账——本机 5,112 与 2,200 的差，正是被净额藏起来的那 57%。
:::

## 五、本页判据族


本页判据族 `MGS-A` ~ `MGS-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `MGS-A` | 差异分四种形状 | `shape` 的 `CHECK` 枚举 | 差异表 |
| `MGS-B` | 双向差集与净额同时给出 | 日报两列并存 | 日报 |
| `MGS-C` | 对账主语是 `entity_id` | `GROUP BY` 含 `entity_id` | 对账 SQL |
| `MGS-D` | 重跑对账不重复计数 | 主键含 `shape` + upsert | 差异表 |
| `MGS-E` | 版本一致后仍复核字段值 | `apply_hash` 参与判定 | 对账脚本 |
| `MGS-F` | 增量窗口 ≥ 收敛 P99 | 窗口配置 ≥ `1810` s | 调度配置 |
| `MGS-G` | 「在途」与「失败」分状态 | 状态枚举含 PENDING | 差异表 |
| `MGS-H` | 差异按形状给修复动作 | runbook 四行 | 运维手册 |

## 六、验证方式

```shell
sqlite3 md.db < schema/recon_diff.sql
sqlite3 md.db < queries/recon.sql
# 期望：四形状各一行（行数按实际），gross_total >= net_total

sqlite3 md.db "SELECT gross_total, net_total FROM (SELECT SUM(ABS(expected_ver-COALESCE(actual_ver,0))) gross_total, ABS(SUM(expected_ver-COALESCE(actual_ver,0))) net_total FROM md_recon_diff);"
# 期望：gross_total 明显大于 net_total（本机 5,112 vs 2,200）

# 重跑对账不应翻倍
sqlite3 md.db "INSERT INTO md_recon_diff VALUES ('E001','WMS','VERSION',7,6,0) ON CONFLICT(entity_id,sys,shape) DO UPDATE SET detected_at=unixepoch();"
sqlite3 md.db "SELECT COUNT(*) FROM md_recon_diff WHERE entity_id='E001' AND sys='WMS' AND shape='VERSION';"
# 期望：1
```

## 参考资料

- DAMA-DMBOK 2nd ed., Chapter 8「Data Integration and Interoperability」与 Chapter 12「Data Quality」：对账与差异归因。
- ISO 8000-8:2012 *Data quality — Concepts*：差异与一致性度量。
- 与本页相邻：[回执与收敛](../AckReceipt/index.md)、[变更传播](../ChangePropagation/index.md)、[指标平台双口径对账](../../MetricPlatform/index.md)、[账务对账](../../Ledger/Reconciliation/index.md)。
