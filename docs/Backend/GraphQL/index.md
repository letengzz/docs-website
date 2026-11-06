# GraphQL

<p style="text-align:center;"><img src="./assets/graphql-logo.png" style="zoom:75%;" alt="GraphQL Logo" /></p>

GraphQL 是一种**面向 API 的查询语言与运行时**：客户端用一份声明式的查询精确描述「要哪些字段」，服务端按 Schema 返回形状完全一致的数据。本专题面向要新建或改造 API 层的后端工程师，回答「什么时候该用 GraphQL、Schema 怎么设计、查询怎么变快、怎么不被查询打挂」。

::: tip 一句话理解
REST 把「数据长什么样」的决定权交给服务端，GraphQL 把**字段选择权**交给客户端——代价是服务端必须把「防滥用」做成系统能力，而不是靠约定。
:::

::: info 本专题与相邻专题的分工
- **REST 风格的接口设计与版本治理** → [契约演进与兼容](../ContractEvolution/index.md)（REST 接口的版本与兼容治理）：那里回答「REST 接口怎么设计、怎么演进」；本专题回答「查询侧聚合怎么做」。
- **网关层的路由、限流与认证** → [网关深入](../GatewayDeep/index.md)：GraphQL 通常作为 BFF 部署在网关之后，网关自身的职责不因 GraphQL 改变。
- **幂等与状态机** → [幂等与状态机工程](../IdempotencyStateMachine/index.md)：Mutation 的幂等设计大量复用那页的结论，本专题只讲 GraphQL 语义下的落地形态。
- **数据库查询优化** → [SQL 优化](../../DB/Relational/SQLOptimization/index.md)：DataLoader 解决的是「调用组织」问题，SQL 本身怎么快归那边。
- **前端状态与数据流** → [状态与数据流](../../Frontend/StateDataFlow/index.md)：客户端缓存怎么与 GraphQL 数据对齐，归前端专题。
:::

## 目录

- [总览：一种语言、三种操作与选型边界](Overview/index.md)
- [Schema：类型系统与 SDL](Schema/index.md)
- [Query：查询语法、变量与片段](Queries/index.md)
- [Mutation：变更、Payload 模式与幂等](Mutations/index.md)
- [性能：N+1、DataLoader 与复杂度控制](Performance/index.md)
- [安全：鉴权、深度限制与内省](Security/index.md)
- [实战：一套能跑起来的 GraphQL 服务](Practice/index.md)
- [常见问题与分诊](FAQ/index.md)

## 专题地图

![GraphQL 专题地图](./assets/gql-topic-map.svg)

## 判据纪律

本专题沿用全库写法：**每页 8 条，编号形如 `GQO-A`**，逐页前缀唯一，可被 `utils/audit` 下的判据类巡检机械核对。判据不是口号，每条都要能回答三个问题：**看什么现象、判成什么、不满足时改哪里**。

| 页 | 判据族 | 条数 | 这一族管什么 |
| --- | --- | --- | --- |
| 总览 | `GQO-A` ~ `GQO-H` | 8 | 选型边界与三种操作是否被正确使用 |
| Schema | `GQS-A` ~ `GQS-H` | 8 | 类型系统与演进兼容性 |
| Query | `GQQ-A` ~ `GQQ-H` | 8 | 查询语法、变量与片段 |
| Mutation | `GQM-A` ~ `GQM-H` | 8 | 变更语义、Payload 与幂等 |
| 性能 | `GQP-A` ~ `GQP-H` | 8 | N+1、缓存与复杂度 |
| 安全 | `GQX-A` ~ `GQX-H` | 8 | 鉴权、限流与攻击面 |
| 实战 | `GQC-A` ~ `GQC-H` | 8 | 端到端可跑与验证 |
| 常见问题 | `GQF-A` ~ `GQF-H` | 8 | 症状分诊与自查 |

合计 **8 族 64 条**。

## 事实与口径速览（2026-10 核对）

| 项 | 口径 | 说明 |
| --- | --- | --- |
| 规范版本 | GraphQL 规范 **2021 年 10 月版**为最新正式版 | 后续修订以 [spec.graphql.org](https://spec.graphql.org) 为准，引用时注明版本 |
| Java 运行时 | `graphql-java`（社区事实标准） | Spring Boot 3.4.x 通过 `spring-boot-starter-graphql` 默认管理 22.x 线；升级以 [Spring for GraphQL](https://docs.spring.io/spring-graphql/reference/) 文档为准 |
| 客户端协议 | HTTP POST（Query/Mutation）+ WebSocket（Subscription，`graphql-transport-ws` 协议） | 旧的 `graphql-ws` 子协议已弃用，新实现一律用 `graphql-transport-ws` |
| 工具链 | GraphiQL / Apollo Studio / voyager | GraphiQL 已随 `spring-boot-starter-graphql` 内建，路径默认 `/graphiql` |

## 参考资料

- [GraphQL 官方规范](https://spec.graphql.org)
- [Spring for GraphQL 官方文档](https://docs.spring.io/spring-graphql/reference/)
- [graphql-java 文档](https://www.graphql-java.com/documentation/)
- [GraphQL 官网 Best Practices](https://graphql.org/learn/best-practices/)
