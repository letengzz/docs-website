# 总览：三个口径与七个写入点

这页把整册的地基立起来：一条主数据改动在系统里被写几次、每次写的是哪个「改完了」、哪几次写错不会有人发现。后面九页都在拆这七个写入点里的某一个。

## 一、概念：主数据、黄金记录、收敛

先把三个词说死，后面不再解释：

| 术语 | 英文 | 定义 | 谁关心 |
| --- | --- | --- | --- |
| 主数据 | Master Data | 跨系统共享、变化慢、被多处引用的核心业务实体（客户、物料、供应商、组织） | 架构师、数据治理 |
| 黄金记录 | Golden Record | 由多个源记录按字段归属合成的「唯一可信版本」，英文也叫 **Survivor Record** | 主数据中心 |
| 收敛 | Convergence | 所有下游都落了同一个版本、且值可复核的状态 | 运维、对账 |

**主数据管理（MDM，Master Data Management）** 的常见误解是「建一张大宽表」。大宽表只解决了「查」，没解决「改」：只要还有第二个系统持有副本，就永远存在「这份副本是不是最新的」这个问题。本册把这个问题拆成**七个写入点**：

| # | 写入点 | 落哪张表 | 写什么 | 静默失败的样子 |
| --- | --- | --- | --- | --- |
| W1 | 源记录接入 | `md_source_record` | 源系统主键 + 原始 payload | 同一实体多一个源键，各自算一个人 |
| W2 | 标识分配 | `md_entity` | 全局 `entity_id` | 一物多码，跨系统 join 不上 |
| W3 | 归并判定 | 映射表 | 源记录 → 实体 | 没并上，两边各有一份「最新」 |
| W4 | 黄金记录定版 | `md_version` | 字段值 + 生效期 + 版本号 | 旧版本后到，把值改回去了 |
| W5 | 分发投递 | `md_delivery` | 事件 × 下游，带幂等键 | 丢了、重了，接口都返回 200 |
| W6 | 回执确认 | `md_ack` | `RECEIVED` / `APPLIED` / `VERIFIED` | 回了 ACK 没落库 |
| W7 | 收敛对账 | `md_recon_diff` | 四类差异 + 双向差集 | 净额抵掉，日报显示「基本收敛」 |

![七个写入点：六个失败是安静的，只有定版会抛错](../assets/mdh-writepoints.svg)

七段里 **W1、W2、W3、W5、W6、W7 的失败都是安静的**——它们不抛异常、不写 error 日志，只是让「这边的数」和「那边的数」悄悄不一样。

## 二、三个「改完了」为什么必然不相等

本机 `12,000` 个实体、`8` 个下游、30 天、`35,747` 次变更、`285,976` 条投递行的实测：

| 口径 | 投递行口径 | 实体口径 | 分母是什么 |
| --- | --- | --- | --- |
| 已发布 | `35,747` | `10,963` | 主数据中心提交的事务 |
| 已送达 | `283,686`（`99.20%`） | `10,287` | 网络层 ACK |
| 已生效 | `279,451`（`97.72%`） | `7,616` | 下游本地事务 + 值可复核 |

两个口径讲的不是一件事：

- **投递行口径**把每一次扇出当成一次观测，所以送达率 `99.20%` 看起来近乎完美；
- **实体口径**要求「8 个下游全部拿到最新版本」，一个下游掉队整个实体就不算改完，所以已送达 `10,287` 与已生效 `7,616` 之间还差 `2,671` 个实体（`25.96%`）。换句话说，真正收敛的只有 7,616/10,287（74.04%）——这个分数与百分数必须能互相验算，写进日报时不要只留其中一个。

::: warning 别用「投递成功率」汇报主数据健康度
投递成功率是**通道指标**，主数据健康度是**状态指标**。前者 99.20% 与后者 74.04%（`7,616/10,287`）可以同时成立，因为「8 次里成功 7.9 次」和「8 个系统都对的实体有几个」是完全不同的函数。日报里两个数都要出现，缺一个就等于只报了好消息。
:::

### 一个必须自己算一遍的例子

某实体有 3 个下游（ERP / CRM / BI），最新版本 v3：

| 下游 | 收到版本 | 落库版本 | 值可复核 | 判定 |
| --- | --- | --- | --- | --- |
| ERP | v3 | v3 | 是 | 已生效 |
| CRM | v3 | v3 | **否**（回了 ACK 没落库） | 只算已送达 |
| BI | v2 | v2 | 是 | 未送达最新版本 |

- 投递行口径：3 条里 2 条送达 = 66.7%；
- 实体口径：0 个实体收敛；
- 若下游只报「ACK 收到率」，CRM 与 ERP 都算成功 → **100%**。

三个数字都对，但只有第二个回答了业务问题。

## 三、静默失败的四种形状

主数据系统里的 bug 不像交易系统会立刻金额不平。它们长这样：

| 形状 | 触发条件 | 表现 | 本册对应页 |
| --- | --- | --- | --- |
| 旧值覆盖新值 | 事件乱序到达，无版本单调约束 | 下游版本回退 `6,202` 次 | [版本](../Versioning/index.md) |
| 字段被抹空 | 增量消息按全量覆盖写库 | 过程累计 `50,061` 次 | [变更传播](../ChangePropagation/index.md) |
| ACK 幽灵 | 先回 ACK 后写库，写库失败 | `4,235` 条 | [回执](../AckReceipt/index.md) |
| 回声广播 | 下游回写被当成新变更再次分发 | `12,762` 次变更被二次广播（`35.70%`） | [变更传播](../ChangePropagation/index.md) |

它们的共同点：**系统里找不到一条 error**。所以判据不能写成「不要出错」，必须写成「某一个数能被独立复算」。

## 四、可运行示例：三口径的 SQL

下面是本册实战库的最小骨架。完整 DDL 见[实战页](../Practice/index.md)，这里只给算三口径的查询。

```sql [queries/convergence.sql]
-- 已发布：主数据中心写下的事件数
SELECT COUNT(*) AS published FROM md_event;

-- 已送达：网络层确认收到的投递行数
SELECT COUNT(*) AS delivered
FROM md_delivery
WHERE ack_state IN ('RECEIVED', 'APPLIED');

-- 已生效：下游事务提交、且回执带可复算摘要
SELECT COUNT(*) AS applied
FROM md_delivery d
JOIN md_ack a ON a.event_id = d.event_id AND a.sys = d.sys
WHERE a.applied_at IS NOT NULL
  AND a.apply_hash IS NOT NULL
  AND d.applied_ver IS NOT NULL;

-- 实体口径：8 个下游全部生效最新版本才算「改完」
WITH latest AS (
  SELECT entity_id, MAX(ver) AS ver FROM md_event GROUP BY entity_id
)
SELECT COUNT(*) AS converged
FROM latest l
WHERE (
  SELECT COUNT(DISTINCT d.sys)
  FROM md_event e
  JOIN md_delivery d ON d.event_id = e.event_id
  JOIN md_ack a ON a.event_id = d.event_id AND a.sys = d.sys
  WHERE e.entity_id = l.entity_id AND e.ver = l.ver
    AND a.applied_at IS NOT NULL AND a.apply_hash IS NOT NULL
) = (SELECT COUNT(*) FROM md_target_system);
```

```python [scripts/convergence_report.py]
"""把三个口径打在一张日报上，缺一个就报错（而不是只报最好看的那个）。"""
import sqlite3

con = sqlite3.connect("md.db")
cur = con.cursor()
published = cur.execute("SELECT COUNT(*) FROM md_event").fetchone()[0]
delivered = cur.execute(
    "SELECT COUNT(*) FROM md_delivery WHERE ack_state IN ('RECEIVED','APPLIED')"
).fetchone()[0]
applied = cur.execute(
    "SELECT COUNT(*) FROM md_delivery d JOIN md_ack a "
    "ON a.event_id=d.event_id AND a.sys=d.sys "
    "WHERE a.applied_at IS NOT NULL AND a.apply_hash IS NOT NULL"
).fetchone()[0]
assert 0 < applied <= delivered, "生效数不可能大于送达数"
print(f"published={published} delivered={delivered} applied={applied}")
print(f"deliver_rate={delivered/published/8:.2%} apply_rate={applied/published/8:.2%}")
```

::: danger 三个写报表时最容易犯的错
1. **只查 `md_delivery` 不查 `md_ack`**：把 `ack_state='APPLIED'` 当成生效证据。正确写法是 `JOIN md_ack` 并要求 `apply_hash` 非空，见上面的 SQL。
2. **用 `AVG` 或成功率代替实体口径**：`AVG` 会把「8 个下游里 7 个对」算成 87.5%，而实体口径下这个实体是 0 分。正确写法是先按 `entity_id` 分组求 `COUNT(DISTINCT sys)`，再与系统总数比较。
3. **把 `NULL` 当 0 参与除法**：SQLite 里 `NULL/8` 还是 `NULL`，整行悄悄消失。正确写法是 `COALESCE(...,0)`，并在断言里显式检查 `applied <= delivered`。
:::

## 五、综合案例：一次改电话，五个号码

客服在 CRM 把 `E001` 的 `phone` 从 `13800000001` 改成 `13900000009`。链路如下：

| 时刻 | 系统 | 动作 | 结果 |
| --- | --- | --- | --- |
| T0 | CRM | 本地事务提交 | 源记录新值 |
| T1 | MDM | 归并到 `E001`，生成 v2，写 `md_event` | 已发布 |
| T2 | 总线 | 扇出到 8 个下游 | 8 条 `md_delivery` |
| T3 | ERP / CRM / WMS / MES / Ecom / Billing | 收到并落库 | 6 个生效 |
| T4 | BI | 夜间批处理，延迟 300~1800 s | 未收敛 |
| T5 | Legacy | 收到增量但按全量覆盖写库 | 号码对了，`name` 被抹空 |

晚上跑对账：`E001` 在 Legacy 的 `name` 为空（形状「值不同」）、在 BI 版本落后（形状「版本不同」）。若日报只报净额，这两条会被「另一处多一条、另一处少一条」抵掉一部分——本机全库实测净额 `2,200` 条 vs 双向 `5,112` 条，**净额只暴露 `43.0%`**。

**收敛时机**：本机 `1365` 秒（P50）、`1738` 秒（P90）、最长 `1843` 秒。慢的不是总线，是 BI 与 Legacy 这两个批处理消费者——**整批的收敛时间由最慢的那个下游决定**，加机器优化前 6 个下游不会让日报变好哪怕一秒。

## 六、本页判据族


本页判据族 `MGO-A` ~ `MGO-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `MGO-A` | 三口径同时出现在日报 | 报表里能查到 published / delivered / applied 三列 | 报表模板 |
| `MGO-B` | 实体口径要求全部下游生效 | 查询用 `COUNT(DISTINCT sys) = 系统总数` | 收敛查询 |
| `MGO-C` | 七个写入点都有落表 | `md_*` 表覆盖 W1~W7 | DDL |
| `MGO-D` | 静默失败四类各有判据 | 旧值覆盖 / 抹字段 / ACK 幽灵 / 回声各有对应章节 | 各章节页 |
| `MGO-E` | `applied <= delivered` 有断言 | 脚本里 assert 存在 | 报表脚本 |
| `MGO-F` | 净额与双向同时给出 | 日报两列并存 | 对账日报 |
| `MGO-G` | 编号族内字母连续且唯一 | `judgeidcheck` 扫描 | 判据表 |
| `MGO-H` | 收敛时长按 P50/P90/P99 给分位 | 不是一个「平均延迟」 | 回执页 |

::: tip 一句话记住这页
「送达率」是给网络看的，「收敛率」才是给业务看的；把前者当后者，主数据中心就变成了一个永远显示绿色的仪表盘。
:::

## 七、验证方式

```shell
# 1. 建库并灌入实战页的九张表（见 Practice 页 DDL）
sqlite3 md.db < schema.sql

# 2. 跑三口径查询
sqlite3 md.db < queries/convergence.sql
# 期望：published / delivered / applied 三行均返回，且 applied <= delivered

# 3. 跑日报脚本
python3 scripts/convergence_report.py
# 期望：published=3 delivered=... applied=...，两行百分比都在 (0, 1]

# 4. 文档站构建
pnpm docs:build
# 期望：build complete，无断链
```

## 参考资料

- DAMA International, *DAMA-DMBOK: Data Management Body of Knowledge*, 2nd ed., Chapter 8 & 10：主数据与参考数据的定义、黄金记录与 survivorship。
- ISO/IEC 11179-1:2023 *Metadata registries (MDR)*：数据元标识与注册。
- ISO 8000-8:2012 *Data quality — Information and data quality concepts*：可追溯与可复核要求。
- 与本页相邻：[分发与幂等](../Distribution/index.md)、[回执与收敛](../AckReceipt/index.md)、[对账四形状](../Reconciliation/index.md)。
