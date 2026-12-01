# 交易撮合与订单簿工程

<p style="text-align:center;"><img src="./assets/me-logo.png" alt="交易撮合与订单簿工程" style="zoom:75%;" /></p>

撮合系统的特殊性在于：它**不能「大概对」**。一次多扣的保证金、一笔顺序颠倒的成交、一个被跳过的行情序号，事后都会变成一条要人工解释的账。而它偏偏又是一台**每秒要处理几十万次状态迁移**的状态机——性能要求与正确性要求同时压在同一条循环里。

本册把这件事拆成五层：**不变量**（什么永远成立）、**规则**（什么价位、什么顺序能成交）、**账务**（钱和券怎么记）、**工程**（行情怎么发、延迟怎么量）、**落地**（一个能跑的最小内核）。每一层都能单独验收，也能单独出错。

::: info 本册定位与读数口径
适用对象：写交易、撮合、竞价、抢购、库存扣减这类「有限资源 + 严格顺序」系统的后端工程师与测试工程师。读者已经会写增删改查，但需要回答「为什么这台机器不能重启」「为什么两边的账差一笔」。

全部读数来自本机 **Python 3.13.12 标准库**的实现与实验（单进程、单线程、无网络、无持久化），固定种子 `20261115`，脚本不入库、明标「非生产」。这些数字的用途是**比大小、看量级、找拐点**，不是报线上容量——线上容量必须自己在目标硬件上量。

三处口径先说清：① 「笔/秒」指撮合主循环的吞吐，不含网关与落盘；② 「µs」是 `time.perf_counter()` 的分段均值，本机为普通开发机，绝对值不可外推；③ 集合竞价的「候选价」指委托价去重后的价位集合，不是价格档位的全区间。
:::

## 一、一句话定位

**撮合不是「把买单和卖单配起来」，而是「用一个唯一的顺序，把一堆并发的意图折叠成一条可重放的事件流」。**

只要顺序唯一，结果就可重放、可审计、可对账；顺序一旦不唯一，后面所有环节都只能靠人工补账。

## 二、七段链与专题地图

![一笔委托的七段旅程](./assets/me-seven-chain.svg)

七段里只有「撮合」是纯函数：给定簿状态和一笔委托，输出是确定的。其余六段都在处理「外部世界会骗你」——断线、重发、超时、乱序、时钟偏移。

![专题地图：五层十页](./assets/me-topic-map.svg)

| 层 | 回答什么 | 在哪一页 |
| --- | --- | --- |
| 建模 | 什么叫「对」：不变量、状态机、必失点 | [总览](Overview/index.md) |
| 结构 | 订单簿怎么存、盘口怎么算 | [订单簿](OrderBook/index.md) |
| 规则 | 什么能成交、剩余怎么处理 | [撮合规则族](Matching/index.md) |
| 顺序 | 序号、重放、快照、缺口 | [序号与重放](Sequencing/index.md) |
| 账务 | 冻结与释放、成交回报、日终对账 | [交易前风控](RiskGate/index.md) · [日终对账](Reconciliation/index.md) |
| 工程 | 行情分发、延迟与容量 | [行情分发](MarketData/index.md) · [延迟与容量](Latency/index.md) |
| 落地 | 一个能跑的内核与八条用例 | [实战：最小内核](Practice/index.md) |
| 收口 | 八个高频现象怎么分诊 | [速查与排障](FAQ/index.md) |

## 三、十行分工表

库内已有九册写到「顺序」「幂等」「账」的边上。边界必须写死，否则同一件事会有两套口径：

| 相邻专题 | 它回答什么 | 本册回答什么 |
| --- | --- | --- |
| [消息队列 · 分区与顺序](../MessageQueue/Overview/index.md) | 消息怎么持久化、分区内怎么保序、消费位点怎么提交 | 内存里的定序怎么做到「重放结果逐笔一致」 |
| [事件溯源](../EventSourcing/index.md) | 事件日志、投影、快照的通用范式 | 撮合事件流的具体形状与哈希校验方式 |
| [幂等状态机](../IdempotencyStateMachine/index.md) | 请求级幂等的状态机写法 | 下单与撤单的幂等键怎么定、重复请求为什么不能双冻 |
| [高并发设计](../HighConcurrency/index.md) | 限流、降级、池化、缓存 | 单写者撮合为什么不需要锁，以及瓶颈落在哪一段 |
| [分布式锁](../DistributedLock/index.md) | 多节点互斥与租约 | 撮合用「单写者」替代「分布式锁」的取舍 |
| [复式记账](../Ledger/index.md) | 借贷平衡、科目、流水 | 资金三段账（可用/冻结/已花）与成交后的转移方向 |
| [风险决策](../RiskDecision/index.md) | 授信、评分、规则引擎 | 交易前「能不能下这一单」的确定性额度校验 |
| [审计与取证](../AuditForensics/index.md) | 日志不可篡改、取证链 | 重放哈希如何证明「当时的状态就是那个」 |
| [时序数据库](../../DB/TimeSeries/index.md) | 行情/指标怎么落库、怎么降采样 | 实时分发链路上的增量、缺口与合并 |
| [全球化与时区](../../Backend/Globalization/TimeZoneDST/index.md) | 交易日的时区与切日 | 本册只约定「序号单调」，时间只做标注不做排序 |

## 四、判据族

沿用全库写法：**每页 8 条，编号形如 `MEO-A`**，逐页前缀唯一，可被 `utils/audit` 下的判据巡检机械核对。每条判据都要能回答三件事：**看什么现象、判成什么、不满足时改哪里**。

| 页 | 判据族 | 这一族管什么 | 条数 |
| --- | --- | --- | --- |
| [总览](Overview/index.md) | `MEO-A` ~ `MEO-H` | 不变量、状态机、必失点登记 | 8 |
| [订单簿](OrderBook/index.md) | `MEB-A` ~ `MEB-H` | 价位索引、队列、盘口一致性 | 8 |
| [撮合规则族](Matching/index.md) | `MEM-A` ~ `MEM-H` | 优先级、订单类型、自成交、集合竞价 | 8 |
| [序号与重放](Sequencing/index.md) | `MES-A` ~ `MES-H` | 定序、缺口、快照、哈希 | 8 |
| [交易前风控](RiskGate/index.md) | `MER-A` ~ `MER-H` | 三段账、预冻结、幂等、限额 | 8 |
| [行情分发](MarketData/index.md) | `MED-A` ~ `MED-H` | 增量、缺口、合并、多路复用 | 8 |
| [日终对账](Reconciliation/index.md) | `MEC-A` ~ `MEC-H` | 逐键比、差异分类、差异归零 | 8 |
| [延迟与容量](Latency/index.md) | `MEL-A` ~ `MEL-H` | 分段、尾延迟、容量口径 | 8 |
| [实战：最小内核](Practice/index.md) | `MEP-A` ~ `MEP-H` | 契约、用例、验收 | 8 |
| [速查与排障](FAQ/index.md) | `MEF-A` ~ `MEF-H` | 现象到段的映射 | 8 |
| [旧代：FIX 文本协议](ProtocolFIX/index.md) | `MEX-A` ~ `MEX-H` | 定界、会话、校验、迁移 | 8 |
| [当前主线：定长二进制](ProtocolSBE/index.md) | `MEY-A` ~ `MEY-H` | 偏移、版本、兼容、工具链 | 8 |

## 五、版本目录：按线格式的代际拆

本主题存在**同一份业务语义、两套互不兼容的线格式**：旧代用文本 tag=value（FIX 4.4），当前主线用定长二进制（SBE 风格）。两者的错误语义、兼容规则、排障手段都不同，按 `AGENTS.md` 第 3 节建两个版本目录，旧内容原样保留、标注状态、不覆盖：

| 版本目录 | 覆盖什么 | 状态 | 新项目可用 |
| --- | --- | --- | --- |
| [旧代：FIX 文本协议](ProtocolFIX/index.md) | `8=/9=/35=…10=` 定界、会话序号与重传、校验和、字符集 | **仅存量项目使用 · 已停止新增** | 否，只用于对接存量柜台与做迁移映射 |
| [当前主线：定长二进制](ProtocolSBE/index.md) | 定长布局、`blockLength` 扩展、schema 版本协商、字节序 | **当前主线 · 持续维护** | 是 |

三条口径：

1. **真正需要版本目录的是「同一件事两套写法」。** 一条 13 字段的新单：FIX 161 字节、解析 8.7 µs/条；定长 62 字节、解析 0.35 µs/条（25×）。这不是「编码风格差异」，而是「解析器要不要扫分隔符」的架构差异，必须分开写。
2. **协议只是载具，判据要复用。** 序号、重放、对账的判据与线格式无关，所以 `MES` / `MEC` 两族不为版本目录复制一份。
3. **旧代不删除、不改写。** 存量柜台仍在跑 FIX，迁移说明只在旧页补一张映射表，新能力一律写进主线页。

## 六、怎么读这一册

1. 先读[总览](Overview/index.md)，把六个状态和三条不变量记住——后面每一页都在复用这三条。
2. 再读[订单簿](OrderBook/index.md) 与[撮合规则族](Matching/index.md)，这两页决定「对不对」。
3. 然后读[序号与重放](Sequencing/index.md)，它决定「能不能证明自己是对的」。
4. 账务两页（[风控](RiskGate/index.md) / [对账](Reconciliation/index.md)）可以独立于撮合阅读，适合只做「库存扣减 / 额度占用」的读者。
5. [实战](Practice/index.md) 里的内核约 90 行，建议照着敲一遍再回看前面五页。

## 参考资料

- [FIX Trading Community — FIX 4.4 Specification](https://www.fixtrading.org/standards/fix-4-4/)：会话层、序号与重传的权威定义
- [FIX Trading Community — Simple Binary Encoding (SBE)](https://www.fixtrading.org/standards/sbe/)：定长布局与 schema 版本机制
- [LMAX — The LMAX Architecture](https://martinfowler.com/articles/lmax.html)：单写者 + 事件溯源撮合的结构性说明
- [Nasdaq — TotalView-ITCH 5.0 Specification](https://www.nasdaqtrader.com/content/technicalsupport/specifications/dataproducts/NQTVITCHspecification.pdf)：行情增量的序号与缺口处理
- [本库：事件溯源](../EventSourcing/index.md)
- [本库：幂等状态机](../IdempotencyStateMachine/index.md)
