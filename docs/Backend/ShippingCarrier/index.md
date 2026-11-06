# 履约交付与承运商集成工程

客户点了「发货」，你的系统里多了三个布尔值：`label_created=true`、`shipment_status=SHIPPED`、`tracking_no=SF1234...`。而客户手里什么都没有——因为包裹还在仓库的笼车里，等着晚上八点那趟揽收。

本专题讲**一票包裹从「决定发货」到「账单结清」的完整交付链**：地址能不能到、渠道怎么选、面单怎么取、纸怎么打出来、轨迹怎么归一、异常件怎么定性、账单怎么核对。它不讲某家快递的开放平台怎么注册，只讲**这条链上哪一段会安静地失败、失败之后由谁承担**。

<p style="text-align:center;"><img src="./assets/shippingcarrier-logo.png" style="zoom:75%;" alt="履约交付与承运商集成工程 Logo" /></p>

::: tip 一句话理解
承运商是**你唯一无法用事务包住的外部系统**：它能收下你的请求、返回 200、给你一个运单号，然后什么都不做。**「调用成功」是它的语义，「被揽收」才是你的语义**，两者之间本机差了 **7.11%**。
:::

::: info 本专题与相邻专题的分工
- **订单状态机与履约编排** → [电商 · 订单状态机](../Ecommerce/OrderStateMachine/index.md)：那边定义「什么时候该发货」，本专题只处理「发货这个动作怎么落到承运商手里」。
- **库存预占与扣减** → [电商 · 库存](../Ecommerce/Inventory/index.md)：拆包决策（一单发几个包裹）要用库存与仓内结构，本专题只取「拆包结果」作为输入。
- **幂等与状态机** → [幂等与状态机工程](../IdempotencyStateMachine/IdempotencyKey/index.md)：那边的幂等键针对**你的**写接口，本专题的幂等键针对**承运商**的取号接口——它多一层「外部系统已建单、你的响应丢了」。
- **批量数据交换** → [批量数据交换工程](../BulkDataExchange/index.md)：承运商账单、轨迹补推都是文件或大批量接口，文件契约那边讲透，本专题只讲**账单里该比什么**。
- **对账与差异归口** → [账务 · 对账](../Ledger/Reconciliation/index.md)：那边对的是**你自己的三向账**，本专题对的是**承运商开给你的账**（外部账单，错在对方）。
- **消息通知与触达** → [消息通知与触达工程](../NotificationDelivery/index.md)：轨迹变化要不要通知客户、发几次、走哪个通道，全归那边；本专题只产出「归一后的事件」。
- **缓存与地理数据** → [分布式缓存](../DistributedCache/index.md)：行政区划、邮编、偏远地区表是典型的**读多写少 + 定期全量替换**，缓存策略在那边。
- **运费与成本核算** → [工程度量 · 质量与成本](../../Tools/EngineeringMetrics/QualityMetrics/index.md)：单位履约成本的归集口径在度量侧，本专题只保证「账单上的钱能被解释清楚」。
:::

## 目录

- [总览：七段交付链与三个「已发货」](Overview/index.md)
- [取号契约：运单号、子母件与幂等](LabelContract/index.md)
- [面单渲染与打印：ZPL、DPI 与贴纸](LabelRender/index.md)
- [选渠道：地址、可达与运价](Sourcing/index.md)
- [轨迹归一：词汇、乱序与重复](TrackingNormalize/index.md)
- [异常件与时效承诺](ExceptionPromise/index.md)
- [承运商账单核对](InvoiceAudit/index.md)
- [实战：一票包裹的最小可跑链路](Practice/index.md)
- [常见问题与分诊](FAQ/index.md)

## 专题地图

![履约交付与承运商集成专题地图](./assets/sc-topic-map.svg)

## 判据纪律

沿用全库写法：**每页 8 条，编号形如 `LGO-A`**，逐页前缀唯一，可被 `utils/audit` 下的判据类巡检机械核对。每条判据回答三件事：**看什么现象、判成什么、不满足时改哪里**。

| 页 | 判据族 | 这一族管什么 | 条数 |
| --- | --- | --- | --- |
| 总览 | `LGO-A` ~ `LGO-H` | 七段链、三个「已发货」、四个必失接缝、接缝归属 | 8 |
| 取号契约 | `LGL-A` ~ `LGL-H` | 运单号唯一、子母件、幂等键、面单有效期、作废、字段完备 | 8 |
| 面单渲染 | `LGR-A` ~ `LGR-H` | 点数与物理尺寸、DPI、字体、条码静区、内容不可篡改、重打 | 8 |
| 选渠道 | `LGS-A` ~ `LGS-H` | 计费重、分区、可达性、地址归一、报价时效、兜底渠道 | 8 |
| 轨迹归一 | `LGT-A` ~ `LGT-H` | 状态词汇、乱序、重复、时区、源可信度、终态锁定 | 8 |
| 异常件 | `LGX-A` ~ `LGX-H` | 例外分类、可恢复性、承诺日、赔付判定、客户可见、超时 | 8 |
| 账单核对 | `LGB-A` ~ `LGB-H` | 三层核对、重量复核、附加费、重复行、争议窗口、留证 | 8 |
| 实战 | `LGP-A` ~ `LGP-H` | 表结构、七步流水、负向验收、可重跑、验收 SQL | 8 |
| 常见问题 | `LGQ-A` ~ `LGQ-H` | 分诊表、误判、止血顺序、上线自查 | 8 |

合计 **9 族 72 条**。

## 事实与规格速览（2026-10 口径）

这类工程的参数**一半写在承运商文档里、一半写在合同里**，而合同那一半读不到。下面只列能查到出处的公开事实：

| 事项 | 现状 | 对交付链的影响 |
| --- | --- | --- |
| 面单规格（国内） | 主流是 **76×130mm**，另有 100×150 / 100×180 / 100×210；顺丰开放平台对 76×130 模板的说明里写明「新用户默认使用 76×130 模板」 | 规格决定模板坐标系，混用会裁掉底部条码。见[面单渲染](LabelRender/index.md) |
| 条码最小尺寸（顺丰 76×130） | 条码区**最小 66×13mm**；编码规则 `Code128Auto`/`Code128`；左右各留空 ≥5mm、上 ≥3mm、下 ≥2mm | 条码压到边距就是「打印正常、扫描枪读不出」。见[面单渲染](LabelRender/index.md) |
| 一票多件 | 顺丰规则：一票一件只打运单号；一票多件需打**子单号、母单号、件数标识** | 「一票多件」不是多条记录，是**一个主单号 + N 个子单号**。见[取号契约](LabelContract/index.md) |
| ZPL 画布（4×6 英寸） | 203dpi → `^PW812^LL1218`；300dpi → `^PW1200^LL1800`；**10×15cm 在 203dpi 是 800×1200** | 4×6in 与 10×15cm 差 12~13 点（≈1.6mm），贴边字段会画出纸外。见[面单渲染](LabelRender/index.md) |
| ZPL 语法要点 | 每个可打印字段必须 `^FS` 结束；`^CI28` 启用 UTF-8；命令**区分大小写**（`^FO` ≠ `^fo`） | 漏 `^FS` 是最常见的「输出乱码」原因。见[面单渲染](LabelRender/index.md) |
| UPS 状态类型（Track） | `M`/`MV` = manifest、`X` = exception、`I` = in-progress、`U` = update、`D` = delivery；status-code 是 **2 字符** | 6 个类型 + 2 字符码，与国内节点码是**两套词汇**。见[轨迹归一](TrackingNormalize/index.md) |
| 聚合平台的归一态 | 常见 9 态：`inforeceived` / `transit` / `pickup` / `undelivered` / `delivered` / `exception` / `expired` / `notfound` / `pending` | 归一态是**第三方定义**，与你的内部态不是一一映射。见[轨迹归一](TrackingNormalize/index.md) |
| 账单元数据 | UPS 的 `Track Alert` 订阅接口一次最多 100 个运单号；订阅**不留历史**，历史要用 Track API 取 | 「推送」不等于「可回放」，必须有拉取兜底。见[轨迹归一](TrackingNormalize/index.md) |
| 行业账单错误率 | 多家第三方审计商给出的区间是 **3%~8%**（按金额），主因是体积重/重量复核、地址更正、附加费、重复行 | 账单不核就是默认接受。见[承运商账单核对](InvoiceAudit/index.md) |
| 争议窗口 | 各家条款差异极大，公开资料里能看到 30 / 60 / 180 天三种说法，**且按费用类型不同** | 本库**不写死天数**：窗口以合同为准，代码里做成可配置项并在到期前 15 天告警。见[承运商账单核对](InvoiceAudit/index.md) |

::: warning 三个「不能全信」
1. **不能全信承运商返回的「成功」**。本机 10,000 单模拟：取号调用成功 **9,963**、拿到可用面单 **9,871**、有揽收扫描 **9,289**——从「调用成功」到「真有揽收」掉了 **711 单（7.11%）**。三者是三个不同的事实，报表里只报第一个就会得出「履约率 99.6%」。
2. **不能全信轨迹的「最后一条」**。同一批事件按到达顺序取最后一条，与按 `event_time` 排序取最后一条，**1.60%** 的票结论不同；叠加重推（本机虚增 **30.82%**）之后，这个比例只会更大。
3. **不能全信账单的「总额对得上」**。本机 3,000 行账单、146 行真错误：只比总额能发现 **100 行（68.5%）**，剩下的 46 行看不见——其中 **16 行是「重量上调 + 折扣下调」净额为零**，总额分毫不差，钱却按错误的重量在算。
:::

## 七个必失点（本专题的全部理由）

这七条不是「注意一下」，而是**结构性的**：只要实现里缺少对应的一条，交付就会安静地失守。

1. **把「取号成功」当成「已发货」**——三个布尔值被合成一个，仓库漏发、揽收未到、面单作废全部不可见。本机口径差 **7.11%**。见[总览](Overview/index.md)。
2. **取号没有幂等键**——超时重试是常态，本机 12% 的响应丢失会让 1,000 单产出 **1,360 个运单号**，多出来的面单要么作废（有手续费）要么永远躺在系统里。见[取号契约](LabelContract/index.md)。
3. **面单按「屏幕看着对」验收**——4×6in 与 10×15cm 在 203dpi 差 **13 点**，条码静区不足时打印正常、扫码枪读不出，而错在仓库现场、账单在两周后。见[面单渲染](LabelRender/index.md)。
4. **用实重报运费**——体积重（除数 6000）在 **62.39%** 的包裹上胜出，平均每件「增重」**0.702 kg**；报错重量等于把差额留给承运商复核时补收。见[选渠道](Sourcing/index.md)。
5. **轨迹按到达顺序覆盖状态**——本机 **1.60%** 的票终态被旧事件改写，客户看到「已签收」又变回「运输中」。见[轨迹归一](TrackingNormalize/index.md)。
6. **承诺日用自然日算**——「3 天达」按自然日算，**28.96%** 的承诺日落在周末，客户在周末等一个不会来的件。见[异常件与时效承诺](ExceptionPromise/index.md)。
7. **账单只核总额**——**31.5%** 的错误行在总额层面看不见，其中「净额为零」的那一类永远发现不了。见[承运商账单核对](InvoiceAudit/index.md)。

## 为什么这里没有版本目录

本专题**不建 `v1/` `v2/` 这类版本目录**，理由三条：

1. **换代的是接口，不是判据**。从某家开放平台换到另一家、从 SOAP 换到 REST、从 XML 换到 JSON，变的是字段名；而「运单号必须唯一」「面单必须能被扫出来」「承诺日必须按工作日算」「账单必须逐项核」这四条一字未变。
2. **并存差异是渠道，不是代际**。同一时期里法人仓发货走 A、大件走 B、跨境走 C——它们是**并存的三条渠道**，不是新旧两代。按版本建目录会把「渠道对照」拆成历史存档，反而更难查。
3. **可验证的差异已收敛进表格**。凡是有「两种做法」的地方（76×130 vs 100×150、自然日 vs 工作日、只比总额 vs 逐项比、体积重除数 6000 vs 5000），都用同一张表写清「什么时候用哪个、差多少」，并附本机读数。

作为对照，本库确实存在**需要**版本目录的主题：[Spring 5 / Spring 6](../Java/Frame/Spring/index.md)、[Vue 2 / Vue 3](../../Frontend/Frame/Vue/index.md)、[MySQL 5.7 / 8.4](../../DB/SchemaEvolution/index.md)——它们的共同点是**同一个产品的两代 API 不兼容、且旧版仍在跑**，与本题不同。

## 三条底线

::: danger 三条不可让步的底线
1. **三个「已发货」必须分开存**：`label_created`（我方拿到面单）、`handed_over`（承运商揽收扫描）、`delivered`（签收）是三个独立事实，各有各的时间戳与证据。合成一个布尔值，等于把「客户在等」这件事从系统里删掉。见[总览](Overview/index.md)。
2. **任何写承运商的调用都要带幂等键，且键来自业务单号**。不要用「时间戳 + 随机数」——重试时它变了，承运商就会新建一票。本机 1,000 单在 12% 响应丢失下产出 **1,360 个运单号**。见[取号契约](LabelContract/index.md)。
3. **账单必须能回答「这一分钱为什么」。** 只对总额的对账在算术上成立，在责任上不成立：它说不清是重量被改、单价错了、还是多了一笔附加费。见[承运商账单核对](InvoiceAudit/index.md)。
:::

## 阅读顺序

先读[总览](Overview/index.md)拿到七段链与三个「已发货」，然后按手上的问题选主线：

- **仓库说发了、客户说没收到** → [常见问题与分诊](FAQ/index.md) 的十二行分诊表，再按指向跳
- **要设计运单表与取号接口** → [取号契约](LabelContract/index.md)
- **面单打出来扫不出、或者被裁掉** → [面单渲染](LabelRender/index.md)
- **运费比预期高、渠道选得不对** → [选渠道](Sourcing/index.md)
- **轨迹乱序、客户看到状态倒退** → [轨迹归一](TrackingNormalize/index.md)
- **客户问「说好三天怎么还没到」** → [异常件与时效承诺](ExceptionPromise/index.md)
- **月底账单对不上、想追回多收的钱** → [承运商账单核对](InvoiceAudit/index.md)
- **要从零搭一条能验收的最小链路** → [实战](Practice/index.md)，按 S1~S10 走

## 参考资料

- UPS Developer Portal《Track Alert》（status-type 六类与 2 字符 status-code；单次最多订阅 100 个运单号；订阅不留历史）：<https://developer.ups.com/api/reference>
- UPS《Quantum View Manage User Guide》（manifest / in transit / out for delivery / exception / delivered 的状态划分）：<https://wwwapps.ups.com/media/en/gb/Quantum_View_User_Guide.pdf>
- 顺丰开放平台《国内丰密电子面单打印规则》（76×130 等四种模板、条码最小 66×13mm、一票多件的子母单规则）：<https://open.sf-express.com/InternalWaybillGuide>
- 京东物流开放平台《云打印接入指南》（模板编辑器、打印组件、云端渲染三条路径）：<https://open.jdl.com/>
- Zebra《ZPL II Programming Guide》（`^PW`/`^LL` 以点为单位、`^FS` 字段结束、`^CI28` UTF-8）：<https://docs.zebra.com/>
- GS1《General Specifications》（SSCC-18 结构、AI(00)、Code 128 静区要求）：<https://www.gs1.org/standards/barcodes-epcrfid-id-keys/gs1-general-specifications>
- JASCI《UCC-128 / GS1-128 Retail Compliance Labels Guide》（4×6 标签、203dpi 起、AI 括号不进入条码数据）：<https://jascicloud.com/blog/retail-compliance-labels-guide>
- PostgreSQL 文档《Constraints》（唯一约束、部分唯一索引、`EXCLUDE`，运单号与幂等键的落库方式）：<https://www.postgresql.org/docs/current/ddl-constraints.html>
- IANA Time Zone Database（承运商时间戳的时区归一）：<https://www.iana.org/time-zones>
