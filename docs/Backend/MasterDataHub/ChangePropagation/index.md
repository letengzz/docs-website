# 变更传播：部分更新、墓碑与回声

一条增量消息只带了 `phone`，下游却把 `name` 清空了；一条删除消息发出去，某个下游第二天又把这条记录「复活」了；BI 的回写被当成新变更再次广播，源系统收到自己的数据。这一页讲这三件事，它们都属于「改动发出去了，但语义没传到位」。

## 一、三类传播事故

| 事故 | 触发条件 | 本机读数 | 对应机制 |
| --- | --- | --- | --- |
| 字段被抹空 | 增量消息按全量覆盖写库 | 过程累计 `50,061` 次 | 按字段合并 |
| 删除复活 | tombstone 未送达 / 未落库，或后续 UPSERT 覆盖 | `113` 个 tombstone，`43` 个下游仍存活（`4.76%`） | 墓碑 + 状态机 |
| 回声广播 | 下游回写被当成新变更二次分发 | `12,762` 次变更（`35.70%`） | `origin_src` + 环路抑制 |

![部分更新：全量覆盖会抹掉没带的字段](../assets/mdh-propagation.svg)

## 二、部分更新：全量覆盖是错的

增量消息的契约是 `{changed_fields: ["phone"], payload: {phone: 新值}}`。下游两种写法：

```python [scripts/apply_change.py]
"""反例与正例：增量消息在下游的两种落地方式。"""
FIELDS = ["name", "phone", "addr", "tax_no", "level", "owner", "status", "credit"]

def apply_overlay(cur: dict, msg: dict) -> dict:
    # 反例：把「没带的字段」当成「没有这个字段」
    return {f: msg["payload"].get(f) for f in FIELDS}      # name/addr/... 全变 None

def apply_merge(cur: dict, msg: dict) -> dict:
    # 正例：只改 changed_fields 里列出的字段，其余原样保留
    out = dict(cur)
    for f in msg["changed_fields"]:
        out[f] = msg["payload"][f]
    return out

# 期望：apply_overlay 让 name 变成 None；apply_merge 的 name 保持原值
cur = {"name": "甲公司", "phone": "13800000001", "addr": "上海"}
msg = {"changed_fields": ["phone"], "payload": {"phone": "13900000009"}}
assert apply_overlay(cur, msg)["name"] is None
assert apply_merge(cur, msg)["name"] == "甲公司"
```

本机读数要分两个量看，不要混：

| 量 | 全量覆盖 | 按字段合并 | 说明 |
| --- | --- | --- | --- |
| 过程累计误写次数 | `50,061` | 0 | 每次覆盖事件都记一次 |
| 终态错值字段数 | `6,016` | `3,294` | 最后还有多少字段是错的（应写 `128,360` 个字段值） |

终态错值从 `6,016` 降到 `3,294`，**剩下的 `3,294` 不是合并算法能解决的**——它们来自乱序回退（`6,202` 次）与 ACK 幽灵（`4,235` 条）。这也是为什么「把消费端改对」之后对账仍然不会清零：三处缺陷要三处修。

## 三、删除传播：墓碑不是一条 `DELETE` 语句

**墓碑（Tombstone）** 是一条「这个实体已删除」的显式事件，它必须满足四条：

1. 删除事件本身带 `entity_id + ver + kind='DELETE'`；
2. 下游收到后**不删行**，而是把本地状态置 `DELETED`（保留可复核的历史）；
3. 主数据中心写 `md_tombstone`，记录已传播到哪些下游；
4. 删除之后的任何 UPSERT 都必须被拒绝（否则就是复活）。

```sql [schema/tombstone.sql]
CREATE TABLE md_tombstone (
  entity_id     TEXT NOT NULL REFERENCES md_entity(entity_id),
  deleted_at    INTEGER NOT NULL,
  propagated_to TEXT NOT NULL,
  PRIMARY KEY (entity_id, propagated_to)
);

-- 删除必须先有墓碑，否则触发器拒绝
CREATE TRIGGER trg_delete_requires_tombstone BEFORE UPDATE OF state ON md_entity
WHEN NEW.state = 'DELETED' AND OLD.state <> 'DELETED'
  AND NOT EXISTS (SELECT 1 FROM md_tombstone WHERE entity_id = NEW.entity_id)
BEGIN
  SELECT RAISE(ABORT, 'DELETE without tombstone');
END;

-- 下游：删除事件只改状态，不删行
UPDATE md_golden_local
SET state = 'DELETED', ver = :tombstone_ver
WHERE entity_id = :entity_id AND ver < :tombstone_ver;
-- rowcount=0 时记 REJECTED_STALE，不要当成成功
```

本机 `113` 个 tombstone 中，`43` 个下游仍显示存活（`4.76%`）。原因不是「删除逻辑写错」，而是这些投递**丢失或回执幽灵**——墓碑没有到达，或到了没落库。所以墓碑必须像普通变更一样走完整的回执与对账链路，不能因为「只是删除」就免除确认。

## 四、回声抑制：origin 是唯一可靠依据

下游（尤其 BI、CRM）常把加工结果回写主数据中心。若回写被当成新变更再次广播，就形成环路：`CRM 改 → MDM 分发 → BI 回写 → MDM 又当成新变更 → 分发给 CRM …`。本机 `12,762` 次变更（`35.70%`）属于此类，若无抑制，理论上会在源系统产生 `12,762 × 8` 条幽灵投递。

```python [scripts/echo_guard.py]
"""回写环路抑制：三种判据按可靠性排序。"""
def should_broadcast(msg: dict, local_sys: str) -> bool:
    # 1. origin 是自己：一定不广播（最可靠）
    if msg.get("origin_src") == local_sys:
        return False
    # 2. 事件已见过（幂等键）：不广播
    if seen_before(msg["event_id"]):
        return False
    # 3. hop_count 超阈值：兜底，防止多跳环路
    if msg.get("hop_count", 0) >= 2:
        return False
    return True
```

::: danger 三个传播实现的真坑
1. **用「字段缺失 = 字段为空」语义**：见第二节，正确写法是按 `changed_fields` 逐字段合并。
2. **删行代替置状态**：下游 `DELETE FROM ... WHERE entity_id=?`，历史与审计一起消失，且无法判断「从来没存在过」还是「删过了」。正确写法：置 `state='DELETED'` 并保留行。
3. **靠时间戳判断回声**：「回写时间比原变更晚就不算」——批处理回写可能晚一天，时钟也可能不同步。正确写法：`origin_src` + 幂等键，`hop_count` 只做兜底。
:::

::: tip 一个反直觉的取舍
「删除后禁止任何 UPSERT」会很痛：源系统经常在删除后又补发一条旧数据。但放开它的代价是**实体复活**，而复活在主数据域里几乎总是错的（下游会重新给一个已注销的客户发货）。正确做法不是放开，而是把补发归到「待人工确认」队列，由人判断这是「恢复」还是「乱序」。
:::

## 五、综合案例：一次改电话引发的连锁

`E001` 的 `phone` 变更发出后：

| 下游 | 写法 | 结果 | 对账形状 |
| --- | --- | --- | --- |
| ERP | 按字段合并 | 号码新、其它字段完好 | 一致 |
| Legacy | 全量覆盖 | 号码新、`name` 被抹空 | 值不同 |
| BI | 夜间批处理 | 版本落后 v6 | 版本不同 |
| CRM | 回写被二次广播 | 源系统多一条幽灵变更 | 重 |

四类结果对应[对账页](../Reconciliation/index.md)的四种形状。本机全库实测：漏 `113`、重 `968`、值不同 `1223`、版本不同 `2808`，一致 `82592`，差异率 `13.97%`。**这四种形状不能合并成一个「差异数」**，因为它们的修法完全不同：漏要补投、重要抑制回声、值不同要修消费端、版本不同要查乱序。

## 六、本页判据族


本页判据族 `MGT-A` ~ `MGT-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `MGT-A` | 增量消息按 `changed_fields` 逐字段合并 | 消费端无全量覆盖分支 | 消费端 |
| `MGT-B` | 删除事件写墓碑并保留行 | `state='DELETED'`，无 `DELETE FROM` | 下游逻辑 |
| `MGT-C` | 墓碑走完整回执链路 | `md_tombstone.propagated_to` 有记录 | 分发逻辑 |
| `MGT-D` | 删除后 UPSERT 被拒绝或转人工 | 触发器 / 队列分支存在 | 状态机 |
| `MGT-E` | 事件必带 `origin_src` | 契约字段非空 | 事件契约 |
| `MGT-F` | 回写环路有三重抑制 | origin / 幂等键 / hop_count | 广播逻辑 |
| `MGT-G` | 过程误写与终态错值分开统计 | 日报两列 | 报表 |
| `MGT-H` | 四类对账形状分别归因 | 日报按 shape 分组 | 对账日报 |

## 七、验证方式

```shell
python3 scripts/apply_change.py
# 期望：两个 assert 都通过

sqlite3 md.db < schema/tombstone.sql
sqlite3 md.db "UPDATE md_entity SET state='DELETED' WHERE entity_id='E001';"
# 期望：DELETE without tombstone（触发器拦住）

python3 scripts/echo_guard.py
# 期望：origin_src == 自己时返回 False；重复 event_id 返回 False

sqlite3 md.db "SELECT shape, COUNT(*) FROM md_recon_diff GROUP BY shape;"
# 期望：四类形状分别计数，不合并成一行
```

## 参考资料

- Martin Kleppmann, *Designing Data-Intensive Applications*, Chapter 11「Stream Processing」：tombstone 与变更传播。
- Debezium 官方文档 *Tombstone events*：删除事件在 CDC 中的语义与保留。
- Apache Kafka 官方文档 *Consumer idempotence & exactly-once*：回写环路与幂等。
- 与本页相邻：[分发与幂等](../Distribution/index.md)、[回执与收敛](../AckReceipt/index.md)、[对账四形状](../Reconciliation/index.md)、[DB/CDC](../../../DB/CDC/index.md)。
