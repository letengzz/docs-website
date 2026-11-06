# 总览：一种语言、三种操作与选型边界

GraphQL 把 API 的「读、写、订阅」收敛成三种操作——**Query（查）、Mutation（改）、Subscription（订阅）**——并用一份 Schema 描述全部能力。本页回答：它与 REST 的本质差异在哪、什么场景值得引入、什么场景不该引入。

::: tip 一句话理解
GraphQL 不是「更好的 REST」，而是**把响应形状的决定权从服务端移到客户端**的契约：客户端少拉了数据，服务端就得多防着点。
:::

## 核心概念

| 概念 | 英文 | 定义 | 在本专题的位置 |
| --- | --- | --- | --- |
| 查询 | Query | 只读操作，可嵌套取关联数据 | [Query 页](../Queries/index.md) |
| 变更 | Mutation | 写操作，**按序执行**、顶层并行 | [Mutation 页](../Mutations/index.md) |
| 订阅 | Subscription | 服务端向客户端推送事件流 | 与 [实时协作](../../RealtimeCollaboration/index.md) 配合 |
| 模式 | Schema | 类型系统的机器可读描述（SDL） | [Schema 页](../Schema/index.md) |
| 解析器 | Resolver | 每个字段取值的函数 | [性能页](../Performance/index.md) |
| 内省 | Introspection | 从 Schema 查询 Schema 自身 | [安全页](../Security/index.md) |

## 原理与机制：与 REST 的三层差异

![GraphQL 与 REST 的三层差异](./assets/gql-rest-diff.svg)

1. **响应形状**：REST 返回「资源代表形状」，GraphQL 返回「查询写下的形状」。少拉数据的收益，在移动端弱网场景最明显。
2. **请求次数**：REST 聚合一个页面常要多次往返（列表 + 详情 + 关联），GraphQL 一次查询带回整棵树。
3. **契约演进**：REST 靠版本号（`/v2/`），GraphQL 靠**只增不改**的 Schema 演进（废弃字段标 `@deprecated` 而非删除）。

::: warning 说明
GraphQL 只定义了**查询语言与执行模型**，没有规定传输层。Query/Mutation 通常走单个 HTTP POST 端点；Subscription 走 WebSocket。不要拿「REST 有 200/404 语义」直接套 GraphQL——**HTTP 200 里也可能带着 `errors`**，这是新手最常踩的认知差。
:::

## 选型边界

| 场景 | 适合 GraphQL | 适合 REST | 判据 |
| --- | --- | --- | --- |
| 多端（Web/App/小程序）聚合展示 | ✅ | — | 各端字段需求差异大，聚合收益高 |
| 强缓存、CDN 边缘分发 | — | ✅ | 单端点 POST 天然难做 URL 级缓存 |
| 文件上传/下载 | — | ✅ | 二进制流不是 GraphQL 的形状 |
| 内部服务间通信（gRPC 场景） | — | ✅ | 客户端是你自己，字段选择权没有价值 |
| 快速拼装多数据源 BFF | ✅ | — | Schema 聚合多个下游时特别省事 |

::: danger 三个最不该引入 GraphQL 的理由
1. **「前端嫌字段太多」但只有一种客户端**：字段裁剪的收益趋近于零，却引入整套执行模型与防护成本。先用 REST。
2. **「想省掉接口文档」**：Schema 不等于文档。没有 [性能](../Performance/index.md) 与 [安全](../Security/index.md) 两道闸门，Schema 反而放大事故半径。
3. **「把 GraphQL 当 ORM」**：Resolver 直接透传过滤器到 SQL 是最危险的设计——见 [性能页](../Performance/index.md) 的 N+1 与 [安全页](../Security/index.md) 的越权。
:::

## 最佳实践

1. GraphQL 部署为**面向前端的 BFF 层**，下游保持微服务各自的 REST/gRPC；不要让客户端直连领域服务再套一层 GraphQL。
2. Schema 命名与业务语言一致（参考 [领域驱动设计](../../DDD/index.md)），避免 `getStuff`、`data2` 这类无信息名称。
3. 引入前先定**防护三件套**：深度限制、复杂度限制、持久化查询（见 [安全页](../Security/index.md)）。
4. 监控按「操作名 + 字段路径」打点，而不是按 URL——GraphQL 只有一个 URL。

## 验证方式

```shell
# 起一个最小服务后（见实战页），用 curl 验证三种操作中的 Query：
curl -s -X POST http://localhost:8080/graphql \
  -H 'Content-Type: application/json' \
  -d '{"query":"{ __typename }"}'
# 预期输出（HTTP 200）：
# {"data":{"__typename":"Query"}}
```

## 判据

| 编号 | 判据 | 看什么 | 判成什么 |
| --- | --- | --- | --- |
| `GQO-A` | 三种操作边界清晰 | 只读逻辑写在 Mutation 或写逻辑写在 Query | 违反 → 改操作类型并回归调用方 |
| `GQO-B` | 单端点 POST 为默认形态 | Query/Mutation 是否都走 `/graphql` POST | 出现 GET 带复杂查询 → 收敛 |
| `GQO-C` | BFF 定位明确 | GraphQL 层是否只做聚合与裁剪 | 出现领域逻辑下沉到 Resolver → 迁回服务 |
| `GQO-D` | 选型有书面依据 | 引入决策是否对照本页边界表 | 无记录 → 补决策记录 |
| `GQO-E` | HTTP 语义认知一致 | 错误处理是否依赖 HTTP 状态码 | 依赖 4xx 判业务错 → 改 `errors` 结构 |
| `GQO-F` | 命名与业务语言一致 | Schema 字段是否出现 `data2`/`getStuff` | 命中 → 重命名并走废弃流程 |
| `GQO-G` | 防护三件套先于上线 | 深度/复杂度/持久化查询是否配置 | 缺任一 → 不得暴露公网 |
| `GQO-H` | 错误可分诊 | `errors[].extensions.code` 是否有约定码表 | 无码表 → 按 FAQ 页码表补齐 |

## 参考资料

- [GraphQL 官方 Learn 教程](https://graphql.org/learn/)
- [规范：Queries 与 Mutation 章节](https://spec.graphql.org/October2021/#sec-Language.Operations)
- [GraphQL 官网 Best Practices](https://graphql.org/learn/best-practices/)
