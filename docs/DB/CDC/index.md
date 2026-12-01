# 数据同步与 CDC

<p style="text-align:center;"><img src="./assets/cdc-logo.png" style="zoom:75%;" /></p>

数据同步与 CDC（Change Data Capture，变更数据捕获）解决的是同一个问题：**业务库是唯一事实来源，而搜索、缓存、数仓、图库都需要「跟着变」**。本专题讲清楚一条可靠同步管道的全部要件——为什么 binlog 订阅是主流方案、Debezium / Canal / Maxwell / Flink CDC 四条路线怎么选、顺序与重复怎么处理、位点丢了怎么办，并用「博客平台 MySQL → Elasticsearch 检索同步」做一次完整实战。

::: tip 一句话理解
双写是把「同步」埋进业务代码里，每次多写一处且失败无解；CDC 是把「同步」抽出来变成一个独立的订阅者——业务代码一行不改，数据库把每次变更写进日志，订阅者从日志里读出「刚刚发生了什么」。**同步的正确性从此不再依赖业务代码写得对不对。**
:::

## 与相邻专题的分工

| 专题 | 讲什么 | 与本专题的关系 |
| --- | --- | --- |
| 本专题 | 数据同步的**方法论与工具链**：binlog 原理、四条路线、一致性、生产运维 | —— |
| [MySQL 复制](../Relational/Sharding/Migration/index.md) | 数据库**自身**的主从复制与迁移 | 主从复制与 CDC 用同一套日志，但目的不同：复制是「再造一个库」，CDC 是「把变更送出去」 |
| [本地消息表](../../Backend/Microservices/DistributedTransaction/MessageTable/index.md) | 分布式事务里用消息表 + 轮询发事件 | 那里已经写了「用 CDC 代替轮询」的进阶方向，本专题展开完整做法 |
| [Elasticsearch 实战](../NoRelational/Elasticsearch/Practice/index.md) | MySQL → ES 的两条同步路径 | 本专题实战一章就是那条链路的「完整版」：判据、断言、回滚都补齐 |
| [缓存设计](../NoRelational/Redis/Advanced/CacheDesign/index.md) | 缓存一致性的策略选型 | 「订阅 binlog 异步删缓存」在本专题里给出落地方案 |
| [分布式缓存深入 · 一致性方案](../../Backend/DistributedCache/Consistency/index.md) | 缓存与数据源之间的一致性问题与方案 | **分工边界**：本专题讲同步管道本身（binlog 解析、工具选型、位点与幂等），那边讲「缓存该在什么时机失效、选哪种一致性模型」；本页的「订阅 binlog 异步删缓存」正是两边的交汇点 |
| [数据仓库 ClickHouse](../ClickHouse/index.md) | 分析型存储的引擎与建模 | ClickHouse 是 CDC 的常见下游之一，本专题只讲「怎么送过去」 |
| [项目实战 · 全文搜索](/project/Complete/BlogPlatform/Search/index.md) | 博客平台 ngram 搜索的落地记录 | 实战一章与之衔接：什么时候值得从 ngram 升级到 ES |
| [账务与清结算 · 对账体系与差错处理](../../Backend/Ledger/Reconciliation/index.md) | 三方对账、差异分类、挂账与冲正 | 两者在**对账取数**上互补：本专题讲「怎么把业务库的变更可靠地送出去」（binlog → 对账准备库），那边讲「送出来之后比什么、差异怎么处置」。判据：**CDC 解决「数据到得齐不齐」，对账专题解决「到了之后差多少、谁来处理」**；用 CDC 把业务库实时同步到对账库后，对账不必等日终批处理 |
| [大数据生态](../BigData/index.md) | 采集之后的**承载与组织**：存哪、算什么、怎么调度、版本怎么升级 | **分工边界**：本专题回答「怎么把变更可靠地抓出来并送到下游」（binlog 解析、工具选型、位点与幂等），那边回答「送到之后放到哪、按什么语义落、怎么保证下游可复算」；判据是「问题出在管道本身，还是出在管道之后的组织方式」 |

## 专题地图

![CDC 专题地图](./assets/cdc-map.svg)

| 页面 | 内容 | 适合谁读 |
| [概述与选型](./Overview/index.md) | 四条同步路线的取舍、什么时候不该上 CDC | 所有人，先读 |
| [binlog 与 CDC 原理](./Binlog/index.md) | ROW 事件、GTID、位点、CDC 必需参数 | 写配置与排障的人，**重点读** |
| [Debezium](./Debezium/index.md) | Kafka Connect 架构、快照模式、增量快照、事件信封 | 做管道的人 |
| [Canal 与 Maxwell](./Canal/index.md) | 国产路线与轻量路线、MQ 投递、安全注意 | 做管道的人 |
| [Flink CDC](./FlinkCDC/index.md) | 增量快照算法、YAML 整库同步、schema 演进 | 做整库同步的人 |
| [一致性保障](./Consistency/index.md) | 顺序、重复、丢失三种问题的对策 | 所有人，**重点读** |
| [生产运维](./Ops/index.md) | 位点管理、监控指标、四类故障处置、灰度回滚 | 运维与值班的人 |
| [实战](./Practice/index.md) | 博客平台 MySQL → ES 同步全链路 | 想看完整过程的人 |
| [常见问题](./FAQ/index.md) | 分诊决策树、高频问答、上线自查表 | 所有人 |

## 版本状态速览

按 **2026-10** 核对各官方发布页：

| 工具 | 当前版本 | 说明 |
| Debezium | **3.7.0.Final**（2026-09-29） | 3.x 主线；按 Kafka Connect 4.3.1 构建测试；连接器要求 JDK 17+，Debezium Server / Operator / Quarkus 扩展要求 JDK 21+ |
| Canal | **1.1.8**（2026-01-16） | 适配 MySQL 8.4 / MariaDB 11 / Percona 8.0 / PolarDB-X 2.0；发布后仓库里仍有安全修复（如 Canal Admin 认证绕过），生产环境不要把 Admin 暴露到公网 |
| Maxwell | **1.45.0**（2026-07-04） | 单进程轻量路线；1.42.0 起支持 MySQL 8.4 |
| Flink CDC | **3.6.0**（2026-03-30） | 支持 Flink 1.20.x 与 2.2.x，最低 JDK 11；新增 Oracle Source 与 Hudi Sink；Pipeline Source 目前为 MySQL / PostgreSQL / Oracle |
| Apache Flink | 2.3.0（2026-06-23）主线，**1.20 为 LTS**（1.20.5） | Flink 2.x 要求 JDK 17；2.0 与 1.19 已于 2026 年中 EOL |
| MySQL | 8.0 / 8.4 LTS | binlog 默认 ROW 格式；8.4 移除 `expire_logs_days`，用 `binlog_expire_logs_seconds` |

::: info 版本核对说明
以上版本按 Debezium 官方发布公告、GitHub Releases（Canal / Maxwell）、Apache Flink 官网下载页与 endoflife.date 核对（2026-10 口径）。Debezium 每季度一个 minor，仅最近几个 minor 收补丁；Canal 的 1.1.8 是 2025 年初以来唯一正式版，选型时按「维护活跃度」打折看待。
:::

## 学习路径

1. **先读 [概述](./Overview/index.md)**：确认你真的需要 CDC——很多场景定时任务就够，这比学会工具更重要。
2. **读 [binlog 原理](./Binlog/index.md)**：位点与 ROW 事件是后面所有工具的公共地基，绕不开。
3. **选一条路线精读**：下游有 Kafka 选 [Debezium](./Debezium/index.md)；要整库同步选 [Flink CDC](./FlinkCDC/index.md)；国内团队偏好白屏运维选 [Canal](./Canal/index.md)。
4. **精读 [一致性保障](./Consistency/index.md)**：顺序、幂等、对账，这三件事决定管道可不可信。
5. **走一遍 [实战](./Practice/index.md)**，再对照项目侧的 [搜索章节](/project/Complete/BlogPlatform/Search/index.md) 看「什么时候值得升级到独立检索库」。

::: tip 相关专题
[数仓建模](../DataWarehouse/index.md)：**分工是**——本专题讲**数据怎么搬**（binlog 解析、快照+增量、幂等与顺序、断点续传）；该专题讲数据搬来之后**怎么组织**（落到 ODS 还是 DWD、以什么粒度沉淀、历史变化用 SCD2 还是就地覆盖）。一条完整的数仓链路是「CDC 搬运 → 分层加工 → 质量校验 → 对外服务」。
:::

## 与「批量数据交换工程」的分工（第 208 天补充）

本专题讲**持续同步**：从数据库日志里抽变更、按位点推进、保证最终一致。[批量数据交换工程](../../Backend/BulkDataExchange/index.md) 讲**人工触发的一次性文件交换**：一个 CSV 传上来，校验、入账、出回执。

| 维度 | CDC（本专题） | 文件交换（专题） |
| 触发 | 数据库日志，持续 | 人点「上传」，一次性 |
| 一致性基准 | 位点（LSN / binlog position） | 快照时点（`snapshot_ts`） |
| 失败处理 | 断点续传、重放 | 回执 + 差异重跑 |
| 幂等键 | 变更事件 ID | 批次号 + 业务唯一键 |

::: danger 一个不能混用的口径
**不要把 CDC 位点当成文件导出的「快照时点」**。位点表达的是「日志读到哪」，它对应的是**一个不确定的事务边界**；而文件导出需要一个**确定的时刻**（`snapshot_ts`），否则你在导出中途读到的数据既不属于位点之前，也不属于位点之后。两者的表现形式一样（都能回答「这条数据是什么时候的」），但一个能用来对账，另一个不能。
:::

## 与「主数据与数据治理工程」专题的分工（第 262 天补充）

| 本页回答 | [主数据与数据治理工程](../../Backend/MasterDataHub/index.md)回答 | 边界 |
| 数据库日志里的变更怎么被捕获、怎么解析 binlog/WAL | 捕获之后的事件契约、幂等投递、回执与收敛 | 捕获层产出事件；本专题从事件之后接手 |

::: danger 一页一坑：tombstone 事件被 CDC 过滤掉
CDC 管道常把删除转成一条空 payload 或直接丢掉，下游收不到墓碑，第二天源系统的旧数据补发就会把实体「复活」。本专题实测 113 个 tombstone 里 43 个下游仍显示存活（4.76%）。修法：删除必须显式成 `kind='DELETE'` 事件，且走完整回执链路。
:::
## 与「离线批次与补数工程」专题的分工（第 267 天补充）

CDC 与批次是两条并行的路，本册讲「怎么把变更搬过来」，批次册讲「按天切的这一份怎么算写完」。

| 维度 | 本册（CDC） | 批次册 |
| 时间观 | 连续的事件流，靠位点/水位推进 | **离散的天**，靠 `data_date` 切分 |
| 重复 | 位点回退导致重放，靠幂等键去重 | 重跑同一分区，靠覆盖写 |
| 完整性 | 「变更有没有漏」看日志连续性 | 「这一天的数据全不全」看四条判据 |
| 迟到 | 事件时间 vs 处理时间 | 23:00 切点导致 4.20% 的行落到次日文件 |

**只在本页成立的坑**：以为「上了 CDC 就不需要批次对账」。CDC 保证的是「每条变更至少被搬一次」，不保证「某一天的聚合值等于源侧当天的聚合值」——增量视图没有「一天结束」这个时刻，`SUM` 永远在变。凡是需要「昨天的数」的场景，仍要有一个批次快照来定版，见[重跑与对账](../../Backend/BatchPipeline/Reconcile/index.md)。

## 参考资料

- Debezium 官方文档：https://debezium.io/documentation/
- Debezium 发布总览：https://www.debezium.io/releases
- Canal 仓库与 Wiki：https://github.com/alibaba/canal
- Maxwell 官网：https://maxwells-daemon.io/
- Flink CDC 文档：https://nightlies.apache.org/flink/flink-cdc-docs-stable/
- Flink CDC 3.6.0 发布公告：https://flink.apache.org/news/2026/03/30/release-cdc-3.6.0.html
- MySQL 8.4 Reference Manual · Replication：https://dev.mysql.com/doc/refman/8.4/en/replication.html
