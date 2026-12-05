# 航空客运与里程结算常见问题

本页汇总读者最常问的五个误区与六个高频追问，并给出上线自查清单。每条都指向本专题的具体章节，不重复正文。

![FAQ](../assets/av-faq.svg)

## 一、五个误区（先纠正认知）

### 误区 1：「订座数就是卖出的票数」

错。实测订座 276,182、支付 266,502，差 9,680 张弃票（3.5%）。订座只是 PNR 建立，钱没付就可能过期。见 [订座与超售](../Booking/index.md)。

### 误区 2：「出票数就是登机人数」

错。实测出票 266,502、登机 237,007，差 11.07%。中间有 no-show（25,973）与超售拒载。见 [值机与登机](../CheckInBoard/index.md)。

### 误区 3：「里程数就是飞行人数」

错。里程 = 距离 × 舱位累积率，量纲是「里·人」，登机是「人」，两者不能相减。见 [里程累积](../MileageAccrual/index.md)。

### 误区 4：「对账净额接近 0 就说明没问题」

错。实测净额 1,562,761.32 而双向绝对差 9,064,015.64，净额只暴露 17.24%。四形状正负相抵会掩盖 82.76% 的问题金额。见 [结算对账](../Settlement/index.md)。

### 误区 5：「GDS 是旧技术，应该全部换成 NDC」

错。两代是**两套订价契约**，不是新旧替代：GDS 以 PNR 为中心、运价来自公布手册；NDC 以 Offer/Order 为中心、可含附加服务。大量企业差旅仍走 EDIFACT，GDS 需存量维护。见 [LegacyGDS](../LegacyGDS/index.md) 与 [ModernNDC](../ModernNDC/index.md)。

## 二、六个高频追问

**Q1：超售档位为什么是 8% 而不是行业常见的 4%？**
8% 是**当前参数下**的实测最优点：no-show 率 2%~15% 波动、拒载赔付 1,200 元/人、空座机会成本 700 元/座，每班净损失在 8% 时最低（5,962 元）。参数变了最优点会移动，见 [订座与超售](../Booking/index.md)。

**Q2：为什么退票费两种口径差 127.9%？**
口径 A（按票价百分比 5%~60%）合计 7,650,606.72，口径 B（时间阶梯 200/500/80%）合计 17,431,950.66。两者没有对错，但必须写进 PNR 条款快照、卖票时定死，见 [运价与退改签](../FarePricing/index.md)。

**Q3：代码共享双计怎么根除？**
单航司系统用 `ux_earn_once(ticket_id, source)` 只能防同来源重复，防不了 OPERATING 与 MARKETING 各记一次（实战 C7 反向探针证明）。跨来源双计要在联盟层按 ticket_id 聚合、选一方入账、另一方 ADJUST 冲正，见 [里程累积](../MileageAccrual/index.md)。

**Q4：沉淀率 80.82% 是不是算错了？**
对本数据集没错（兑换笔数设得少），但它**不是行业基准**——成熟计划 breakage 约 5%~10%。负债折减要用自己的兑付历史算，见 [里程兑换与负债](../Redemption/index.md) 与 [常旅客与忠诚度计划](../../LoyaltyProgram/index.md)。

**Q5：红眼航班的日期到底算哪天？**
有三个合法日期：自然日（本地日历日）、航季日（排班系统归属日）、UTC 日。01:30 起飞的红眼按自然日是 01-15、按航季日归属 01-14。必须同时记 `dep_local_date` 与 `operational_date`，见 [值机与登机](../CheckInBoard/index.md)。

**Q6：为什么 `SUM()` 空集返回 NULL 是个坑？**
`NULL < threshold` 在 SQL 里是 `UNKNOWN`，不是 true/false。一个没有任何差异的月份可能因代码没处理 NULL 而漏报或误报。正确写法 `COALESCE(SUM(amount), 0)`，见 [结算对账](../Settlement/index.md) 的 C10。

## 三、上线自查清单

- [ ] 四个「完成」字段（`pnr.state` / `payment` / `ticket.voided` / `mileage_ledger`）分列，没有合并
- [ ] 支付金额触发器校验 `amount = ticket.total`（实战 C1）
- [ ] 幂等键 `UNIQUE(ticket_id, idempotency_key)`（C2）
- [ ] 登机前置值机、废票不得登机（C3、C8）
- [ ] 超售 `oversell_pct` 有 CHECK 上限（C12）
- [ ] 里程负方向用 `kind` 表达、`miles > 0`（C13）
- [ ] 部分唯一索引 `ux_earn_once` 已建（C5、C6、C7）
- [ ] 对账同时报净额与双向绝对差（C9）
- [ ] `COALESCE` 处理 SUM 空集（C10）
- [ ] PNR 带退改签条款快照版本
- [ ] 国际票同时记 `sale_currency` 与 `settlement_currency`
- [ ] 红眼航班同时记 `dep_local_date` 与 `operational_date`
- [ ] 14 条断言本机跑通、EXIT=0

## 四、判据族 AVQ-A~AVQ-H

| 判据 | 覆盖 | 验证 |
| --- | --- | --- |
| `AVQ-A` | 五个误区 | 逐条指向对应章节 |
| `AVQ-B` | 超售档位口径 | 断言 8% 是最优点 |
| `AVQ-C` | 退票费双口径 | 断言 127.9% 差异 |
| `AVQ-D` | 双计根除 | 断言联盟层冲正 |
| `AVQ-E` | 沉淀率口径 | 断言行业基准与本数据集分离 |
| `AVQ-F` | 红眼日期 | 断言双日期字段 |
| `AVQ-G` | 上线自查 | 13 项清单 |
| `AVQ-H` | 反向探针纪律 | 断言每个唯一索引配反向探针 |

## 五、验证方式

```shell
python3 av_practice.py; echo "EXIT=$?"    # 14/14 PASS、EXIT=0
```

## 六、参考资料

- IATA, *Passenger Revenue Accounting* — https://www.iata.org/en/programs/finance/settlement/
- 本专题各章末尾的参考资料