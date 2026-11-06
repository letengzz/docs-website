# Schema：类型系统与 SDL

Schema 是 GraphQL 服务端与所有客户端之间的**唯一契约**：校验、执行、文档、工具链全部从它推导。本页讲 SDL（Schema Definition Language，模式定义语言）的类型系统与「只增不改」的演进纪律。

::: tip 一句话理解
Schema 不是接口文档，是**类型化的执行说明书**——写错字段名在发请求前就会被校验拦下，而不是运行时 500。
:::

## 类型系统全景

![GraphQL 类型系统](./assets/gql-types.svg)

| 类型类别 | SDL 写法 | 说明 | 示例 |
| --- | --- | --- | --- |
| 标量 | `Int` `Float` `String` `Boolean` `ID` | 内建五种；业务标量可自定义 | `ID` 序列化后是字符串 |
| 对象 | `type Order { ... }` | 一组带 Resolver 的字段 | 查询的返回节点 |
| 输入对象 | `input CreateOrderInput { ... }` | **只用于参数**，字段不可再嵌输入对象 | Mutation 入参 |
| 枚举 | `enum OrderStatus { TODO DOING }` | 受限字符串集合 | 状态机外露 |
| 列表与非空 | `[Order!]!` | `!` 标非空；读法从右向左 | 「非空的、元素非空的订单列表」 |
| 接口 | `interface Node { id: ID! }` | 多个类型实现的公共字段集 | 联合查询按 `__typename` 分流 |
| 联合 | `union Result = Order \| Error` | 无公共字段的「或」关系 | 错误与数据混返 |
| 指令 | `directive @auth(role: String!)` | 给 Schema 附加行为标注 | 字段级鉴权 |

## 原理与机制：Schema 怎么被消费

1. **校验**：查询发到服务端后先解析成 AST，再对照 Schema 逐字段校验；`unknown field` 在这一步就返回，不会碰 Resolver。
2. **自省（Introspection）**：`__schema`、`__type` 是内建元字段，GraphiQL 的自动补全就是查它；生产环境是否关闭见 [安全页](../Security/index.md)。
3. **演进规则**：GraphQL 的兼容性靠**变更分类**——加字段/加类型是兼容的；删字段、改字段类型（非空化）、改参数语义都是**破坏性变更**。

```graphql [schema.graphql]
type Order {
  id: ID!
  orderNo: String!
  status: OrderStatus!
  buyer: Buyer!
  items: [OrderItem!]!
  createdAt: String!
  "重构期保留：v3.2 起改用 orderNo"
  legacyNo: String @deprecated(reason: "use orderNo")
}

enum OrderStatus { CREATED PAID SHIPPED DONE CANCELLED }

input CreateOrderInput {
  skuId: ID!
  quantity: Int!
}

type CreateOrderPayload {
  order: Order
  "业务失败时的结构化原因，成功时为 null"
  error: OrderError
}

union OrderError = OutOfStock | RiskRejected

type Query {
  order(id: ID!): Order
  orders(first: Int = 20, after: String): OrderConnection!
}

type Mutation {
  createOrder(input: CreateOrderInput!): CreateOrderPayload!
}
```

::: warning 说明
`input` 与 `type` **不能同名复用**：`CreateOrderInput` 与 `CreateOrderPayload` 是两个类型。查询侧用 `type`，参数侧用 `input`，这是规范硬约束不是风格。
:::

## 演进的四条纪律

1. **只增不改**：新字段新类型随便加；改语义一律加新字段、旧字段标 `@deprecated`。
2. **删除走两步**：标废弃 → 监控确认 0 引用 → 才允许物理删除（参考 [契约演进与兼容](../../ContractEvolution/index.md) 的闸门设计）。
3. **非空化是破坏性变更**：`String` → `String!` 会让老客户端在校验期直接报错；新增字段允许非空，存量字段非空化必须先评估所有查询。
4. **枚举值同样只增不改**：删枚举值等同于删字段。

::: danger 三个高频 Schema 错误
1. **把分页写成一刀切**：`orders(limit: Int)` 无法表达游标，大数据量直接拖库。统一用 Relay 游标规范（`first` + `after` + `pageInfo`）。
2. **错误用异常隐式表达**：`order(id): Order` 在「无权限」时返回什么？把业务失败建为 Payload + Error 联合类型（见 [Mutation 页](../Mutations/index.md)），错误才可被客户端编程处理。
3. **在 Schema 里暴露存储形状**：`order(user_id: ID)` 把数据库列名当 API——用业务名 `buyerId`，存储映射留在 Resolver。
:::

## 最佳实践

1. Schema-first：先写 SDL 评审，再生成/绑定 Resolver——Schema 是跨团队契约，评审要早于编码。
2. 全局对象标识（`Node` 接口 + 全局唯一 `ID`）让客户端缓存归一化成为可能。
3. 用 `schema.diff` 类工具把「破坏性变更检测」接进 CI，人工评审只看新增部分。

## 验证方式

```shell
# 用内省验证 Schema 已按预期加载（见实战页启动服务后）：
curl -s -X POST http://localhost:8080/graphql \
  -H 'Content-Type: application/json' \
  -d '{"query":"{ __type(name: \"OrderStatus\") { enumValues { name } } }"}' | head -c 300
# 预期：{"data":{"__type":{"enumValues":[{"name":"CREATED"},{"name":"PAID"},...]}}}
```

## 判据

| 编号 | 判据 | 看什么 | 判成什么 |
| --- | --- | --- | --- |
| `GQS-A` | Schema-first 流程成立 | SDL 是否先于 Resolver 评审 | 先码后改 Schema → 流程回退 |
| `GQS-B` | 破坏性变更有检测 | CI 是否跑 schema diff | 未接 → 接入后放行 |
| `GQS-C` | 分页统一游标规范 | 是否出现 `limit`/`offset` 直传 | 命中 → 改 Relay 连接 |
| `GQS-D` | 废弃字段有下线计划 | `@deprecated` 是否带 reason 与监控 | 无引用数据 → 不得删除 |
| `GQS-E` | 输入输出类型分离 | `input`/`type` 是否同名混用 | 命中 → 拆分类型 |
| `GQS-F` | 错误形状结构化 | 业务失败是否走 Payload/Error 联合 | 抛异常隐式表达 → 改 Payload |
| `GQS-G` | Schema 与存储解耦 | 字段名是否暴露表列名 | 命中 → 业务化重命名 |
| `GQS-H` | 非空标注准确 | 新增字段是否按真实可空性标 `!` | 滥用非空 → 按可空性修正 |

## 参考资料

- [规范：类型系统](https://spec.graphql.org/October2021/#sec-Type-System)
- [GraphQL 游标连接规范（Relay）](https://relay.dev/graphql/connections.htm)
- [graphql-java：Schema 定义](https://www.graphql-java.com/documentation/schema/)
