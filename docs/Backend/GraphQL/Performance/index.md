# 性能：N+1、DataLoader 与复杂度控制

GraphQL 的性能问题只有两类来源：**调用组织**（N+1）与**查询滥用**（无限深度/无限批量）。本页把两类问题的成因、判据与修复写透。

::: tip 一句话理解
N+1 不是 GraphQL 的 bug，是**逐字段执行模型的必然产物**——修复方式不是「改查询」，而是把「同层同源」的取数合并成批量。
:::

## N+1 的成因与形状

![N+1 与 DataLoader 批量对比](./assets/gql-nplus1.svg)

逐字段执行模型下，`orders { buyer { name } }` 会先调 `Query.orders`（1 次），再对**每个订单**调 `Order.buyer`（N 次）——每次一条 SQL，共 N+1 条。列表越大，数据库连接池越先崩（连接治理见 [连接池与连接治理../../../DB/ConnectionPool/index.md）。

## DataLoader：批量与缓存

DataLoader 的机制是「**收集 + 批量**」：同一次请求内，同源字段的取数先挂起，事件循环末尾合并成一次批量调用（`WHERE id IN (...)`），并按 key 缓存去重。

```java [Spring for GraphQL：批量装载器]
@Bean
BatchLoaderRegistry batchLoaderRegistry() {
    return new DefaultBatchLoaderRegistry()
        .forTypePair(Long.class, Buyer.class)
        .registerBatchLoader((ids, env) ->
            buyerRepository.findAllById(ids)); // 一条 IN 查询
}

// Order.buyer 的 Resolver：只声明「要什么」，不自己查库
@SchemaMapping(typeName = "Order", field = "buyer")
public CompletableFuture<Buyer> buyer(Order order,
        BatchLoaderRegistry registry, DataLoader<Long, Buyer> loader) {
    return loader.load(order.buyerId());   // 挂起，自动批量
}
```

::: danger 三个高频性能错误
1. **把客户端过滤器透传进 SQL**：`orders(filter: {...})` 的过滤器来自客户端，直接拼进 `WHERE` 既不能加索引缓存，也让攻击者免费做全表扫描。过滤集合必须白名单化（见 [安全页](../Security/index.md)）。
2. **Resolver 里做远程 HTTP**：N 个订单 × 每个一次下游调用 = N+1 的远程版。批量接口与 DataLoader 同样适用。
3. **只在压测里发现 N+1**：它不报错、只变慢。用执行期指标统计「单次请求触发的数据源调用次数」，超过阈值（如 20）告警。
:::

## 查询滥用的三道闸

| 闸门 | 防什么 | 建议默认 | 说明 |
| --- | --- | --- | --- |
| 深度限制 | 无限嵌套查询 | max depth 10 | 校验期拒绝，零执行成本 |
| 复杂度限制 | 宽度 × 深度的组合爆炸 | 每字段计权，上限 1000 | 计权按列表放大系数 |
| 单页上限 | `first: 100000` | 默认 20，最大 100 | 服务端钳制，不信任客户端 |

三道闸的配置属于 [安全页](../Security/index.md) 的攻击面治理，本页强调它的**性能**意义：闸门缺失时，一条恶意查询就能打满连接池——这比 N+1 更常见。

## 缓存与持久化查询

1. **服务端缓存**：按「操作指纹 + 变量」缓存 Resolver 结果时要小心——GraphQL 的字段级粒度让「整个响应缓存」几乎不可行；可缓存的单元是**叶子数据源**（DB 结果、下游响应）。
2. **持久化查询（APQ）**：客户端只发查询哈希，服务端按哈希取预注册的查询。省带宽、免解析，同时天然关闭任意查询面（见 [安全页](../Security/index.md)）。
3. **HTTP 缓存不可用**：单端点 POST 没有 URL 语义，CDN 缓存失效——这是选型时就该接受的代价（见 [总览](../Overview/index.md)）。

## 最佳实践

1. 上线前跑一次「执行计划审计」：对前 20 个高频操作统计数据源调用次数，N+1 清零或批量化。
2. 列表字段一律走游标分页 + 服务端上限；深度/复杂度闸门与 Schema 同步上线。
3. 监控三件套：单请求数据源调用次数、单请求执行时长 P95、被闸门拒绝的查询计数。

## 验证方式

```shell
# 用执行日志验证批量生效（Spring for GraphQL 开 DEBUG 后）：
curl -s -X POST http://localhost:8080/graphql \
  -H 'Content-Type: application/json' \
  -d '{"query":"{ orders(first: 10) { edges { node { buyer { name } } } } }"}' > /dev/null
# 预期日志：orders 查询 1 条 SQL + buyer 批量 1 条 IN SQL = 共 2 条
# 反例（未接 DataLoader）：11 条 SQL，逐单一条
```

## 判据

| 编号 | 判据 | 看什么 | 判成什么 |
| --- | --- | --- | --- |
| `GQP-A` | 同层同源取数批量化 | 高频操作的数据源调用次数 | 单请求 >20 次 → 接 DataLoader |
| `GQP-B` | 过滤器白名单化 | 客户端过滤器是否直进 SQL | 命中 → 白名单化 |
| `GQP-C` | 深度限制生效 | 深度 >10 的查询是否被拒 | 未拒 → 补校验规则 |
| `GQP-D` | 复杂度限制生效 | 组合爆炸查询是否被拒 | 未拒 → 补计权 |
| `GQP-E` | 单页规模钳制 | `first` 是否有服务端上限 | 无上限 → 设默认与最大 |
| `GQP-F` | 远程调用批量化 | 列表 Resolver 是否逐项调下游 | 命中 → 批量接口 |
| `GQP-G` | N+1 有运行期监控 | 单请求数据源调用数是否打点 | 无指标 → 接入并告警 |
| `GQP-H` | 持久化查询可选 | 高频操作是否支持 APQ | 公网场景未启用 → 评估启用 |

## 参考资料

- [graphql-java：Execution Strategies 与 DataLoader](https://www.graphql-java.com/documentation/execution/)
- [Spring for GraphQL：Batching](https://docs.spring.io/spring-graphql/reference/batching.html)
- [DataLoader（JavaScript 参考实现）](https://github.com/graphql/dataloader)
