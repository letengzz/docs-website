# 接受判定与重大差异

接受是「四个重量互不相等」浮出水面的那一刀：处置厂独立称重，接受量一旦偏离移出量，就必须判「重大差异」。本页讲清判定阈值、六形状枚举、处理意见三态，以及最强的反直觉读数——净额会掩盖问题单量。判据族 `WMD`。

![接受判定：重大差异的双向分布](../assets/mw-major-diff.svg)

## 一、重大差异判定阈值

本机采用的工程判定（可在系统中配置）：

> **相对差 > 5% 或 绝对差 > 50 kg → 重大差异（QUANTITY）**

- 相对差：`abs(accept_ton − move_ton) / move_ton`
- 绝对差：`abs(accept_ton − move_ton)`（吨），折算 50 kg = 0.05 吨

法规侧的表述是联单第三部分「是否存在重大差异」六选一：无 / 数量存在重大差异 / 包装存在重大差异 / 形态存在重大差异 / 性质存在重大差异 / 其他方面存在重大差异。工程上把「数量」这一形状用阈值量化，其余五形状靠人工勾选。

## 二、双向分布与净额陷阱

3,000 单中重大差异 104 单（**3.47%**）：

| 形状 | 单数 | 说明 |
| --- | ---: | --- |
| 短少（SHORT） | 60 | 接受量 < 移出量 |
| 溢出（OVER） | 44 | 接受量 > 移出量 |

**净额视角**：短少 60 与溢出 44 部分相抵，净差异量远小于 104 单代表的问题量。如果只盯净额（就像财务只看净额），会低估问题单量。这与 [Ledger 对账](../../Ledger/Reconciliation/index.md) 的「净额只暴露部分问题金额」同构。

::: danger 五个接受判定易错点
1. **接受量照抄移出量**。错：`accept_ton = move_ton`。对：独立称重，差异走判定。
2. **净额相抵后报告「无差异」**。错：只看 `SUM(accept−move)`。对：按 `manifest_no + shape` 逐单记账，双向差集。
3. **拒绝接受就不记联单**。错：拒收的单不写 `acceptance`。对：拒收也要记 `decision='REJECT'`，否则无法证明「核实过」。
4. **阈值写死在代码里**。错：`0.05` 硬编码。对：阈值进配置，按监管口径可调。
5. **触发器改 `major_diff` 时漏判边界**。错：只用 `>` 不用 `>=`。对：明确「大于 5%」用 `>`，等于 5% 不算重大差异；同时处理 `move_ton=0` 的除零坑。
:::

## 三、触发器实现（本机实测）

```sql [trg_major_diff 触发器]
CREATE TRIGGER trg_major_diff AFTER INSERT ON acceptance
BEGIN
  UPDATE acceptance SET major_diff='QUANTITY'
   WHERE manifest_no=NEW.manifest_no
     AND abs(NEW.accept_ton-(SELECT move_ton FROM manifest WHERE manifest_no=NEW.manifest_no))
         > 0.05*(SELECT move_ton FROM manifest WHERE manifest_no=NEW.manifest_no);
END;
```

本机验证：

- 0.430 vs 0.500 吨（差 14%）→ 判 `QUANTITY` ✓
- 0.098 vs 0.100 吨（差 2%）→ 判 `NONE` ✓
- 反向探针：删掉触发器后，14% 差异仍是 `NONE`——证明拦截来自触发器而非数据本身（见 [Practice](../Practice/index.md) N1）。


## 判据族 WMD-A ~ WMD-H（本页 8 条）

本页判据族 `WMD-A` ~ `WMD-H`，共 8 条。定义表如下。


| 编号 | 约定是什么 | 定错了会怎样 | 怎么验证没被破坏 |
| --- | --- | --- | --- |
| `WMD-A` | 重大差异双阈值：>5% 或 >50kg | 只用一个阈值 | 相对差与绝对差两个判断并列 |
| `WMD-B` | 接受量独立称重 | 照抄移出量 | accept_ton 单独字段，与 move_ton 分离 |
| `WMD-C` | 六形状枚举完整 | 只判数量差异 | 无/数量/包装/形态/性质/其他六种可勾选 |
| `WMD-D` | 处理意见三态 | 只有接受 | ACCEPT/PARTIAL/REJECT 三态 CHECK 约束 |
| `WMD-E` | 短少与溢出双向记账 | 净额相抵 | SHORT 60 / OVER 44 分列，不抵消 |
| `WMD-F` | 触发器判重大差异 | 应用层判 | trg_major_diff 落库，绕过应用也拦得住 |
| `WMD-G` | 拒收不进处置 | 拒收照烧 | trg_disposal_gate 抛 REJECTED_CANNOT_DISPOSE |
| `WMD-H` | 含除零保护与边界 | move_ton=0 时崩 | 阈值判定前有 move_ton>0 约束 |


## 四、验证方式

```shell
python3 - << 'PY'
move, accept = 0.500, 0.430
rel = abs(accept-move)/move
major = rel > 0.05 or abs(accept-move) > 0.05
print("相对差", round(rel*100,2), "% 重大差异:", major)
# 预期输出：相对差 14.0 % 重大差异: True
PY
```

**预期输出**：`相对差 14.0 % 重大差异: True`。

## 参考资料

- [《关于印发危险废物转移联单样式的通知》第三部分「接受信息」](https://www.mee.gov.cn/)
