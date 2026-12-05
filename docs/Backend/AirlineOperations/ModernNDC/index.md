# ModernNDC：Offer/Order 现代分销栈

::: info 版本状态：当前主线 · 维护中

![ModernNDC](../assets/av-ndc.svg)
本页记录 NDC（New Distribution Capability，新分销能力）栈，以 **Offer（报价）+ Order（订单）** 为中心，是航空分销的**当前主线**。适用 NDC 21.3 / 22.1 等小版本的 schema 增量在本页用 `:::info` 标注，**不单独建目录**。旧代 GDS 见 [LegacyGDS](../LegacyGDS/index.md)（仅存量项目使用）。
:::

## 一、一句话定位

NDC 回答的是「在 Offer/Order 为中心的世界里，报价、订单、附加服务怎么落库」。它与 GDS 的根本区别：**先有报价再有订单**，而不是「先订座再出票」。

## 二、Offer 与 Order 的分离

| 概念 | 英文 | 定义 | 生命周期 |
| --- | --- | --- | --- |
| 报价 | Offer | 一次**带时效的价格承诺**（含航线、舱位、附加服务） | 生成 → 过期 → 被 Order 引用 |
| 订单 | Order | 由 Offer 转换的**已购运输合同** | 创建 → 出票 → 履行/退改 |
| 附加服务 | Ancillary | 行李、选座、餐食等，内嵌在 Offer | 随 Order 一起购买 |

::: danger Offer/Order 的三个新坑
1. **Offer 过期后仍被 Order 引用**：Offer 带时效（如 30 分钟），过期后价格可重新报。若 Order 直接引用过期 Offer 的价，会少收。正确做法：Order 创建时校验 `offer.expires_at > now`，否则重新报价。
2. **附加服务价格内嵌但账外收**：Offer 总价含行李费，但系统只把票价记进 `ticket.base_fare`，行李费漏记。正确做法：附加服务按独立行拆进 `ancillary_line`，与票价、税、燃油并列（见 [运价四数](../FarePricing/index.md) 的纪律）。
3. **把 Order 当 PNR 用**：Order 是订单合同，PNR 是订座记录，两者粒度不同。一个 Order 可含多旅客多航段，但 PNR 是订座层的容器。混用会导致「改签时改了 Order 却没改订座」。
:::

## 三、两代价差的实测口径

实测（`seed=20261206`，500 班抽样）：

| 指标 | Legacy GDS | Modern NDC |
| --- | ---: | ---: |
| 均价（元） | 1,096.14 | 951.55 |
| 相对差 | 基准 | −13.19% |
| 更低的班次 | 154/500（30.8%） | 346/500（69.2%） |

**怎么读**：NDC 更低是因为动态报价能给出比公布手册更低的折扣，且可能捆绑附加服务。这不是「NDC 一定更便宜」——30.8% 的班次 GDS 仍更低。两代必须**各自报各自的价**，塞进一个字段就丢了渠道归因（见 [运价与退改签](../FarePricing/index.md) 的 `AVP-G`）。

## 四、小版本 schema 增量

::: info 适用版本
NDC 21.3 与 22.1 的 schema 增量（新增字段、可选属性）**不建版本目录**，在本页说明即可：新增字段若改变金额口径（如新的税费类型），按 [运价四数](../FarePricing/index.md) 的纪律新增独立字段，不复用旧字段；若只是可选属性，向后兼容，无需迁移。
:::

## 五、NDC 通用判据落点

主线十章的判据在 NDC 代际**全部适用**，只需补两处 NDC 专属：

| 判据 | NDC 专属要求 | 验证 |
| --- | --- | --- |
| `AVP-G` 渠道价差 | Order 带 `channel=NDC` 与 `offer_id` | 断言渠道字段 |
| `AVT-C` 出票状态 | Order 与 ticket 状态机对齐 | 断言两状态一致 |

附加的 `offer.expires_at` 校验属于 NDC 专属门禁，不进主线 80 条判据（避免把代际细节塞进通用判据）。

## 六、验证方式

```shell
python3 av_measure.py | sed -n '/渠道/,/身份/p'
# 期望：GDS 1,096.14 / NDC 951.55（-13.19%）/ NDC 更低 346/500
```

## 七、下一步

- 通用判据与完整 DDL → [实战](../Practice/index.md)
- 旧代 GDS → [LegacyGDS](../LegacyGDS/index.md)

## 八、参考资料

- IATA, *New Distribution Capability (NDC) — Implementation Guide* — https://www.iata.org/en/programs/passenger/ndc/
- IATA, *NDC Schema 22.1* — https://www.iata.org/en/standards/ndc/