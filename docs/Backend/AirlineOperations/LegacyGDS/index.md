# LegacyGDS：EDIFACT 传统分销栈

::: danger 版本状态：仅存量项目使用 · 已停止新增

![LegacyGDS](../assets/av-legacy.svg)
本页记录的 GDS（Global Distribution System，全球分销系统）栈以 **EDIFACT 报文**与 **PNR 为中心**，是航空分销的**旧代**。新项目一律使用 [ModernNDC](../ModernNDC/index.md) 的 Offer/Order 模型。本目录**保留不删除**，供存量企业差旅、老旧订座系统维护查阅；页内判据仅适用于 GDS 代际，不覆盖 NDC。
:::

## 一、一句话定位

GDS 栈回答的是「在 PNR 为中心的世界里，订座、出票、运价怎么落库」。它是理解现代 NDC 的前置——**不搞懂 PNR，就看不懂 NDC 为什么用 Offer/Order 重构**。本页只讲 GDS 代际的差异点，通用判据见主线的十章。

## 二、GDS 的三个定义性特征

| 特征 | GDS 做法 | 后果 |
| --- | --- | --- |
| 数据模型中心 | PNR（订座记录） | 先订座再出票，票号是 PNR 的结果 |
| 运价来源 | 公布运价手册（Fare Basis）+ 有限折扣 | 同一航班的价由运价规则算，不是动态报价 |
| 报文协议 | EDIFACT / 专用协议 | 报文定长、字段位置固定，改字段要改解析 |

实测（`seed=20261206`）：GDS 均价 **1,096.14 元**，NDC 均价 951.55 元（低 13.19%）；GDS 更低的班次 154/500（30.8%）——**GDS 不是「更贵」而是「定价自由度低」**。

## 三、EDIFACT 报文的字段位置陷阱

EDIFACT 报文是定长/分段结构，字段位置错了不会报错，只会解析出错误的值：

::: danger 定长报文的三个坑
1. **字段错位**：某段多一个可选字段，后面全部前移一位。正确做法是按段标识符（segment tag）定位，不按字符偏移。
2. **日期格式**：GDS 用 `DDMMMYY`（如 `15DEC26`），与 ISO 8601 不同。解析错会跨年。正确做法是显式解析并校验月份缩写表。
3. **金额小数位**：EDIFACT 金额常不带小数点（如 `120000` 表示 1200.00），需按货币的最小单位元信息还原。忽略货币会把 JPY（无小数）当 CNY（两位小数）处理。
:::

## 四、GDS 判据与主线判据的关系

| 判据 | GDS 代际含义 | 主线对应 |
| --- | --- | --- |
| PNR 身份 | 一个 PNR 多旅客、多票号 | `AVR-A` 通用 |
| 运价手册 | Fare Basis + 折扣规则 | `AVP-G` 渠道价差 |
| 报文解析 | 段标识定位、日期格式、货币小数位 | 本页专属 |
| 出票状态 | PNR 状态 → 票号 | `AVT-C` 通用 |

**通用判据（订座、支付、值机、里程、对账）在十章里已经写透，本页不重复。** GDS 代际只需额外遵守「报文解析三坑」。

## 五、迁移到 NDC 的边界

从 GDS 迁到 NDC 不是「换报文格式」，而是**换数据模型**：

| 维度 | LegacyGDS | ModernNDC | 迁移要点 |
| --- | --- | --- | --- |
| 中心 | PNR | Offer + Order | 先有报价再有订单，不是先订座 |
| 运价 | 手册规则 | 动态报价含附加服务 | 价差需重新对账 |
| 附加服务 | 报文外挂 | Offer 内嵌 | 行李/选座进报价，别再单独收费字段 |

**迁移不是删除旧数据**：存量 PNR 仍需按 GDS 口径查，历史票的退改签按 PNR 条款快照算（见 [运价与退改签](../FarePricing/index.md)）。

## 六、验证方式

```shell
# 验证 GDS/NDC 价差读数（两代共用的实测脚本）
python3 av_measure.py | sed -n '/渠道/,/身份/p'
# 期望：GDS 均价 1,096.14 / NDC 均价 951.55（-13.19%）
```

## 七、参考资料

- IATA, *EDIFACT PNRGOV / Airline Distribution* — https://www.iata.org/
- IATA, *New Distribution Capability (NDC)* — https://www.iata.org/en/programs/passenger/ndc/