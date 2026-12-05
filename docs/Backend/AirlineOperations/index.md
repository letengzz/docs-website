# 航空客运与常旅客里程结算

同一场航班，订座系统说「卖了 276,182 个座」，支付网关说「出了 266,502 张票」，值机系统说「登机 240,529 人」，常旅客系统说「里程入账 273,429,874 里」。**四个系统都没报错，日志里全是 200，但四个答案互不相等。**

**这就是航空客运与里程结算的形态：一张客票被订座、支付出票、值机承运、里程入账各「完成」一次，四处各自能自证，却谁也不等于谁。** 本册不教怎么开航空公司（那是运行合格审定与机队规划的事），也不教怎么接一家 GDS（那是 [开放平台](../OpenPlatform/index.md) 的事），只回答一件事：**当四个「完成」都成立但结论互斥时，拿什么裁决、拿什么固化、拿什么回滚。**

<p style="text-align:center;"><img src="./assets/airline-logo.png" alt="航空客运与常旅客里程结算" style="zoom:75%;" /></p>

::: tip 一句话理解
客票不是「一张票」，是**把一次运输翻译成四份互不相等的证据**：PNR 订座、支付出票、值机承运、里程入账；把其中任何一个当成另外三个，都会得到一个看起来全绿、实际天天在少收和多收的账。
:::

![航空客运七段链专题地图](./assets/av-topic-map.svg)

## 防重复核查（取第 286 行前先测后切）

开工前按「邻页行数 + 未回答的问题」双判据核查了库内近邻，结论是**术语有重叠、研究对象不重叠**：

| 近邻专题 | 已覆盖到哪 | 没回答的问题（本专题的立身之处） |
| --- | --- | --- |
| [车队运输与调度](../FleetTransport/index.md) | 车辆装了多少、跑了多少、该收多少 | 客票的「订座 ≠ 出票 ≠ 登机」四个完成怎么各自对账 |
| [预约与资源档期](../AppointmentBooking/index.md) | 一个资源某一时段的一个位、占位与核销 | 座位是「可售库存 + 超售 + no-show」三层，不是固定档期位 |
| [酒店房态与渠道对账](../LodgingOps/index.md) | 房晚、逐夜价、营业日切点、佣金基数 | 航班的「航季日 vs 自然日 vs UTC」三套日期与跨零点归属 |
| [常旅客与忠诚度计划](../LoyaltyProgram/index.md) | 积分池、兑付率、breakage 与负债估计 | 里程累积按距离×舱位率、代码共享双计、定级里程三口径 |
| [资金管理与现金流预测](../Treasury/index.md) | 账面/冻结/在途/头寸四种余额 | 票款在销售、开账、清算三个系统间的四形状差异 |
| [多币种与汇率折算](../MultiCurrency/index.md) | 汇率快照、方向、精度 | 本册只写「销售货币 vs 结算货币」这一处断面，不重写折算机制 |

**先测后切读数**：`航空客运` 0 篇、`常旅客` 0 篇（逐篇打开均为忠诚度计划的顺带一句）、`机票` 命中的 5 篇全是语音识别示例 / 差旅报销凭证 / 电子行程单抵扣，`值机` 0 篇、`里程兑换` 0 篇；`GDS` 的命中是 Neo4j 的 Graph Data Science（同形不同义），`NDC` 0 篇 → **航空订座分销这一片确为库内空白**。判据族 `AVO AVS AVR AVT AVC AVP AVM AVB AVX AVQ` 逐族 `grep -ro` 实测 **0 撞号**（不用 `AVF`，它与既有前缀相近易混；`AVN`/`AVL` 也避开）。

## 与相邻专题的分工

| 相邻专题 | 那边讲什么 | 本专题讲什么 | 为什么不互相替代 |
| --- | --- | --- | --- |
| [预约与资源档期](../AppointmentBooking/index.md) | 档期位、超售概率与候补 | 机座超售的拒载赔付 vs 空座机会成本平衡点 | 档期超售回答「该不该超售」，本册回答「超售几个点最优」 |
| [常旅客与忠诚度计划](../LoyaltyProgram/index.md) | 积分池、兑付率、breakage 估计 | 里程累积与兑换的四个口径与双计 | 那边管负债总量，本册管单票里程怎么落账 |
| [资金管理](../Treasury/index.md) | 头寸与现金流 | 票款在销售/开账/清算的三系统四形状 | 通用余额口径 ≠ 航空结算的拒付与跨期 |
| [Ledger 对账](../Ledger/Reconciliation/index.md) | 借贷横平与差异四形状 | 结算四形状在航空场景的归因与净额陷阱 | 通用门管形状，本册管形状在航司的归因 |
| [多币种](../MultiCurrency/index.md) | 汇率快照与折算 | 国际客票销售货币与结算货币的分叉点 | 换算机制通用，分叉点属于客票结算契约 |
| [零售 POS](../RetailPOS/index.md) | 门店离线收银与班结 | 出票后的作废/退票/改签状态机 | 一个是钱货两清，一个是运输凭证的生命周期 |

## 版本组织（按补充要求，本主题建两个版本目录）

航空客票的分销协议存在**互不兼容的两代**：

| 版本目录 | 协议代际 | 状态 | 数据模型中心 |
| --- | --- | --- | --- |
| [LegacyGDS](./LegacyGDS/index.md) | EDIFACT 报文 / PNR 为中心 | **仅存量项目使用 · 已停止新增** | 订座记录 + 公布运价手册 |
| [ModernNDC](./ModernNDC/index.md) | NDC Offer/Order 模型 | **当前主线 · 维护中** | Offer 报价 + Order 订单 |

这两代**不是同一份代码的两个分支**：GDS 以 PNR 为中心，先订座再出票，运价来自公布运价手册；NDC 以 Offer/Order 为中心，报价与订单一体、可含附加服务。旧版 GDS 仍需存量维护（大量企业差旅与存量系统仍走 EDIFACT），故按 `AGENTS.md` 第 3 节**建版本目录、旧版页顶标状态、不覆盖旧内容**。

小版本与补丁（如 NDC 21.3 / 22.1 的 schema 增量）**不建目录**，在页内用 `:::info` 说明。

先例指路：[Spring5 与 Spring6](../Java/Frame/Spring/Spring5/index.md)、[Vue2 与 Vue3](../../Frontend/Frame/Vue/Vue2/index.md)、[DNS 旧版栈与当前主线栈](../../Ops/DnsResolution/index.md)。

## 专题地图（10 章）

| 页面 | 回答什么问题 | 判据族 | 条数 |
| --- | --- | --- | ---: |
| [总览：七段链与四个安静失败](Overview/index.md) | 哪四个「完成」互不相等，哪四段失败不报错 | `AVO-A`~`AVO-H` | 8 |
| [订座与超售：PNR 的三种库存](Booking/index.md) | 8% 超售为什么是最优点，10% 为什么反转 | `AVR-A`~`AVR-H` | 8 |
| [支付与出票：弃票与幂等](PaymentTicketing/index.md) | 9,680 张弃票怎么发现，重投怎么不重复扣款 | `AVT-A`~`AVT-H` | 8 |
| [值机与登机：no-show 与拒载](CheckInBoard/index.md) | 25,973 个 no-show 与超售拒载的边界 | `AVC-A`~`AVC-H` | 8 |
| [运价、燃油与退改签](FarePricing/index.md) | 退票费按票价百分比 vs 时间阶梯差 127.9% | `AVP-A`~`AVP-H` | 8 |
| [里程累积：距离 × 舱位率](MileageAccrual/index.md) | 代码共享双计 3.30%、EQM ≠ 奖励里程 30.2% | `AVM-A`~`AVM-H` | 8 |
| [里程兑换与负债](Redemption/index.md) | 沉淀率 80.82% 与负债虚增 | `AVB-A`~`AVB-H` | 8 |
| [结算对账：四形状与净额陷阱](Settlement/index.md) | 净额只暴露 17.24% 的问题金额 | `AVS-A`~`AVS-H` | 8 |
| [实战：9 表 3 触发器的票务账本](Practice/index.md) | 完整 DDL、14 条断言与一条反向探针 | `AVX-A`~`AVX-H` | 8 |
| [常见问题](FAQ/index.md) | 五个误区与六个高频追问 | `AVQ-A`~`AVQ-H` | 8 |

合计 **10 族 80 条判据**，逐页 8 条。每条只回答三件事：**约定是什么 / 定错了会怎样 / 怎么验证没被破坏**。

## 实测口径声明

本册所有数字来自仓库外 Python 3.13.12 + SQLite 3.50.4 实测，**固定种子 `seed=20261206`**，脚本不入库、不提交，读者按各页给出的命令可复跑。规模为 90 天 × 10 航线 × 2 班/天 = 1,800 航班；四口径与结算读数均为该数据集上的真实计算结果，不是估算或抄自二手文章。

## 参考资料

- IATA, *Passenger Service Charge (PSC) / New Distribution Capability (NDC)* — https://www.iata.org/en/programs/passenger/ndc/
- IATA, *Resolution 722f / 724f — Passenger Accounting & Settlement* — https://www.iata.org/en/programs/finance/settlement/
- ICAO, *Annex 9 — Facilitation*（护照与值机数据口径）— https://www.icao.int/
- 中国民用航空局，《民航旅客运输服务推广使用电子行程单公告》（2024 年第 9 号）
