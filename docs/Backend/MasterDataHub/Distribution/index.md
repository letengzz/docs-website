# 分发与幂等：一次变更扇出 N 份

主数据中心提交一次事务，下游要收 N 份。这一页讲扇出链路上的三件事：**发什么**（全量还是增量）、**凭什么去重**（`(event_id, sys)` 幂等键）、**谁拖慢了整批**（慢消费者）。

## 一、概念与三种投递语义

| 术语 | 英文 | 定义 |
| --- | --- | --- |
| 扇出 | Fan-out | 一条变更事件复制成 N 条投递行，N = 订阅该实体的下游数 |
| 变更数据捕获 | CDC | 从数据库日志捕获变更，是产生事件的一种方式（见 [DB/CDC](../../../DB/CDC/index.md)） |
| 至少一次 | At-least-once | 消息可能重复，但不会静默丢失；消费者必须幂等 |
| 幂等键 | Idempotency Key | `(event_id, sys)` 组成的业务唯一键，挡住重投 |
| 回声 | Echo / Write-back Loop | 下游回写被当成新变更再次广播，形成环路 |

![一次变更扇出到 8 个下游](../assets/mdh-distribution.svg)

**至少一次投递是默认前提**。指望通道「恰好一次」是主数据系统里最贵的一个假设：网络超时后生产者重发，消费者必然收到两次。所以幂等不是优化，是必须。

## 二、发什么：增量、全量快照、混合

| 形态 | 载荷 | 优点 | 致命坑 |
| --- | --- | --- | --- |
| 全量快照 | 整条黄金记录所有字段 | 下游实现简单，能自愈 | 事件体积大；按覆盖写库时会抹掉没带的字段 |
| 增量（只带变更字段） | `{changed_fields, payload}` | 体积小、语义清晰 | 下游若按全量覆盖写库，`NULL` 会抹掉其它字段 |
| 混合 | 增量 + 版本号 + 定期全量对账 | 兼顾效率与自愈 | 要维护两套消费逻辑 |

本机实测：只带变更字段的增量事件，若下游按全量覆盖写库，**过程累计 `50,061` 次字段被抹空**；改成按字段合并后该项为 **0**。注意这是「过程累计」，与终态错值字段数（`6,016` vs `3,294`）是两个不同的量——前者数每一次误写，后者数最后还有多少字段是错的。

```json [contracts/md-change-v1.json]
{
  "event_id": "EV-20261201-000001",
  "entity_id": "E001",
  "ver": 7,
  "origin_src": "CRM",
  "kind": "UPSERT",
  "changed_fields": ["phone"],
  "payload": { "phone": "13900000009" },
  "occurred_at": 1764547200,
  "schema_version": 1
}
```

`origin_src` 不是装饰：它是[回声抑制](../ChangePropagation/index.md)的唯一依据。没有它，下游回写产生的变更会被当成新事件再次广播，本机 `12,762` 次（`35.70%`）变更属于这一类，理论上会在源系统产生 `12,762 × 8` 条幽灵投递。

## 三、幂等键：把重复挡在库外

```sql [schema/delivery.sql]
CREATE TABLE md_delivery (
  event_id   TEXT NOT NULL REFERENCES md_event(event_id),
  sys        TEXT NOT NULL,
  arrived_at INTEGER,
  ack_state  TEXT NOT NULL DEFAULT 'PENDING'
             CHECK (ack_state IN ('PENDING','RECEIVED','APPLIED','FAILED')),
  applied_ver INTEGER,
  PRIMARY KEY (event_id, sys)
);

-- 消费端：重投时 INSERT 直接冲突，转成 REPLAY 而不是再写一次业务表
INSERT INTO md_delivery (event_id, sys, arrived_at, ack_state)
VALUES (:event_id, :sys, :now, 'RECEIVED')
ON CONFLICT(event_id, sys) DO NOTHING;
-- Python 侧：if cur.rowcount == 0: return Replay(event_id, sys)
```

```python [scripts/consumer.py]
"""至少一次投递下的幂等消费者骨架。"""
def on_message(msg, con):
    cur = con.cursor()
    cur.execute(
        "INSERT INTO md_delivery(event_id,sys,arrived_at,ack_state) "
        "VALUES (?,?,?,'RECEIVED') ON CONFLICT(event_id,sys) DO NOTHING",
        (msg["event_id"], msg["sys"], now()),
    )
    if cur.rowcount == 0:
        return "REPLAY"                 # 重复投递：直接回 ACK，不改业务表
    # 条件更新：旧版本后到时 rowcount=0，见版本页
    cur.execute(
        "UPDATE md_golden SET payload_json=?, ver=? "
        "WHERE entity_id=? AND ver < ?",
        (json.dumps(msg["payload"]), msg["ver"], msg["entity_id"], msg["ver"]),
    )
    if cur.rowcount == 0:
        return "REJECTED_OOO"
    cur.execute(
        "UPDATE md_delivery SET ack_state='APPLIED', applied_ver=? "
        "WHERE event_id=? AND sys=?", (msg["ver"], msg["event_id"], msg["sys"])
    )
    con.commit()
    return "APPLIED"
```

::: danger 四个分发实现里最常见的错
1. **幂等键用 `event_id` 单列**：两个下游共用一个状态行，A 处理完 B 就被判成重投。正确写法：`PRIMARY KEY (event_id, sys)`。
2. **先 `SELECT` 判存在再 `INSERT`**：并发下两个消费者同时查到「不存在」，都插入成功。正确写法：`INSERT ... ON CONFLICT DO NOTHING` + `rowcount`。
3. **重投时直接回 ACK 但不区分 `REPLAY`**：监控里看不出重投率，通道抖动被完全掩盖。正确写法：返回 `REPLAY` 并计数。
4. **事件不带 `origin_src`**：见第二节，回声无法抑制。正确写法：契约里 `origin_src` 必填，消费端遇到 `origin_src == 自己` 直接丢弃。
:::

## 四、慢消费者决定整批收敛

本机 8 个下游里，BI 与 Legacy 是批处理消费者，延迟 300~1800 秒；其余 6 个是秒级服务。收敛时长（最后一次变更到所有下游都落库）：

| 分位 | 读数 |
| --- | --- |
| P50 | `1365` s |
| P90 | `1738` s |
| P99 | `1810` s |
| 最大 | `1843` s |

**优化前 6 个下游不会让 P50 变好哪怕一秒**——收敛是 `MAX`，不是 `AVG`。要改善整批收敛，只有三条路：把批处理改成增量、给批处理下游单独设 SLA（不纳入「实时收敛」口径）、或按实体分级（只有需要实时一致的下游才算进收敛判据）。

## 五、综合案例：一次重投的完整路径

`EV-20261201-000001` 发给 WMS，网络超时后生产者重发一次。

| 时刻 | 动作 | 结果 |
| --- | --- | --- |
| T1 | 第一条到达，`INSERT` 成功，`rowcount=1` | 落库，回 `APPLIED` |
| T2 | 生产者超时（其实 T1 已成功） | 重发 |
| T3 | 第二条到达，`ON CONFLICT DO NOTHING`，`rowcount=0` | 返回 `REPLAY`，业务表不动 |

本机重投 `8,580` 行，占投递行的 **3.00%**。没有幂等键时，这 `8,580` 行会变成 `8,580` 次重复生效（落库从 `285,976` 行涨到 `285,976 + 8,580` 行）；有 `UNIQUE(event_id, sys)` 后，落库仍是 `285,976` 行。

::: tip 一条容易被忽略的判据
`REPLAY` 也要留一条记录（哪怕只是计数），否则「通道重投率」这个指标永远为 0。它是最便宜的通道健康度信号：重投率突然从 3% 涨到 15%，通常是下游处理变慢而不是网络坏了。
:::

## 六、本页判据族


本页判据族 `MGR-A` ~ `MGR-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `MGR-A` | 幂等键是 `(event_id, sys)` 复合主键 | DDL 的 `PRIMARY KEY` | 投递表 |
| `MGR-B` | 去重靠 `ON CONFLICT` 而非先查后插 | 代码里无 `SELECT` 判存在 | 消费端 |
| `MGR-C` | 重投返回 `REPLAY` 并计数 | 返回值枚举含 `REPLAY` | 消费端 |
| `MGR-D` | 事件必带 `origin_src` | 契约有该字段且非空 | 事件契约 |
| `MGR-E` | 增量事件显式列 `changed_fields` | 契约字段存在 | 事件契约 |
| `MGR-F` | 下游按字段合并而非全量覆盖 | 消费端用 `UPDATE ... SET col` 逐字段 | 消费端 |
| `MGR-G` | 收敛时长按 P50/P90/P99 报告 | 日报含三列 | 回执页 |
| `MGR-H` | 慢消费者单独设 SLA | 系统表标记消费者类型 | 系统注册表 |

## 七、验证方式

```shell
sqlite3 md.db < schema/delivery.sql

# 重投必须被唯一键挡住
sqlite3 md.db "INSERT INTO md_delivery VALUES ('EV1','ERP',0,'RECEIVED',1);"
sqlite3 md.db "INSERT INTO md_delivery VALUES ('EV1','ERP',0,'RECEIVED',1);"
# 期望第二条：UNIQUE constraint failed: md_delivery.event_id, md_delivery.sys

# 不同下游不算重投
sqlite3 md.db "INSERT INTO md_delivery VALUES ('EV1','CRM',0,'RECEIVED',1);"
# 期望：成功

python3 scripts/consumer.py
# 期望：首次返回 APPLIED，重放返回 REPLAY，乱序返回 REJECTED_OOO
```

## 参考资料

- Martin Kleppmann, *Designing Data-Intensive Applications*, Chapter 11「Stream Processing」：至少一次投递与幂等消费者。
- Apache Kafka 官方文档 *Exactly-once semantics* 与 *Idempotent producer*：通道侧幂等的边界（不替代消费端幂等）。
- ISO/IEC 9075:2023 (SQL:2023) `MERGE` / `ON CONFLICT` 语义：条件写入的标准依据。
- 与本页相邻：[回执与收敛](../AckReceipt/index.md)、[变更传播](../ChangePropagation/index.md)、[幂等状态机](../../IdempotencyStateMachine/IdempotencyKey/index.md)、[DB/CDC](../../../DB/CDC/index.md)。
