# 四口径对账与收费

对账是「四个重量互不相等」的收敛点：把短少、溢出、漏补录、超期补录四类形状按 `manifest_no + shape` 逐单记账，而不是净额相抵。收费则要回答「同一批废物按什么口径收钱」——重量、袋数、床位日三套口径互不等价。判据族 `WML`。

![对账四形状：归因而非净额](../assets/mw-recon-shapes.svg)

## 一、对账四形状

| 形状 | 含义 | 触发条件 | 记账键 |
| --- | --- | --- | --- |
| SHORT 短少 | 接受量 < 移出量 | 相对差 > 5% 且为负 | `manifest_no + 'SHORT'` |
| OVER 溢出 | 接受量 > 移出量 | 相对差 > 5% 且为正 | `manifest_no + 'OVER'` |
| DOC_MISSING 漏补录 | 纸质联单无补录时间 | `form='PAPER' AND supplemented_at IS NULL` | `manifest_no + 'DOC_MISSING'` |
| PAPER_LATE 超期补录 | 纸质补录超 10 工作日 | 补录时间 > 完成时间 + 10 工作日 | `manifest_no + 'PAPER_LATE'` |

```sql [recon_diff 表]
CREATE TABLE recon_diff(
  manifest_no TEXT NOT NULL,
  shape TEXT NOT NULL CHECK(shape IN ('SHORT','OVER','PAPER_LATE','DOC_MISSING')),
  delta_ton REAL NOT NULL,
  PRIMARY KEY(manifest_no, shape)
);
```

**关键设计**：主键 `(manifest_no, shape)` 让同一单据的多个形状可以并存——一张纸质联单既可能漏补录又可能数量短少，两个形状各自记一条，不互相覆盖。

## 二、收费三口径

![处置费三口径：重量 / 袋 / 床位日](../assets/mw-fees.svg)

本机 209.7 t / 180,228 袋的收费读数：

| 口径 | 单价 | 合计 | 特点 |
| --- | --- | ---: | --- |
| 按重量 | 3.2 元/kg | 671,079 元 | 与病理性/感染性重量占比匹配 |
| 按袋 | 4.5 元/袋 | 811,026 元 | 高估损伤性（轻但多） |
| 按床位日 | 0.06 元/床日 | 40,795 元 | 与产生量弱相关，只作预算口径 |

**按重量 vs 按袋差 139,947 元（20.9%）**——这不是「四舍五入误差」，是两套口径对「一批废物值多少钱」的回答根本不同。

::: danger 四个对账与收费易错点
1. **只看净额相抵**。错：`SUM(accept−move)` 接近 0 就说没问题。对：按形状逐单记账，双向差集。
2. **一张单只记一个形状**。错：`manifest_no` 做主键。对：`(manifest_no, shape)` 复合主键，多形状并存。
3. **三套收费口径混着收**。错：这个机构按重量、那个按袋，月底加总。对：全院统一口径，或明确捆绑关系。
4. **用 `SUM()` 空集结果当 0**。错：`SUM(delta_ton)` 无行时返回 `NULL`，`NULL > 0` 不成立。对：`COALESCE(SUM(delta_ton), 0)`（这是 SQLite 的经典坑，见 [Practice](../Practice/index.md)）。
:::


## 判据族 WML-A ~ WML-H（本页 8 条）

本页判据族 `WML-A` ~ `WML-H`，共 8 条。定义表如下。


| 编号 | 约定是什么 | 定错了会怎样 | 怎么验证没被破坏 |
| --- | --- | --- | --- |
| `WML-A` | 四形状按 manifest_no+shape 记账 | manifest_no 单主键 | 复合主键允许多形状并存 |
| `WML-B` | 净额与双向差集并列 | 只看净额 -16 | 问题单 104 与净额 16 并列上报 |
| `WML-C` | 漏补录与超期补录分开 | 合并成一个补录问题 | DOC_MISSING 与 PAPER_LATE 两形状 |
| `WML-D` | 三套收费口径不混收 | 按袋按重量混着收 | 重量/袋/床位日三口径分列，差 20.9% 标注 |
| `WML-E` | SUM 空集用 COALESCE | SUM(delta_ton) 直接比较 | COALESCE(SUM(...),0) 处理 NULL |
| `WML-F` | 袋数占比与重量占比分列 | 用一个占比推算另一个 | 两列并存，方向相反处标注 |
| `WML-G` | 极差归因到具体形状 | 极差 3.40% 不归因 | 极差拆到 SHORT/OVER/流失三段 |
| `WML-H` | 对账差异可反向证伪 | 只报正向断言 | 删 recon_diff 记录必须被断言抓到 |


## 三、验证方式

```shell
python3 - << 'PY'
# 净额 vs 双向差集
short, over = -60, 44
print("净额", short+over, "问题单数", abs(short)+over)
# 预期输出：净额 -16 问题单数 104
PY
```

**预期输出**：`净额 -16 问题单数 104`——净额只有 16，问题单却有 104，净额掩盖了 84.6% 的问题单量。

## 参考资料

- [ Ledger 对账](../../Ledger/Reconciliation/index.md)
- [《医疗废物管理条例》](https://www.gov.cn/gongbao/content/2003/content_25882.htm)
