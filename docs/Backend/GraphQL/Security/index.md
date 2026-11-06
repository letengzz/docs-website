# 安全：鉴权、深度限制与内省

GraphQL 把整张 API 表面压到一个端点上，**攻击者用它的时间 = 你防它的时间**。本页把攻击面拆成「谁在查（鉴权）、查什么（字段级授权）、查多狠（资源限制）」三层。

::: tip 一句话理解
REST 的安全靠「每个端点一套检查」，GraphQL 的安全靠「**每个字段一套检查**」——端点只有一个，检查必须下沉到字段。
:::

## 攻击面总览

![GraphQL 攻击面与三道防线](./assets/gql-attack-surface.svg)

| 攻击面 | 攻击形态 | 防线 | 判据族 |
| --- | --- | --- | --- |
| 无鉴权内省 | 拿 `__schema` 拖出全量契约 | 生产关闭内省或加白名单 | `GQX-C` |
| 资源耗尽 | 深度/别名爆炸查询 | 深度、复杂度、超时 | `GQX-D` `GQX-E` |
| 越权读 | 换 ID 遍历他人数据 | 字段级授权 + 对象归属校验 | `GQX-B` |
| 越权写 | 重放写操作 | 幂等键 + 操作级权限 | `GQX-F` |
| 批量绕过 | 一个请求塞上千别名 | 别名/字段计数上限 | `GQX-E` |

## 鉴权：进端点与进字段

1. **端点层**：与 REST 相同——JWT/OAuth2 校验调用方身份（方案选型见 [认证与授权](../../Auth/index.md)），GraphQL 不改变这一层。
2. **字段层**：Query 里的关联字段是新的越权入口——`order { buyer { phone } }` 合法与否取决于**调用方对 buyer 的权限**，不是对 order 的权限。每个跨对象的关联字段都要有授权判定。
3. **授权放服务端**：客户端用 `@skip` 藏字段不是授权；服务端 Resolver 内的归属校验才是。

```graphql [字段级鉴权的三种落点]
# 1. 指令标注（声明式，适合粗粒度角色）
type Query {
  auditLog: [AuditEntry!]! @auth(role: "OPS_ADMIN")
}

# 2. Resolver 内校验（细粒度，适合资源归属）
# order.buyer 的 Resolver 内：
#   assert currentUser.canRead(order.buyerId)  // 归属校验

# 3. 类型级（整个类型只对特定角色可见）
# 配合内省关闭，Schema 本身不泄露敏感字段的存在
```

::: danger 四个高频安全错误
1. **「端点有 JWT 就安全了」**：JWT 只证明「是谁」，不证明「这个字段能看」。任何对象间跳转（`order → buyer → phone`）都要重新判定。
2. **生产环境开着内省**：攻击者一键拿到全量 Schema 与参数类型。生产关闭，或仅对内部网段/IP 开放。
3. **错误信息泄露内部结构**：`errors.message` 里带 SQL、类名、下游地址。统一映射成业务码表（见 [FAQ 页](../FAQ/index.md)），原文只进日志。
4. **不限流单端点**：网关按 URL 限流对 GraphQL 失效（只有一个 URL）。限流按「操作名 + 调用方」维度做（网关原理见 [网关深入](../../GatewayDeep/index.md)）。
:::

## 资源限制：把「查多狠」管起来

| 限制项 | 实现 | 缺失时的后果 |
| --- | --- | --- |
| 深度限制 | 校验期统计 AST 层数 | `a{b{c{...}}}` 嵌套打挂执行栈 |
| 复杂度限制 | 按字段计权（列表放大） | 宽度爆炸绕过深度限制 |
| 别名计数 | 同字段别名数量上限 | 千个别名 = 千次重复执行 |
| 执行超时 | Resolver 级超时预算 | 慢查询占用连接池 |
| 内省开关 | 生产关闭/白名单 | 契约全量泄露 |

五项全部是**校验期或调度期**成本，不影响正常请求的执行开销——上线前配齐，不存在「先上后补」的理由。

## 最佳实践

1. 默认拒绝：未显式标注可暴露的类型/字段不对外（schema 白名单构建）。
2. 持久化查询（APQ）在公网场景作为终极闸门：只执行预注册的查询，任意查询面归零。
3. 安全评审纳入 Schema 评审：新类型/字段 PR 必须回答「这个字段谁能看、列表上限多少」。

## 验证方式

```shell
# 1. 生产环境内省应被拒绝（或按策略仅限白名单）：
curl -s -X POST https://prod.example.com/graphql \
  -H 'Content-Type: application/json' \
  -d '{"query":"{ __schema { types { name } } }"}'
# 预期（已关闭内省）：{"errors":[{"message":"GraphQL introspection is disabled",...}]}

# 2. 深度限制生效（构造 12 层嵌套）：
curl -s -X POST http://localhost:8080/graphql \
  -H 'Content-Type: application/json' \
  -d '{"query":"query { a { b { c { d { e { f { g { h { i { j { k { l } } } } } } } } } } } }"}'
# 预期：errors 中出现 "Query has depth of 12, which exceeds the limit of 10"
```

## 判据

| 编号 | 判据 | 看什么 | 判成什么 |
| --- | --- | --- | --- |
| `GQX-A` | 字段级授权覆盖跨对象跳转 | `order → buyer` 类字段是否归属校验 | 缺校验 → 补授权判定 |
| `GQX-B` | 归属校验在服务端 | 是否依赖客户端隐藏字段 | 依赖 → 迁服务端 |
| `GQX-C` | 生产内省已治理 | 生产 `__schema` 是否可查 | 可查且未限白名单 → 关闭 |
| `GQX-D` | 深度与复杂度限制生效 | 超限查询是否被拒 | 未拒 → 配置校验规则 |
| `GQX-E` | 别名与批量有上限 | 单请求字段数是否受限 | 无限制 → 设上限 |
| `GQX-F` | 写操作有幂等与操作级权限 | Mutation 是否双重检查 | 缺幂等 → 回 [Mutation 页](../Mutations/index.md) |
| `GQX-G` | 错误不泄露内部结构 | `errors.message` 是否含 SQL/类名 | 命中 → 码表映射 |
| `GQX-H` | 限流按操作名维度 | 是否只按 URL 限流 | 只按 URL → 加操作名维度 |

## 参考资料

- [GraphQL 官网：Security](https://graphql.org/learn/security/)
- [graphql-java：深度与复杂度控制](https://www.graphql-java.com/documentation/preparing-queries/)
- [认证与授权](../../Auth/index.md)
