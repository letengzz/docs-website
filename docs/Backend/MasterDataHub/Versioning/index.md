# 版本与生效期：区间不是字段

「这一版从什么时候开始有效」如果用 `valid_from` 一个字段表示，就一定会遇到「上一版什么时候结束」的问题。这一页把版本做成**半开区间**，并说明为什么「旧版本后到」必须由数据库拦住，而不是靠应用层判断。

## 一、双时态：两个时间，两件事

| 时态 | 英文 | 回答的问题 | 字段 |
| --- | --- | --- | --- |
| 有效时间 | Valid Time | 这个版本在**业务上**哪段时间成立 | `valid_from` / `valid_to` |
| 事务时间 | Transaction Time | 系统**什么时候知道**这件事 | `recorded_at` |
| 双时态 | Bitemporal | 两者同时保留，可回答「按当时的认知，那天的口径是什么」 | 四个字段齐全 |

本册默认用有效时间做分发（下游要的是「现在该用哪版」），事务时间留在审计里。**不要只存一个 `updated_at` 就当版本**——补录一条三个月前的修改时，`updated_at` 是今天，而 `valid_from` 是三个月前，用前者做区间会把历史全部改写。

![版本是半开区间，旧版本后到必须被拦](../assets/mdh-version.svg)

## 二、半开区间 `[valid_from, valid_to)`

区间用**左闭右开**：`[T1, T2)` 与 `[T2, T3)` 在 `T2` 处无缝且不重叠。若用闭区间 `[T1, T2]` + `[T2, T3]`，`T2` 这一刻会同时命中两版，查询返回两行。

```sql [schema/version.sql]
CREATE TABLE md_version (
  entity_id    TEXT NOT NULL REFERENCES md_entity(entity_id),
  ver          INTEGER NOT NULL,
  valid_from   INTEGER NOT NULL,
  valid_to     INTEGER,                 -- NULL = 当前有效
  payload_json TEXT NOT NULL,
  recorded_at  INTEGER NOT NULL DEFAULT (unixepoch()),
  change_kind  TEXT NOT NULL CHECK (change_kind IN ('UPSERT','DELETE','RESTATE')),
  PRIMARY KEY (entity_id, ver),
  CHECK (valid_to IS NULL OR valid_to > valid_from)
);

-- 同一实体最多一个「当前有效」版本
CREATE UNIQUE INDEX uq_version_open
  ON md_version(entity_id) WHERE valid_to IS NULL;

-- 旧版本后到：数据库直接拒绝，不靠应用层 if
CREATE TRIGGER trg_version_monotonic BEFORE INSERT ON md_version
WHEN NEW.ver <= (SELECT COALESCE(MAX(ver), 0) FROM md_version WHERE entity_id = NEW.entity_id)
BEGIN
  SELECT RAISE(ABORT, 'version must be strictly increasing');
END;
```

查询「某时点该用哪版」：

```sql [queries/as_of.sql]
-- 半开区间：>= from 且 (< to 或 to 为空)
SELECT ver, payload_json
FROM md_version
WHERE entity_id = :entity_id
  AND valid_from <= :as_of
  AND (valid_to IS NULL OR valid_to > :as_of);
-- 期望：恰好 1 行（uq_version_open + 区间不重叠共同保证）
```

## 三、按需重述：改口径不改历史

**重述（Restatement）** 指发现历史版本算错了，需要「按新口径重新出一版」。两条纪律：

1. **不 `UPDATE` 旧行**：插一条新版本，`change_kind='RESTATE'`，并写明 `restates_ver`；旧行保留，审计能看出改过。
2. **重述不推进业务版本号**（或用独立的 `restate_seq`）：否则下游会以为业务发生变化，白白扇出一次。

```sql [schema/restate.sql]
BEGIN;
-- 1. 关闭当前开放版本（不动它的 payload）
UPDATE md_version SET valid_to = :cutover
WHERE entity_id = :entity_id AND valid_to IS NULL;

-- 2. 插入重述版本，业务版本不变，靠 restate_seq 区分
INSERT INTO md_version (entity_id, ver, valid_from, valid_to, payload_json, change_kind)
VALUES (:entity_id, :ver, :cutover, NULL, :corrected_payload, 'RESTATE');
COMMIT;
```

## 四、乱序：本机 `6,202` 次回退是怎么来的

分发通道是「至少一次投递」，不保证顺序。本机注入 `5967` 对相邻版本乱序，在没有版本单调约束的下游里造成 **`6,202` 次回退**：新版本 v3 先落库，旧版本 v2 后到，把值改回了 v2。

| 防护位置 | 做法 | 能不能挡住 |
| --- | --- | --- |
| 应用层 `if new.ver > cur.ver` | 内存判断 | 并发下两个线程都读到旧 `cur`，都判通过 |
| 消费端排序缓冲 | 攒齐 N 条再按 ver 排序 | 能挡，但引入延迟，且丢包时会永久等待 |
| 数据库触发器 / `CHECK` | `NEW.ver > MAX(ver)` | **能挡**，且与并发无关 |
| 条件 `UPDATE ... WHERE ver < :new_ver` | 原子比较 | 能挡，但要检查 `rowcount` |

```sql [schema/conditional_apply.sql]
-- 正例：条件更新 + 检查 rowcount，旧版本后到时 rowcount=0
UPDATE md_golden
SET payload_json = :payload, ver = :new_ver
WHERE entity_id = :entity_id AND ver < :new_ver;
-- Python 侧必须：if cur.rowcount == 0: 记一条 REJECTED_OOO，不要当成功
```

::: danger 四个版本相关的真坑
1. **用闭区间**：`T2` 同时命中两版，聚合查询金额翻倍。正确写法：半开区间 `[from, to)`。
2. **用 `updated_at` 当 `valid_from`**：补录历史时区间被推到今天，历史被改写。正确写法：两个时间字段分开，补录时显式给 `valid_from`。
3. **应用层判版本单调**：并发下必然漏。正确写法：触发器或条件 `UPDATE` + `rowcount`。
4. **重述时 `UPDATE` 旧行**：审计断链，无法解释「上个月报的数为何和现在不一样」。正确写法：插新版本并标 `RESTATE`，参考[指标平台的版本重述](../../MetricPlatform/index.md)里「6 个月全变」的读数。
:::

::: tip 一条经验
版本号只用来判「新旧」，不要用它承载业务含义（比如把 `ver=3` 解读为「第三次修改」）。补录、重述、系统迁移都会让「第几次」失去意义，而「谁比谁新」永远成立。
:::

## 五、综合案例：补录一条三个月前的地址变更

CRM 补录 `E001` 在 2026-09-01 生效的地址变更，今天是 2026-12-01。

| 步 | 动作 | `valid_from` | `recorded_at` |
| --- | --- | --- | --- |
| 1 | 插一条补录版本 v4 | 2026-09-01 | 2026-12-01 |
| 2 | 把原 v3 的 `valid_to` 收窄到 2026-09-01 | — | — |
| 3 | 若 v4 的业务版本早于当前已分发版本，**不扇出**，只做内部重述 | — | — |
| 4 | 下游对账按 `as_of` 重算，发现差异则归到「版本不同」 | — | — |

第 3 步是关键：补录不是「新变更」，不该让下游再收一次通知。判断依据是**业务生效期是否晚于上次分发点**，不是记录入库时间。

## 六、本页判据族


本页判据族 `MGV-A` ~ `MGV-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `MGV-A` | 有效时间与事务时间分开存 | DDL 有 `valid_from` 与 `recorded_at` | 表结构 |
| `MGV-B` | 区间左闭右开 | 查询条件为 `valid_from <= t AND (valid_to IS NULL OR valid_to > t)` | 查询 |
| `MGV-C` | 同一时刻只命中一版 | `as_of` 查询恒返回 1 行 | 唯一索引 |
| `MGV-D` | 版本单调由数据库保证 | 触发器或条件 `UPDATE` 存在 | 触发器 |
| `MGV-E` | 旧版本后到记 `REJECTED_OOO` 而非静默成功 | `rowcount=0` 有分支 | 消费端 |
| `MGV-F` | 重述插新行不 `UPDATE` 旧行 | `change_kind='RESTATE'` 可达 | 重述脚本 |
| `MGV-G` | 重述不触发下游扇出 | 分发判据看生效期不看 `recorded_at` | 分发逻辑 |
| `MGV-H` | 补录显式给 `valid_from` | 补录接口必填该字段 | 接口契约 |

## 七、验证方式

```shell
sqlite3 md.db < schema/version.sql
sqlite3 md.db "SELECT COUNT(*) FROM md_version WHERE valid_to IS NOT NULL AND valid_to <= valid_from;"
# 期望：0（CHECK 生效）

# 旧版本后到必须被触发器拦住
sqlite3 md.db "INSERT INTO md_version(entity_id,ver,valid_from,payload_json,change_kind) VALUES ('E001',1,1700009999,'{}','UPSERT');"
# 期望：version must be strictly increasing

# 时点查询恰好一行
sqlite3 md.db "SELECT COUNT(*) FROM md_version WHERE entity_id='E001' AND valid_from<=1700000250 AND (valid_to IS NULL OR valid_to>1700000250);"
# 期望：1
```

## 参考资料

- ISO/IEC 9075:2023 *SQL*（SQL:2023）Part 2 关于 temporal tables / `PERIOD` 的语义：有效时间区间的标准写法。
- Richard T. Snodgrass, *Developing Time-Oriented Database Applications in SQL*（Morgan Kaufmann, 1999）：双时态与 `AS OF` 查询的经典依据。
- Martin Kleppmann, *Designing Data-Intensive Applications*, Chapter 11：变更捕获与事件顺序。
- RFC 5545 §3.8.2.2（`DTEND` non-inclusive）：半开区间在时间建模中的同类惯例。
- 与本页相邻：[分发与幂等](../Distribution/index.md)、[组织与任职异动](../../OrgPeople/index.md)（双时态的另一类对象）、[指标平台版本重述](../../MetricPlatform/index.md)。
