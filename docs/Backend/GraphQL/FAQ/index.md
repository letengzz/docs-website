# 常见问题与分诊

GraphQL 的故障有个共同点：**客户端看到的永远是一个 `200 OK` 加一个 `errors` 数组**。于是「接口挂了」「字段没了」「突然变慢」这三类抱怨，在监控上都表现为「成功率 100%」。本页把症状、根因段位与判据对齐，让排查从「读代码」变成「查一段」。

![GraphQL 故障分诊：症状在客户端，根因在别处](./assets/gql-faq.svg)

本页判据族 `GQF-A` ~ `GQF-H`，共 8 条。定义表在第六节。

## 一、十二行分诊表

| 症状（用户原话） | 大概率根因 | 先看什么 | 判据 |
| --- | --- | --- | --- |
| 「字段突然变 null」 | 可空性设计错误，或 Resolver 抛异常被吞 | `errors[].path` 是否指向该字段 | `GQF-A` |
| 「接口慢，但监控显示 200」 | N+1，响应时间藏在 `errors` 之外的正常路径 | SQL 日志条数 vs 请求数 | `GQF-B` |
| 「一次请求超时」 | 无分页 / 无复杂度闸门 | 请求体里的 `first` 值与嵌套深度 | `GQF-C` |
| 「手机号泄露了」 | 字段级授权缺失，`phoneRaw` 被前端取到 | 该字段是否在公共 Schema 里 | `GQF-D` |
| 「别人能查我们的 Schema」 | 生产环境内省未关 | `__schema` 是否可访问 | `GQF-E` |
| 「改 Schema 后老客户端崩了」 | 破坏性变更（删字段/改非空） | 版本窗口内是否双写 | `GQF-F` |
| 「Mutation 重复提交两次」 | 客户端重试 + 服务端无幂等键 | 请求是否带 `Idempotency-Key` | `GQF-G` |
| 「错误信息里带着 SQL」 | 异常未统一转换 | 响应体的 `extensions` 内容 | `GQF-H` |
| 「分页翻到第 3 页重复了数据」 | offset 分页在写入下漂移 | 是否用游标分页 | `GQF-C` |
| 「订阅断线后丢消息」 | WebSocket 未做重连与补偿拉取 | `graphql-transport-ws` 的 `complete` 语义 | `GQF-G` |
| 「同样的查询两次结果不同」 | DataLoader 缓存跨请求复用 | loader 是否 per-request | `GQF-B` |
| 「网关限流没生效」 | 按 URL 限流，而所有查询同一个 `/graphql` | 限流维度是否含查询成本 | `GQF-E` |

## 二、十二个高频问题

**1. `errors` 里有内容但 HTTP 是 200，怎么监控？**
按 `errors[].extensions.code` 分类计数，而不是看状态码。经验口径：`BAD_USER_INPUT` 属客户端错误（不告警）、`FORBIDDEN` 属攻击面（要告警）、其余 `INTERNAL` 类才进错误率。只看 200 的监控对 GraphQL 等于没有监控。

**2. 为什么「加了个字段」也能把线上搞挂？**
因为新字段若挂在列表类型下，会把原来 2 次查询变成 2+N 次。**Schema 变更的成本要看它落在哪一层**：根查询加字段几乎无成本，列表节点下加字段等于给每个元素加一次取数。

**3. 深度限制设多少合适？**
先看真实查询的深度分布，取 p99 再留 2 层余量（常见落在 8~12）。但**不要指望它防住宽查询**：3 个并列 `list(first:100)` 深度只有 3，却能展开 100 万个对象。

**4. 复杂度上限怎么定？**
用「单请求可接受的对象展开数」倒推，常见 5,000~20,000。关键是 `listFactor` 必须取运行时 `first` 的实际值——取常量则客户端改 `first` 就能绕过。

**5. DataLoader 为什么没生效？**
三个高频原因：① loader 被注册成单例（跨请求共享缓存，导致串数据）；② Resolver 在 `CompletableFuture` 外层就 `join()` 了（批次还没攒够就执行）；③ 批量查询里用了 `findById` 循环而不是 `findAllById`。

**6. `first` 有默认值，为什么还要校验上限？**
默认值只影响「不传」的情况，不限制「传很大」。没有上限时，一个 `first: 100000` 的请求能让单响应到 **10 MB** 量级，且它在 Schema 层完全合法。

**7. 内省关掉后，前端 codegen 怎么办？**
构建期从 CI 里的 dev 环境拉 Schema 生成类型，运行时不需要内省。这也是**唯一正确做法**：把 Schema 当构建产物，而不是运行时接口。

**8. 破坏性变更怎么不被骂？**
三步：① 新增字段先行、老字段标 `@deprecated(reason:)`；② 观察期看该字段的调用量降到 0；③ 再删。**不能只看「有没有人报错」**——客户端可能吞了 `errors` 继续跑。

**9. Mutation 的幂等键放哪？**
放在 HTTP 头（`Idempotency-Key`），不放 GraphQL 参数。原因：参数会进 Schema、进文档、被客户端随意改；而幂等是**传输层语义**，与业务字段无关。服务端以「用户 + key」为唯一约束落表。

**10. 为什么分页会重复数据？**
offset 分页在「翻页期间有新写入」时必然漂移。游标分页把 `(sort_key, id)` 编码进 cursor，翻页边界稳定——代价是不能跳页。

**11. 订阅（Subscription）掉线了怎么补？**
WebSocket 断线期间的事件不会重放。正确做法是：重连后按 `lastEventId` 拉一次增量查询（走普通 Query），再恢复订阅。**只做重连不做补偿**，等于每天随机丢几条通知。

**12. 网关按 IP 限流为什么不够？**
所有 GraphQL 请求都是 `POST /graphql`，URL 维度限流无法区分「查一个字段」与「展开一百万对象」。限流要么按**查询成本**，要么按**解析后的操作名**。

## 三、止血五步（顺序不能换）

1. **停损**：把出问题的字段或操作名在网关层拒绝（`operationName` 白名单/黑名单），先止血再定位。
2. **定性**：拉 10 条真实请求体，看 `first`、深度、`operationName` 三项——80% 的事故能在这三项上看出形状。
3. **告知**：给客户端一个明确的 `code`（如 `QUERY_TOO_COMPLEX`）与整改建议，不要只说「请求非法」。
4. **修复**：按根因段位改（N+1 改 loader、滥用加闸门、泄露改字段级授权），**一次只改一个**，否则读数无法归因。
5. **补账**：把这次事故的请求体做成回归用例，进负向用例集（见[实战](../Practice/index.md)第五节 N1~N8）。

::: danger 一个反直觉的顺序
**先限流，再优化**。很多团队的第一反应是「优化 N+1」，但 N+1 优化通常要改代码、发版、观察——几小时起步。而限流是配置项，几分钟生效。**在处理事故时，能立刻生效的手段优先于更正确的手段。**
:::

## 四、术语表

| 术语 | 含义 | 容易混淆的点 |
| --- | --- | --- |
| Resolver | 字段取数函数 | 不等于「接口」，一个请求会调很多个 |
| DataLoader | 批处理 + 请求内缓存 | 缓存必须 per-request，不能单例 |
| `listFactor` | 复杂度计算里的列表倍数 | 必须取实际 `first` 值 |
| 内省（Introspection） | `__schema` 查询能力 | 关掉它不影响正常查询 |
| 持久化查询 | 客户端只发 id 不发文本 | 省 98.5% 报文，但需要构建期发布 |
| 游标分页 | `(sort_key, id)` 编码进 cursor | 不能跳页，但边界稳定 |
| `extensions.code` | 错误分类码 | 是唯一可靠的监控维度 |

## 五、合规与安全自查八问

1. 生产环境的 `__schema` 是否已关闭？关闭是否在**服务端**而非网关字符串拦截？
2. 是否存在「取回来再脱敏」的字段（如 `phone`、`idCard`）？字段名里是否已体现脱敏状态？
3. 每个 Mutation 是否都要求幂等键，且唯一约束落在「用户 + key」上？
4. 复杂度与深度闸门是否在**执行前**生效？有没有办法通过别名或片段绕过？
5. 批量请求（一次发多个查询）是否也被同一套闸门约束？
6. 错误响应是否可能带出堆栈、SQL 或内部表名？
7. 字段级授权是否按角色判定，而不是「前端不显示就不返回」？
8. 审计日志是否记录了「谁在什么时候查了哪个对象的敏感字段」？

## 六、本页判据

| 判据 | 看什么现象 | 判成什么 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `GQF-A` | 每个 `errors[]` 都有 `code` 与 `path`，且 `path` 能定位到字段 | 故障可归因 | 统一异常解析器，补 `path` |
| `GQF-B` | SQL 条数 = 请求数 × 常数（不随列表长度增长） | N+1 已消除 | 检查 loader 生命周期与批量方法 |
| `GQF-C` | 无 `first` 被拒、超大 `first` 被拒、翻页不重复 | 分页与闸门双向有效 | 游标分页 + 上限校验 |
| `GQF-D` | 公共 Schema 里不存在未脱敏的 PII 字段 | 字段级最小暴露 | 拆 `phoneRaw` 并单独授权 |
| `GQF-E` | 生产 `__schema` 不可用；限流维度含查询成本 | 攻击面收敛 | 关内省、改限流维度 |
| `GQF-F` | 删字段前有 `@deprecated` 观察期与调用量读数 | 破坏性变更可控 | 补弃用流程与调用量看板 |
| `GQF-G` | Mutation 重放 10 次结果一致；订阅重连有补偿拉取 | 变更与订阅都幂等 | 加 `Idempotency-Key`、补增量拉取 |
| `GQF-H` | 错误响应体不含堆栈、SQL、表名 | 内部信息不外泄 | 收敛异常转换与文案 |

## 七、验证方式

```shell
# 1) 分诊第一步：把最近 10 条请求的「形状」打出来（from 网关访问日志）
awk '{print $7}' /var/log/nginx/access.log | tail -10 | head -3
```

预期输出：三行 `POST /graphql`。若看到 `GET /graphql?...`，说明有客户端在用 GET 传查询——这类请求更容易被 CDN 缓存，需要单独确认缓存键。

```shell
# 2) 自证「errors 才是监控维度」：一条故意越权的请求
curl -s -X POST http://localhost:8080/graphql -H 'Content-Type: application/json' \
  -H 'Authorization: Bearer invalid' \
  -d '{"query":"{ orders(first:1){ edges{ node{ id } } } }"}' \
  | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d.get("errors",[{}])[0].get("extensions",{}).get("code"))'
```

预期输出：`FORBIDDEN`。若输出 `None`，说明错误码没进 `extensions`，监控无法按类计数。

```shell
# 3) 自证「分页强制」：三条请求，前两条必须被拒
for q in '{ orders{ edges{ node{ id } } } }' \
         '{ orders(first:100000){ edges{ node{ id } } } }' \
         '{ orders(first:2){ edges{ node{ id } } } }'; do
  curl -s -X POST http://localhost:8080/graphql -H 'Content-Type: application/json' \
    -d "{\"query\":\"$q\"}" | grep -o 'BAD_USER_INPUT\|"data"' | head -1
done
```

预期输出：`BAD_USER_INPUT`、`BAD_USER_INPUT`、`"data"`。第三条若也被拒，说明上限校验写成了「必须等于默认值」而不是「不超过上限」。

```shell
# 4) 自证「内省已关」：生产 profile
curl -s -X POST http://localhost:8080/graphql -H 'Content-Type: application/json' \
  -d '{"query":"{ __schema{ types{ name } } }"}' | grep -c 'INTROSPECTION_DISABLED'
```

预期输出：`1`。输出 `0` 表示内省仍开着——这不算「漏洞」，但它是信息收集的第一步，应关。

## 八、参考资料

- GraphQL 规范《October 2021》第 7 节《Response》（`errors` 结构与 `path` 语义）：<https://spec.graphql.org/October2021/#sec-Response>
- GraphQL 文档《Authorization》（字段级鉴权与「授权在业务层」原则）：<https://graphql.org/learn/authorization/>
- OWASP《GraphQL Cheat Sheet》（内省、深度、批量攻击与限流建议）：<https://cheatsheetseries.owasp.org/cheatsheets/GraphQL_Cheat_Sheet.html>
- Apollo 文档《Pagination》（游标分页与 `PageInfo` 约定）：<https://www.apollographql.com/docs/react/pagination/overview/>
