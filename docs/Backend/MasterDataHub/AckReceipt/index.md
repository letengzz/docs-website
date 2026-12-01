# 回执与收敛：收到 ≠ 生效 ≠ 可复核

下游回了一句 `ACK`，到底证明了什么？这一页把 ACK 拆成三层，并用本机 `4,235` 条「ACK 幽灵」说明：只按版本号对账时，最安静的一类失败完全看不见。

## 一、ACK 的三层含义

| 层 | 状态 | 证明了什么 | 不证明什么 |
| --- | --- | --- | --- |
| L1 | `RECEIVED` | 消息到了消费者进程 | 没证明落库 |
| L2 | `APPLIED` | 下游本地事务提交了 | 没证明值是对的 |
| L3 | `VERIFIED` | 落库后的字段摘要能重算出来 | 才叫「可复核」 |

![回执三层与 ACK 幽灵](../assets/mdh-ack.svg)

绝大多数系统把 L1 或 L2 当成「完成」，于是出现这类事故：消费端先回 ACK、再异步写库，写库失败时 ACK 已经发出；主数据中心看到「8/8 已确认」，实际有一个下游的字段一个没动。

**ACK 幽灵（ACK Ghost）** 的定义：投递表里 `ack_state='APPLIED'`、版本号推进了，但 `md_ack.apply_hash` 为空或重算不一致。本机 `4,235` 条属于此类，占投递行约 **1.48%**。

## 二、把「可复核」写成数据，而不是写成承诺

```sql [schema/ack.sql]
CREATE TABLE md_ack (
  event_id    TEXT NOT NULL,
  sys         TEXT NOT NULL,
  received_at INTEGER NOT NULL,
  applied_at  INTEGER,
  apply_hash  TEXT,                -- 落库后对业务字段重算的摘要
  PRIMARY KEY (event_id, sys),
  FOREIGN KEY (event_id, sys) REFERENCES md_delivery(event_id, sys)
);

-- APPLIED 必须带摘要，否则这条回执是幽灵
CREATE TRIGGER trg_ack_requires_apply BEFORE INSERT ON md_ack
WHEN NEW.applied_at IS NOT NULL AND (NEW.apply_hash IS NULL OR NEW.apply_hash = '')
BEGIN
  SELECT RAISE(ABORT, 'APPLIED ack without apply_hash');
END;
```

摘要怎么算，要有确定的口径：

```python [scripts/ack_hash.py]
"""落库后按固定字段顺序重算摘要——口径必须写死，不能依赖 dict 遍历顺序。"""
import hashlib, json, sqlite3

FIELDS = ["name", "phone", "addr", "tax_no", "level", "owner", "status", "credit"]

def payload_hash(row: dict) -> str:
    canon = json.dumps({k: row.get(k) for k in FIELDS},
                       ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(canon.encode("utf-8")).hexdigest()[:32]

def verify(con, event_id: str, sys: str) -> bool:
    r = con.execute(
        "SELECT apply_hash FROM md_ack WHERE event_id=? AND sys=?", (event_id, sys)
    ).fetchone()
    if not r or not r[0]:
        return False
    row = con.execute(
        "SELECT * FROM md_golden_local WHERE sys=?", (sys,)
    ).fetchone()
    return bool(row) and r[0] == payload_hash(dict(row))

# 期望：篡改下游任意一字段后重跑 verify -> False
```

::: danger 三个回执实现里的真坑
1. **先回 ACK 再写库**：写库失败时 ACK 已发出。正确写法：在同一本地事务里写业务表 + 写 `md_ack`，事务提交后再回 ACK。
2. **摘要只覆盖本次变更字段**：`phone` 改了就只算 `phone`，其它字段被抹空也验不出来。正确写法：摘要覆盖**全部固定字段**，口径写死。
3. **用 `dict` 默认顺序拼 JSON**：不同语言、不同版本的键顺序不一致，跨系统校验恒不通过。正确写法：`sort_keys=True` + 固定字段列表。
:::

## 三、收敛时长：由最慢的下游决定

**收敛（Convergence）** 的定义：某实体的最新版本在**所有**订阅下游都处于 `VERIFIED`。收敛时长 = 最后一次变更时间 → 该实体全部下游 `applied_at` 的最大值。

本机读数（8 个下游，其中 BI / Legacy 为批处理）：

| 分位 | 收敛时长 | 读法 |
| --- | --- | --- |
| P50 | `1365` s | 一半实体在 22 分钟内收敛 |
| P90 | `1738` s | 10% 的实体要近半小时 |
| P99 | `1810` s | 长尾仍在半小时附近 |
| 最大 | `1843` s | 批处理窗口的上界 |

```sql [queries/convergence_latency.sql]
WITH last_change AS (
  SELECT entity_id, MAX(occurred_at) AS t FROM md_event GROUP BY entity_id
), per_entity AS (
  SELECT d.event_id, MAX(a.applied_at) AS done_at
  FROM md_delivery d JOIN md_ack a ON a.event_id=d.event_id AND a.sys=d.sys
  WHERE a.apply_hash IS NOT NULL
  GROUP BY d.event_id
)
SELECT e.entity_id,
       MAX(p.done_at) - l.t AS convergence_seconds
FROM last_change l
JOIN md_event e ON e.entity_id = l.entity_id AND e.occurred_at = l.t
JOIN per_entity p ON p.event_id = e.event_id
GROUP BY e.entity_id;
```

::: warning 别用「平均收敛时长」
收敛是 `MAX` 语义，平均值会被 6 个秒级下游拉低，把批处理下游的半小时掩盖掉。日报要给 P50 / P90 / P99 三个分位，并把批处理下游单列一栏——它们的 SLA 本来就不是秒级。
:::

## 四、三口径在回执这一段的落地

| 口径 | 落点 | 查询条件 |
| --- | --- | --- |
| 已发布 | `md_event` | 事件存在 |
| 已送达 | `md_delivery` | `ack_state IN ('RECEIVED','APPLIED')` |
| 已生效 | `md_ack` | `applied_at IS NOT NULL AND apply_hash IS NOT NULL` |
| 已收敛 | 逐实体 `COUNT(DISTINCT sys)` | 等于订阅系统总数 |

本机按实体口径：已发布 `10,963`、已送达 `10,287`、已生效 `7,616`。**已送达与已生效之间差 `2,671` 个实体（`25.96%）**——这个差几乎全部来自 ACK 幽灵、乱序回退与丢失投递三件事，而不是「网络不通」。

## 五、综合案例：一次「全绿」的对账夜

22:00 日报显示 `ack_rate=99.20%`、`avg_latency=41s`，运维签字下班。23:40 客服发现某客户在 WMS 的等级还是三天前的值。逐层排查发现：

| 检查 | 结果 |
| --- | --- |
| `md_delivery` 里该实体 8 条 | 8 条都在，`ack_state='APPLIED'` |
| `md_ack.apply_hash` | WMS 那条为空 → **ACK 幽灵** |
| `md_golden_local` 实际值 | 旧等级，且 `apply_hash` 无法重算 |
| 日报为何没报 | 日报只查 `md_delivery.ack_state`，没 `JOIN md_ack` |

修法不是「加一条告警」，而是把 `VERIFIED` 变成**唯一算数**的状态：`ack_state='APPLIED'` 只有同时满足 `apply_hash` 非空且重算一致，才计入「已生效」。这一步之后，本机 `4,235` 条幽灵会全部从「已生效」里剔除，三口径的差才变得可解释。

## 六、本页判据族


本页判据族 `MGC-A` ~ `MGC-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `MGC-A` | ACK 分 RECEIVED / APPLIED / VERIFIED 三层 | `md_ack` 有 `apply_hash` | 回执表 |
| `MGC-B` | APPLIED 必带 apply_hash | 触发器 T2 | 触发器 |
| `MGC-C` | 摘要覆盖全部固定字段 | `FIELDS` 列表固定且 `sort_keys` | 摘要脚本 |
| `MGC-D` | 写业务表与写回执同一事务 | 消费端无「先 ACK 后写」分支 | 消费端 |
| `MGC-E` | 收敛按 P50/P90/P99 报告 | 日报三列 | 报表 |
| `MGC-F` | 收敛是 MAX 不是 AVG | 查询用 `MAX(applied_at)` | 收敛查询 |
| `MGC-G` | 批处理下游单列 SLA | 系统注册表有消费者类型 | 系统表 |
| `MGC-H` | 三口径查询都 JOIN md_ack | SQL 里无「只看 delivery」的口径 | 报表 SQL |

## 七、验证方式

```shell
sqlite3 md.db < schema/ack.sql

# ACK 幽灵必须被触发器拦住
sqlite3 md.db "INSERT INTO md_ack VALUES ('EV1','ERP',0,1,NULL);"
# 期望：APPLIED ack without apply_hash

python3 scripts/ack_hash.py
# 期望：正常返回 True；手动 UPDATE 下游任一字段后重跑返回 False

sqlite3 md.db < queries/convergence_latency.sql
# 期望：每个实体一行，秒级下游与批处理下游的差距清晰可见
```

## 参考资料

- Martin Kleppmann, *Designing Data-Intensive Applications*, Chapter 11：端到端确认与幂等。
- ISO 8000-8:2012 *Data quality — Information and data quality concepts*：可追溯性与复核。
- FIPS PUB 180-4 *Secure Hash Standard (SHS)*：SHA-256 摘要算法规范。
- 与本页相邻：[分发与幂等](../Distribution/index.md)、[对账四形状](../Reconciliation/index.md)、[指标平台](../../MetricPlatform/index.md)（三口径日报的另一类对象）。
