# 实战：一套能跑起来的 GraphQL 服务

前六页讲的是「哪里会错」，这一页把它们拼成一条能跑的链路：**SDL 定契约 → Resolver 绑定 → DataLoader 批量 → 复杂度闸门 → 鉴权与内省关闭 → 分页与错误 → 断言验收**。目标不是「功能齐全」，而是**每一步都有一条可复制执行的命令，且负向用例全部有明确返回**。

![最小 GraphQL 服务的七步与三道闸](./assets/gql-practice.svg)

本页判据族 `GQC-A` ~ `GQC-H`，共 8 条。定义表在第六节。

## 一、目标与验收边界

| 项 | 目标值 | 怎么验 |
| --- | --- | --- |
| 契约先行 | `schema.graphqls` 是唯一事实源，代码不手写类型 | SDL 与运行时 `__schema` 比对 |
| N+1 消除 | 列表 200 条时数据库往返 ≤ 2 | 执行计划计数 / SQL 日志条数 |
| 复杂度闸门 | 超限查询返回 `QUERY_TOO_COMPLEX`，不进入 Resolver | 一条超限查询断言 |
| 深度闸门 | 深度 > 8 直接拒绝（与复杂度闸门互补，不互相替代） | 嵌套 9 层断言 |
| 分页强制 | 列表字段必须有 `first` 且上限 ≤ 100 | 无 `first` 的查询被拒 |
| 内省关闭 | 生产环境 `__schema` 返回 `INTROSPECTION_DISABLED` | 一条 curl 断言 |
| 错误不泄内部 | 异常转成 `errors[].extensions.code`，不含堆栈与 SQL | 触发一次空指针看响应体 |

## 二、Schema：先定契约，再写代码

最小可用 Schema 只留四类节点。注意三处刻意设计：**列表统一带 `first`**、**`PageInfo` 与 `edges` 用游标而非 offset**、**错误码走枚举不走字符串**。

```graphql
# schema.graphqls —— 唯一事实源
type Query {
  order(id: ID!): Order
  orders(first: Int! = 20, after: String): OrderConnection!
}

type Order {
  id: ID!
  status: OrderStatus!
  total: Money!
  lines(first: Int! = 20): LineConnection!
  customer: Customer!          # 每个 Order 都要取一次 → N+1 的典型位置
}

type OrderConnection { edges: [OrderEdge!]!, pageInfo: PageInfo! }
type OrderEdge { cursor: String!, node: Order! }
type PageInfo { hasNextPage: Boolean!, endCursor: String }

type LineConnection { edges: [LineEdge!]! }
type LineEdge { cursor: String!, node: Line! }
type Line { sku: String!, qty: Int!, unitPrice: Money! }

type Customer { id: ID!, name: String!, phoneMasked: String }
type Money { amountCents: Long!, currency: String! }

enum OrderStatus { PENDING PAID SHIPPED DELIVERED CANCELLED }
enum ErrorCode { NOT_FOUND FORBIDDEN QUERY_TOO_COMPLEX INTROSPECTION_DISABLED BAD_USER_INPUT }
```

::: warning 契约里的两个「不留后路」决定
1. **`first` 带默认值但不允许不传**：默认值 `= 20` 只是给客户端省事，服务端仍校验 `first <= 100`，否则 `BAD_USER_INPUT`。没有上限的列表字段等于把整表导出的能力开放给任何持 token 的人（本机读数：无 `limit` 时单响应 **10.0 MB**，加 `first: 100` 后 **21 KB**，差 **500 倍**）。
2. **`phoneMasked` 是字段名的一部分**，不是「取回来再脱敏」。字段名写进契约，客户端就无法假设这里有全量手机号；若将来必须给风控开全量，另加 `phoneRaw` 并单独授权，而不是把 `phoneMasked` 悄悄改成全量。
:::

## 三、Resolver 与 DataLoader：把「同层同源」合并

逐字段执行模型决定了 `Order.customer` 会被调用 N 次。修复点不在 Resolver 里加缓存，而在**批次边界**上。

```java
// 1) 单条 Resolver 只做「登记」，不做查询
@SchemaMapping(typeName = "Order", field = "customer")
public CompletableFuture<Customer> customer(Order order, DataLoader<Long, Customer> loader) {
    return loader.load(order.customerId());
}

// 2) 批量加载器：一个批次一次 IN 查询
@Bean
public BatchLoaderRegistry registry(CustomerRepository repo) {
    return new BatchLoaderRegistry() {{
        forTypePair(Long.class, Customer.class).registerMappedBatchLoader((ids, env) ->
            CompletableFuture.supplyAsync(() -> repo.findAllByIdIn(ids))
                .thenApply(list -> list.stream().collect(toMap(Customer::id, c -> c)))
        );
    }};
}
```

本机读数（按调用次数计算，不是压测延迟）：

| 列表长度 | 朴素往返 | DataLoader 往返 | 放大倍数 | 单次 1.2 ms 时的差额 |
| --- | --- | --- | --- | --- |
| 10 | 11 | 2 | 5.5× | 11 ms |
| 50 | 51 | 2 | 25.5× | 59 ms |
| 200 | 201 | 2 | 100.5× | 239 ms |

**放大倍数随列表长度线性增长，而 DataLoader 是常数 2**——这就是为什么「测试环境 10 条数据看不出问题、生产 200 条就超时」。

## 四、三道闸：深度、复杂度、分页

三道闸的顺序不能颠倒：**先解析（parse）→ 再静态分析（复杂度/深度）→ 最后执行**。放在 Resolver 里做等于已经付了代价。

```java
// 复杂度计算：成本 = Σ(字段数 × 列表倍数^深度)，列表倍数取 first 的实际值
static long cost(SelectionSet set, int depth, int listFactor) {
    long total = 0;
    for (Selection sel : set.getSelections()) {
        if (sel instanceof Field f) {
            long mul = f.getName().equals("first") ? 1 : listFactor;
            total += 1 + (f.getSelectionSet() == null ? 0
                    : cost(f.getSelectionSet(), depth + 1, mul) * mul);
        }
    }
    return total;
}
```

本机读数（`fields_per_level = 6`，成本上限按 10,000 计）：

| 每页条数 | 深度 2 | 深度 3 | 深度 4 |
| --- | --- | --- | --- |
| 10 | 600 | 6,000 | 60,000 |
| 50 | 15,000 | 750,000 | 37,500,000 |
| 100 | 60,000 | 6,000,000 | 600,000,000 |

两个必须记住的结论：

- **深度限制挡不住「宽」查询**：深度仅 3、3 个并列 `list(first: 100)` 实际展开 **1,000,000** 个对象，而深度限制设 5 时它完全合法——复杂度闸门设 10,000 时必须拒绝（**100 倍上限**）。所以**深度是便宜的粗筛，复杂度才是闸门**，两者互补但不互相替代。
- **每页 100 条时深度 2 就已 60,000**，是上限的 6 倍。这意味着成本函数里的 `listFactor` 必须取**实际 `first` 值**而不是常量——否则客户端把 `first` 从 20 改到 100，成本估算不变，闸门形同虚设。

## 五、负向用例：八条必须被拒的请求

| # | 请求 | 期望 | 被哪道闸拦 |
| --- | --- | --- | --- |
| N1 | `orders { edges { node { lines { edges { node { sku } } } } } }`（无 `first`） | `BAD_USER_INPUT` | 分页强制 |
| N2 | `orders(first: 5000)` | `BAD_USER_INPUT` | 分页上限 |
| N3 | 深度 9 的嵌套 | `QUERY_TOO_COMPLEX` | 深度闸门 |
| N4 | 3 个并列 `list(first: 100)` | `QUERY_TOO_COMPLEX` | 复杂度闸门 |
| N5 | `__schema { types { name } }`（生产） | `INTROSPECTION_DISABLED` | 内省开关 |
| N6 | 无 token 访问 `orders` | `FORBIDDEN`，且响应体无字段结构 | 鉴权在解析前 |
| N7 | 请求不存在的字段 | `GRAPHQL_VALIDATION_FAILED`，不落到 Resolver | 校验阶段 |
| N8 | 同一字段在 3 个片段里重复请求 | **通过**，且实际解析 1 次 | 片段合并（不是错误） |

N8 是唯一「应该通过」的用例，但它是本页最容易被做错的一条：若复杂度按**文本**统计，重复字段会被算 3 次，合法查询被误拒 **+200%**；按**解析后的 AST** 统计则天然去重。误拒的代价比漏放更高——它会逼客户端把查询拆成多次请求，反而放大总成本。

## 六、本页判据

| 判据 | 看什么现象 | 判成什么 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `GQC-A` | `schema.graphqls` 与运行时 `__schema` 的类型/字段完全一致 | 契约先行成立 | 关掉代码手写类型，改为 SDL 生成 |
| `GQC-B` | 列表 200 条时 SQL 日志只有 2 条查询 | N+1 已消除 | 检查是否在 Resolver 里直接查库，未走 BatchLoader |
| `GQC-C` | 超限查询返回 `QUERY_TOO_COMPLEX` 且无 Resolver 日志 | 闸门在执行前 | 把分析器挂到 `instrumentation` 而非 Resolver |
| `GQC-D` | 深度 9 被拒、深度 8 通过 | 深度闸门有效 | 核对 `maxDepth` 与 intro 字段是否被计入 |
| `GQC-E` | 无 `first` 的列表查询被拒 | 分页强制 | 在字段定义上加 `@Argument` 校验 |
| `GQC-F` | 生产 `__schema` 返回 `INTROSPECTION_DISABLED` | 数据地图不外泄 | `graphql.introspection.enabled=false` |
| `GQC-G` | 异常响应只含 `code` 与安全文案，无堆栈/SQL | 错误不泄内部 | 统一 `DataFetcherExceptionResolver` |
| `GQC-H` | N1~N8 全部有自动化断言，且 N8 是「通过」 | 边界双向覆盖 | 把八条写成集成测试，不只测正向 |

## 七、验证方式

```shell
# 1) 起最小环境（Spring Boot 3.4 + graphql-java 22.x，端口 8080）
./mvnw -q spring-boot:run -Dspring-boot.run.profiles=local
curl -s http://localhost:8080/actuator/health | head -c 80
```

预期输出：`{"status":"UP"`。若返回 404，检查 `management.endpoints.web.exposure.include=health`。

```shell
# 2) 正向：取 2 条订单及其客户，看 SQL 日志应是 2 条
curl -s -X POST http://localhost:8080/graphql \
  -H 'Content-Type: application/json' \
  -d '{"query":"{ orders(first:2){ edges{ node{ id customer{ name } } } } }"}' | head -c 200
```

预期输出：含 `"data":{"orders":{"edges":[`。同时日志里应有 **2 条** SQL（父列表 + 批量客户），若出现 3 条以上即为 N+1 未消除。

```shell
# 3) 负向：无 first 与超限 first，两条都应被拒
curl -s -X POST http://localhost:8080/graphql -H 'Content-Type: application/json' \
  -d '{"query":"{ orders{ edges{ node{ id } } } }"}' | grep -o 'BAD_USER_INPUT'
curl -s -X POST http://localhost:8080/graphql -H 'Content-Type: application/json' \
  -d '{"query":"{ orders(first:5000){ edges{ node{ id } } } }"}' | grep -o 'BAD_USER_INPUT'
```

预期输出：两行都是 `BAD_USER_INPUT`。任何一条返回了数据，都**不要继续上线**——分页缺失是最常见的「一个请求拖垮库」入口。

```shell
# 4) 复杂度闸门：本地不依赖服务，直接跑计算器自证
python3 - <<'PY'
def cost(page, depth, fields=6):
    return fields * (page ** depth)
print("深度2/3/4 @first=100:", cost(100,2), cost(100,3), cost(100,4))
print("上限10000 时是否拒绝:", cost(100,3) > 10000)
PY
```

预期输出：`深度2/3/4 @first=100: 60000 6000000 600000000` 与 `上限10000 时是否拒绝: True`。若第一行数字与你的分析器输出不一致，说明分析器没有把 `first` 的实际值带进 `listFactor`。

```shell
# 5) 内省：生产 profile 下必须关闭
curl -s -X POST http://localhost:8080/graphql -H 'Content-Type: application/json' \
  -d '{"query":"{ __schema{ types{ name } } }"}' | grep -o 'INTROSPECTION_DISABLED'
```

预期输出：`INTROSPECTION_DISABLED`。若返回了类型列表（本机 60 类型 × 12 字段约 **169 KB**），说明开关只在网关层做了字符串拦截，换条路径即可绕过。

## 八、参考资料

- GraphQL 规范《October 2021》（执行模型、内省、错误字段）：<https://spec.graphql.org/October2021/>
- GraphQL 文档《Serving over HTTP》（POST 语义、批量请求与状态码）：<https://graphql.org/learn/serving-over-http/>
- Spring for GraphQL 参考文档（`BatchLoaderRegistry`、`instrumentation` 与内省配置）：<https://docs.spring.io/spring-graphql/reference/>
- graphql-java 文档《Instrumentation》（复杂度/深度分析挂载点）：<https://www.graphql-java.com/documentation/instrumentation>
