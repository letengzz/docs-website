# Mutation：变更、Payload 模式与幂等

Mutation 承载一切写操作。规范只保证两件事：**顶层 Mutation 字段串行执行**（防同一资源竞态）、**返回值必须能在一次往返里确认结果**。其余——幂等、错误结构、事务边界——全是工程纪律。

::: tip 一句话理解
Query 的成功标准是「形状对」，Mutation 的成功标准是「**状态机走对了、重放不坏事**」。
:::

## Payload 模式：变更的返回形状

![Mutation 执行与幂等流程](./assets/gql-mutation-flow.svg)

写操作不用「裸返回领域对象」，统一返回 **Payload**：业务结果 + 结构化错误。这样「无权限」「库存不足」这类业务失败可以**编程化处理**，而不是靠解析异常文案。

```graphql [mutation-schema.graphql]
input CreateOrderInput {
  idempotencyKey: ID!      # 客户端生成的幂等键
  skuId: ID!
  quantity: Int!
}

type CreateOrderPayload {
  order: Order             # 成功时的结果
  error: OrderError        # 失败时的结构化原因（联合类型）
}

union OrderError = OutOfStock | RiskRejected | DuplicateIdempotencyKey

type Mutation {
  createOrder(input: CreateOrderInput!): CreateOrderPayload!
}
```

```graphql [调用]
mutation Pay($orderId: ID!, $key: ID!) {
  payOrder(orderId: $orderId, idempotencyKey: $key) {
    order { id status }
    error { __typename ... on OutOfStock { remaining } }
  }
}
```

客户端用 `__typename` + 内联片段按错误类型分流——这是联合类型错误的核心用法。

## 幂等：Mutation 的第一道守卫

写操作必然被重放：用户双击、网络重试、队列补投。**幂等键是唯一可靠的防线**（原理详见 [幂等与状态机工程](../../IdempotencyStateMachine/index.md)），GraphQL 语义下的三条落地纪律：

1. **幂等键进输入**：`idempotencyKey: ID!` 由客户端生成（UUID），服务端按键去重，重复请求返回**首次结果**（`DuplicateIdempotencyKey` 或原 Payload，二选一并写入契约）。
2. **去重窗口要写进契约**：键保留多久（如 24 小时）、过期后重复提交的行为，必须让客户端可预期。
3. **状态机守卫在服务端**：`PAY → SHIPPED` 的非法跳转由状态机拒绝，幂等键只管「重放不重做」。

::: danger 三个高频 Mutation 错误
1. **在 Mutation 之间依赖执行顺序**：规范保证**顶层** Mutation 字段串行，但**不保证**「上一个字段的副作用对下一个立即可见」（缓存、异步落库）。两个有关联的写操作合并成一个 Mutation，或客户端显式等待。
2. **错误全靠抛异常**：`throw new RuntimeException("库存不足")` 让客户端只能匹配文案。业务失败一律进 `error` 联合；只有**系统故障**（DB 挂了）才值得抛成 `errors`。
3. **一个 Mutation 里塞多个领域动作**：`createOrderAndPayAndShip` 无法幂等、无法回滚、无法重放。一个 Mutation 对应**一个状态转移**。
:::

## 事务边界

1. Mutation 内的多个写操作**在一个本地事务**里完成；跨服务一致性走 outbox（见 [事件溯源与 CQRS](../../EventSourcing/index.md) 与 [分布式事务实践](../../Microservices/DistributedTransaction/index.md)）。
2. **不要在事务里做远程调用**：把「校验库存」与「扣减」拆开，远程校验前置，事务内只碰本地库。
3. Payload 的 `error` 分支返回时，**事务必须已回滚**——部分写入的「成功」是数据事故的起点。

## 最佳实践

1. Mutation 命名用动词短语：`createOrder`、`cancelOrder`；返回 Payload 名对应 `CreateOrderPayload`。
2. 输入统一收敛为 `XxxInput` 对象，为后续加字段留兼容空间（散参数加一个就是破坏性变更）。
3. 每个写路径记录审计字段（谁、何时、幂等键），审计怎么建归 [数据库权限模型与审计../../../DB/AccessControl/index.md。

## 验证方式

```shell
# 幂等验证：同一幂等键连发两次，两次结果一致且只创建一单
KEY="idem-$(date +%s)"
for i in 1 2; do
curl -s -X POST http://localhost:8080/graphql \
  -H 'Content-Type: application/json' \
  -d "{\"query\":\"mutation(\$i: CreateOrderInput!){ createOrder(input:\$i){ order { id } error { __typename } } }\",\"variables\":{\"i\":{\"idempotencyKey\":\"$KEY\",\"skuId\":\"1\",\"quantity\":1}}}"
done
# 预期：两次返回同一 order.id；第二次 error 为 null 或 DuplicateIdempotencyKey（按契约）
# 库中该幂等键只对应一条订单记录
```

## 判据

| 编号 | 判据 | 看什么 | 判成什么 |
| --- | --- | --- | --- |
| `GQM-A` | 写操作统一 Payload | Mutation 是否裸返回领域对象 | 命中 → 改 Payload 模式 |
| `GQM-B` | 业务失败结构化 | `error` 是否为联合类型且可分流 | 靠异常文案 → 改联合 |
| `GQM-C` | 幂等键必填 | 写入类 Mutation 是否有 `idempotencyKey` | 缺失 → 补键与去重表 |
| `GQM-D` | 重放返回首次结果 | 同键连发是否产生第二条记录 | 产生 → 查去重实现 |
| `GQM-E` | 单状态转移原则 | Mutation 是否聚合多个领域动作 | 命中 → 拆分 |
| `GQM-F` | 事务无远程调用 | 事务内是否有 HTTP/RPC | 命中 → 校验前置 |
| `GQM-G` | 错误分支已回滚 | 返回 `error` 时是否存在部分写入 | 存在 → 补事务边界 |
| `GQM-H` | 输入收敛为 Input 对象 | 是否出现散参数直传 | 命中 → 收敛 |

## 参考资料

- [规范：Mutations](https://spec.graphql.org/October2021/#sec-Mutation)
- [GraphQL 官网：Mutations 最佳实践](https://graphql.org/learn/queries/#mutations)
- [幂等与状态机工程](../../IdempotencyStateMachine/index.md)
