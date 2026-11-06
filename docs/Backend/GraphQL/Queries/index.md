# Query：查询语法、变量与片段

Query 是 GraphQL 的只读操作。本页覆盖查询语法的五个构件——字段、参数、变量、别名、片段——以及它们在生产代码里的组合纪律。

::: tip 一句话理解
Query 的语法只有一个心智模型：**照着 Schema 写一棵树，响应就是这棵树**；变量、别名、片段都是让这棵树可复用、可组织的手段。
:::

## 核心构件

```graphql [order-query.graphql]
# 片段：可复用的字段集合
fragment OrderBrief on Order {
  id
  orderNo
  status
}

query GetOrders($buyerId: ID!, $first: Int = 20, $withBuyer: Boolean!) {
  orders(buyerId: $buyerId, first: $first) {
    edges {
      node {
        ...OrderBrief
        buyer @include(if: $withBuyer) {
          id
          name
        }
      }
    }
    pageInfo {
      hasNextPage
      endCursor
    }
  }
}
```

| 构件 | 语法 | 用途 | 常见误用 |
| --- | --- | --- | --- |
| 字段 | `orderNo` | 最小选择单元 | 贪婪取全量字段 |
| 参数 | `orders(first: 20)` | 每个字段可带参数 | 把过滤条件堆在顶层 |
| 变量 | `$buyerId: ID!` | 请求与查询解耦 | 字符串拼接进查询（禁） |
| 别名 | `paid: orders(status: PAID)` | 同一字段取多份 | 滥用别名绕过字段级限流 |
| 片段 | `...OrderBrief` | 复用字段集合 + 类型分流 | 嵌套过深、巨型片段 |
| 指令 | `@include(if:)` `@skip(if:)` | 运行时字段开关 | 用指令做业务权限（应服务端管） |

## 原理与机制：一次查询的执行序

1. **解析**：查询文本 → AST；语法错误此步返回。
2. **校验**：对照 Schema 检查字段存在性、变量类型、片段环（片段不能引用自身）。
3. **执行**：从根 `Query` Resolver 开始，**逐字段**调用 Resolver；同层字段默认**并行**执行，嵌套字段按树递归（这是 N+1 的根源，见 [性能页](../Performance/index.md)）。
4. **响应组装**：成功字段进 `data`，失败字段进 `errors` 并在 `data` 中留 `null`——**部分成功是常态**，客户端必须按「`data` 可能为部分形状」编码。

```json [响应示例：部分成功]
{
  "data": {
    "orders": { "edges": [ { "node": { "id": "1", "buyer": null } } ] }
  },
  "errors": [
    {
      "path": ["orders", "edges", 0, "node", "buyer"],
      "message": "buyer service timeout",
      "extensions": { "code": "UPSTREAM_TIMEOUT" }
    }
  ]
}
```

::: danger 三个高频查询错误
1. **变量用字符串拼接**：`"{ order(id: \\"" + id + "\\") }"` 是注入与缓存失效的双重根源。变量必须独立传输（`{"query": ..., "variables": {...}}`）。
2. **忽略 `errors` 只读 `data`**：`data.orders` 为 `null` 时解构直接崩。客户端约定：先判 `errors`，再判 `data`。
3. **无操作名的匿名查询上线**：`query { ... }` 无法在监控里定位。生产查询**必须带操作名**，且配合持久化查询（见 [安全页](../Security/index.md)）。
:::

## 最佳实践

1. 查询文件进版本库（`.graphql` 文件与代码同仓），配合代码生成（客户端类型从查询生成，而不是从 Schema 全量生成）。
2. 列表默认游标分页：`first/after` + `pageInfo`，服务端对 `first` 设上限（如 100）。
3. 监控按操作名聚合 P95 与错误率；无操作名的请求单独计数并告警。

## 验证方式

```shell
curl -s -X POST http://localhost:8080/graphql \
  -H 'Content-Type: application/json' \
  -d '{
    "query": "query GetOrder($id: ID!) { order(id: $id) { id orderNo status } }",
    "variables": { "id": "42" }
  }'
# 预期（HTTP 200，形状与查询逐字段一致）：
# {"data":{"order":{"id":"42","orderNo":"SO-2026-0042","status":"PAID"}}}
```

## 判据

| 编号 | 判据 | 看什么 | 判成什么 |
| --- | --- | --- | --- |
| `GQQ-A` | 变量传输独立 | 是否出现查询字符串拼接 | 命中 → 改 `variables` 传输 |
| `GQQ-B` | 生产查询带操作名 | 监控中 anonymous 查询占比 | >0 → 客户端补名并告警 |
| `GQQ-C` | 错误分支可编程 | 客户端是否处理 `errors` 与部分 `data` | 只读 `data` → 补错误约定 |
| `GQQ-D` | 分页走游标 | 是否出现 `offset` 语义的列表 | 命中 → 改 Relay 连接 |
| `GQQ-E` | 片段有边界 | 片段是否跨页巨型复用 | 嵌套过深 → 拆分 |
| `GQQ-F` | 指令不做权限 | 权限是否只由服务端字段级鉴权决定 | 用 `@skip` 藏字段 → 服务端管 |
| `GQQ-G` | `first` 有服务端上限 | 列表字段是否限制单页规模 | 无上限 → 设默认与最大值 |
| `GQQ-H` | 查询文件入库 | `.graphql` 是否与代码同仓评审 | 无版本管理 → 入库 |

## 参考资料

- [规范：查询语言](https://spec.graphql.org/October2021/#sec-Language)
- [规范：Errors 章节（部分成功语义）](https://spec.graphql.org/October2021/#sec-Errors)
- [Apollo：Queries 指南](https://www.apollographql.com/docs/react/data/queries)
