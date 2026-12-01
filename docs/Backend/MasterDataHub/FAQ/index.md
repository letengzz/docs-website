# 常见问题与分诊

「数不对」是最没信息量的一句报障。这一页给一张从症状到段位的分诊表，并把「谁负责改」写清楚——主数据系统里最贵的往往不是修 bug，是三个团队都觉得该别人修。

![分诊：先定位段位，再查字段](../assets/mdh-faq.svg)

## 一、症状到段位的分诊表

| 症状 | 先查哪一段 | 一条判定命令 / 查询 | 最可能的根因 |
| --- | --- | --- | --- |
| 下游值还是旧的 | ⑥ 回执 / ⑦ 收敛 | `SELECT * FROM md_ack WHERE event_id=? AND apply_hash IS NULL` | ACK 幽灵 |
| 下游某字段空了 | ⑤ 分发 / ⑦ 传播 | 比对 `changed_fields` 与本地 `NULL` 字段 | 全量覆盖抹字段 |
| 值退回更早的版本 | ④ 版本 | `SELECT MAX(ver) FROM md_version WHERE entity_id=?` 与下游比 | 乱序回退 |
| 下游多了一条记录 | ⑤ 分发 | `SELECT COUNT(*) FROM md_delivery WHERE event_id=? AND sys=?` | 回声广播 / 重投 |
| 删了又出现 | ⑤ 传播 | `SELECT * FROM md_tombstone WHERE entity_id=?` | 墓碑未送达 |
| 日报说全绿、业务说不对 | ① 口径 | 三口径是否同时出数 | 用送达率冒充收敛率 |
| 净差很小但投诉很多 | ⑦ 对账 | 双向差集 vs 净额 | 正负抵消 |
| 系统迁移后差异暴增 | ② 标识 | 对账 SQL 的 `GROUP BY` 是不是 `src_key` | 按业务键对账 |

::: tip 一条分诊纪律
不要先查「谁改了字段」。字段是被某段链路写错的，先定位段位（七段里的哪一段），再查那一段的责任人。直接查字段会把「分发丢了」误判成「有人乱改数据」，两次排查都白做。
:::

## 二、十个常见问题

### Q1：主数据中心是不是应该做成唯一写入方？

不全是。**主数据中心是黄金记录的唯一写入方，不是所有业务字段的唯一来源**。`level` 由 CRM 与 BI 共同提供时，硬规定「只有 MDM 能写」会让业务系统绕过它另建一份影子表。正确做法是[字段级归属](../GoldenRecord/index.md)：谁产生这个值谁写，MDM 按规则合成。

### Q2：既然通道保证「恰好一次」，还需要幂等键吗？

需要。通道的「恰好一次」通常只覆盖「生产者 → broker」或单个事务，跨系统边界就会退化成至少一次。而且重投不只来自通道：运维手动重放、灾备切换、下游重启都会重发。判据里 `UNIQUE(event_id, sys)` 永远保留。

### Q3：用全量快照每天覆盖一遍，是不是就不用管增量了？

能自愈，但有三个代价：事件体积大（本机 `35,747` 次变更 × 8 下游，全量载荷会放大几十倍）、下游停机一天会错过整天变更、且「全量覆盖」正是抹字段事故的来源。推荐**增量 + 定期全量对账**，把全量当校验而不是当分发。

### Q4：下游回写要不要禁止？

不要一刀切，但要标记 `origin_src`。BI 的用户分层、风控的黑名单回写都有业务价值；环路出在「回写又被当成新变更广播」，不在回写本身。三重抑制见[变更传播页](../ChangePropagation/index.md)。

### Q5：收敛 P90 太长，加机器有用吗？

看长尾来自哪里。本机 P50 `1365` s、P90 `1738` s，长尾几乎全部来自 BI / Legacy 两个批处理消费者。给前面 6 个秒级下游扩容，P90 一秒都不会变。要改的是批处理窗口，或把它们从「实时收敛」口径里单列。

### Q6：对账多久跑一次？

增量 5~15 分钟、全量每日或每周。增量窗口必须 ≥ 收敛 P99（本机 `1810` s），否则会把「还在路上」判成「丢了」并补投，补投本身又制造「重」。

### Q7：为什么「净额」不能当收敛指标？

本机双向差集 `5,112` 条、净额 `2,200` 条，净额只暴露 `43.0%`。「这边多一条、那边少一条」在净额里互相抵消，但两处都要修。详见[对账页](../Reconciliation/index.md)。

### Q8：业务键变了要换 `entity_id` 吗？

不要。[标识建模页](../IdentityModeling/index.md)给了迁移脚本：新增源记录、旧的标 `SPLIT`、两条都指向同一个 `entity_id`。换 ID 等于让所有下游的历史引用全部失效。

### Q9：删除后源系统又补发了一条旧数据，怎么办？

不要自动恢复。把它送进「待人工确认」队列，由人判断是「业务恢复」还是「乱序补发」。自动放行的代价是实体复活——下游会给一个已注销的客户发货，而系统里找不到任何异常。

### Q10：这套东西和「数据中台 / 数据治理平台」什么关系？

数据治理定**规则**（什么字段、什么值域、什么质量标准），本册管**实例**（这一条改动有没有走到所有下游）。库里 [`DB/DataGovernance`](../../../DB/DataGovernance/index.md) 是前者，[`CustomerIdentity`](../../CustomerIdentity/index.md) 管归并判断，本册从判断之后接手。三者不是替代关系。

## 三、治理与责任：谁改哪一列

| 问题类型 | 责任人 | 落地位置 |
| --- | --- | --- |
| 字段该听谁的 | 数据管理员（Data Steward） | `md_field_owner` |
| 映射判错了 | 归并服务 + 人工复核队列 | `md_source_record.state` |
| 分发丢了 / 重了 | 平台（通道与幂等） | `md_delivery` / 消费端 |
| 回执幽灵 | 下游系统负责人 | `md_ack.apply_hash` |
| 收敛超时 | 下游 SLA owner | 系统注册表 + 日报 |
| 差异归因 | 对账脚本 + 运维 | `md_recon_diff.shape` |

**一条治理纪律**：`md_field_owner` 的变更必须走评审并留版本，不能由某个业务系统直接改库。本机 `1,227` 次（`18.24%`）`level` 字段冲突候选，其中相当一部分来自「谁都能写」而不是「规则没定清」。

## 四、易错点速查

::: danger 五个一句话坑
1. 用 `ack_state='APPLIED'` 当生效 → 应 `JOIN md_ack` 且 `apply_hash` 非空。
2. 用 `AVG` 报收敛 → 收敛是 `MAX`，要给 P50/P90/P99。
3. 用净额报差异 → 必须同时给双向差集与四形状分组。
4. 按 `src_key` 对账 → 主语永远是 `entity_id`。
5. 触发器里 `MAX(ver)` 不加 `COALESCE` → 第一条版本永不被检查。
:::

## 五、本页判据族


本页判据族 `MGQ-A` ~ `MGQ-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `MGQ-A` | 分诊表从症状到段位 | 本页第一节存在且每行一条判定查询 | 文档 |
| `MGQ-B` | 每个常见问题指向具体章节 | Q1~Q10 均有相对链接 | 文档 |
| `MGQ-C` | 治理责任按列落到表 | 第三节表格六行齐全 | 文档 / 归属表 |
| `MGQ-D` | 字段归属变更需评审留版本 | runbook 有该条 | 治理流程 |
| `MGQ-E` | 增量窗口 ≥ 收敛 P99 | 配置值可查 | 调度配置 |
| `MGQ-F` | 易错点给出正确写法 | `:::danger` 五条均含正例 | 文档 |
| `MGQ-G` | 不安排阶段总结类主题 | 轮换表与章节标题无该类条目 | DOCS_PLAN |
| `MGQ-H` | 相对链接全部可达 | `linkexistcheck` 本专题 E=0 | 全部页面 |

## 六、验证方式

```shell
# 1. 分诊表里的查询能跑通（以 ACK 幽灵为例）
sqlite3 md.db "SELECT event_id, sys FROM md_ack WHERE applied_at IS NOT NULL AND (apply_hash IS NULL OR apply_hash='');"
# 期望：0 行（有行就说明存在 ACK 幽灵，按 Q1 处理）

# 2. 全专题链接可达
python3 utils/audit/linkexistcheck.py --root docs/Backend/MasterDataHub
# 期望：E=0

# 3. 判据编号无重复
python3 utils/audit/judgeidcheck.py --root docs/Backend/MasterDataHub
# 期望：E=0

# 4. 每页有配图
python3 utils/audit/figurecovercheck.py --root docs/Backend/MasterDataHub
# 期望：W1=0（本专题 11 页每页都有图）

pnpm docs:build
# 期望：build complete
```

## 参考资料

- DAMA-DMBOK 2nd ed., Chapter 10 & 12：data steward 职责与数据质量问题分诊。
- ISO 8000-8:2012 *Data quality — Concepts*：质量维度与责任归属。
- 与本页相邻：[总览](../Overview/index.md)、[对账四形状](../Reconciliation/index.md)、[实战](../Practice/index.md)、[数据治理](../../../DB/DataGovernance/index.md)。
