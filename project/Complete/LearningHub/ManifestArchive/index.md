# 项目沉淀期 · 发布单物料清单归档：按 part_digest 定位被改证据

> **第 291 天构建步骤（周期 9 · 第 4 周第 7 步补门）**。本步延续第 290 天 [发布单摘要门禁](../ReleaseManifestDigest/index.md) 的下一步第 1、2 条：把 `manifest_no` 与主摘要 `snapshot_digest` 写进**发布单物料清单归档**，并给出「按 `part_digest` 定位被改的是哪一份证据」的报表。产出是文档与判据，不在本仓提交任何脚本或工程文件。

## 一、今日做了什么

第 290 天把四份证据（BUILD / GATE / DEPLOY / ACCEPT）各存 `part_digest`、按 `kind` 排序拼成主摘要写进 `release_manifest`，签发前由触发器复核——**摘要不一致就签不出字**。

但摘要还只在**当前表**里：发布单被事后改动、或者某一项证据被替换，**没有一份「归档时刻的快照」可比对**；而「哪一份被改」只能靠人肉去比四行。第 291 天补两层：

1. **归档**：新增 `manifest_archive`（`archive_no` + `archive_digest` + `schema_version` + `archived_at`）与 `archive_item`（每份证据一行：`part_kind` / `part_digest` / `item_digest`）。归档是**一次写入、永不修改**：`BEFORE UPDATE` / `BEFORE DELETE` 一律 `RAISE(ABORT,'ARCHIVE_IMMUTABLE')`，且 `UNIQUE(manifest_no)` 保证一单只归一次。
2. **漂移报表**：`archive_item.part_digest` 与 `manifest_part.part_digest` 逐项比对，**只列出不等的那一项**（本机 `rows=['DEPLOY']`），旧摘要与当前摘要并列。

这与同日新立的 [加油站油品进销存与税控结算工程](../../../../docs/Backend/FuelStationOps/index.md) 同构：那边「同样的四口径升数在四张单据上互不相等，必须按段拆干净」，这边「同样的四份证据在归档时刻与当前时刻互不相等，必须按 `part_digest` 指出是哪一份」——**差异本身要能归因到一份，而不是一个总数**。

![发布单物料清单归档：按 part_digest 定位被改的那一份](../assets/lh-manifest-archive.svg)

## 二、设计与判据

### 2.1 归档摘要：把 schema_version 写进摘要输入

第 290 天的主摘要只拼 `kind=part_digest`，这留了一个洞：**同一份 payload 在 v2 与 v3 下若 `part_digest` 算法不变，摘要就会相同，但语义已经变了**。所以归档摘要把版本显式拼进去：

```python [manifest_archive.py]
import json, hashlib

def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

def part_digest(kind, payload, ver):
    return hashlib.sha256((f"{kind}@{ver}|" + canon(payload)).encode()).hexdigest()

def archive_digest(items, ver):
    # items: {part_kind: part_digest}，按 kind 排序；版本进每一项的前缀
    blob = "|".join(f"{k}@{ver}={items[k]}" for k in sorted(items))
    return hashlib.sha256(blob.encode()).hexdigest()
```

本机读数：v2 下 `DEPLOY` 的 `part_digest` 前 8 位是 `c01eaf6f`，同一 payload 换成 v3 得 `bc7ea39b`——**摘要变了，旧归档立刻能判「这份是 v2 时代的」**。

### 2.2 四张表：发布单 / 分项 / 归档单 / 归档项

```sql [schema.sql]
CREATE TABLE release_manifest(
  release_id TEXT PRIMARY KEY,
  manifest_no TEXT NOT NULL UNIQUE,
  snapshot_digest TEXT NOT NULL,
  sealed INTEGER NOT NULL DEFAULT 0 CHECK(sealed IN (0,1))
);
CREATE TABLE manifest_part(
  manifest_no TEXT NOT NULL REFERENCES release_manifest(manifest_no),
  part_kind TEXT NOT NULL CHECK(part_kind IN ('BUILD','GATE','DEPLOY','ACCEPT')),
  part_digest TEXT NOT NULL,
  schema_version TEXT NOT NULL DEFAULT 'v2' CHECK(schema_version IN ('v2','v3')),
  PRIMARY KEY(manifest_no, part_kind)
);
CREATE TABLE manifest_archive(
  archive_no TEXT PRIMARY KEY,
  manifest_no TEXT NOT NULL UNIQUE REFERENCES release_manifest(manifest_no),
  archive_digest TEXT NOT NULL,
  schema_version TEXT NOT NULL CHECK(schema_version IN ('v2','v3')),
  archived_at TEXT NOT NULL
);
CREATE TABLE archive_item(
  archive_no TEXT NOT NULL REFERENCES manifest_archive(archive_no),
  part_kind TEXT NOT NULL CHECK(part_kind IN ('BUILD','GATE','DEPLOY','ACCEPT')),
  part_digest TEXT NOT NULL,
  item_digest TEXT NOT NULL,
  PRIMARY KEY(archive_no, part_kind)
);
```

**`UNIQUE(manifest_no)` 在归档表上**：归档不是「每次发布一个号」而是「每个发布单一辈子只有一个归档」，重复归档说明有人想用新摘要覆盖旧快照——正是要拦的。

### 2.3 三个触发器：归档不可改、不可删、缺项不得归档

```sql [trg_archive_item_drift 缺项/漂移不得归档]
CREATE TRIGGER trg_archive_item_drift BEFORE INSERT ON archive_item
WHEN NEW.part_digest <> COALESCE((
  SELECT mp.part_digest FROM manifest_part mp
  JOIN manifest_archive ma ON ma.manifest_no = mp.manifest_no
  WHERE ma.archive_no = NEW.archive_no AND mp.part_kind = NEW.part_kind), '')
BEGIN
  SELECT RAISE(ABORT,'DIGEST_DRIFT');
END;
```

```sql [trg_archive_immutable 归档不可改 / 不可删]
CREATE TRIGGER trg_archive_immutable BEFORE UPDATE ON manifest_archive
BEGIN SELECT RAISE(ABORT,'ARCHIVE_IMMUTABLE'); END;

CREATE TRIGGER trg_archive_nodelete BEFORE DELETE ON manifest_archive
BEGIN SELECT RAISE(ABORT,'ARCHIVE_IMMUTABLE'); END;
```

`COALESCE(...,'')` 是关键一笔：**发布单没登记的那一项，子查询返回 `NULL`，`NEW.part_digest <> NULL` 判定为假，缺项会被放过**。写成 `COALESCE(...,'')` 之后，缺项也落进「漂移」分支——**不重不漏的后半句（不漏）才真正成立**。

### 2.4 漂移报表：只列出被改的那一份

```sql [drift_report.sql]
SELECT mp.part_kind, ai.part_digest AS archived_digest, mp.part_digest AS current_digest
FROM manifest_archive ma
JOIN archive_item ai ON ai.archive_no = ma.archive_no
JOIN manifest_part mp ON mp.manifest_no = ma.manifest_no AND mp.part_kind = ai.part_kind
WHERE ai.part_digest <> mp.part_digest
ORDER BY mp.part_kind;
```

模拟「归档后有人把 `DEPLOY` 的摘要换成 v3」：报表 **1 行、`part_kind='DEPLOY'`**，归档值 `c01eaf6f` 与当前值 `bc7ea39b` 并列——**不必重算整份主摘要，就能说出被改的是哪一份、从什么改成了什么**。

### 2.5 本页判据族 LMA-A ~ LMA-H

本页判据族 `LMA-A` ~ `LMA-H`，共 8 条。定义表如下。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `LMA-A` | 四表四触发器一次建出 | `sqlite_master` 数出 4 表 / 4 触发器 | DDL 用 `executescript` 一次执行 |
| `LMA-B` | 归档摘要可复算 | 按 `kind@ver=digest` 排序拼接重算 == 归档值 | `archive_digest()` |
| `LMA-C` | 归档四项不重不漏 | `archive_item` 4 行；缺项插第 4 项被 `DIGEST_DRIFT` 拦 | `trg_archive_item_drift` + `COALESCE` |
| `LMA-D` | 一单只归一次 | 同 `manifest_no` 再归档被 `UNIQUE` 拒 | `manifest_archive.manifest_no UNIQUE` |
| `LMA-E` | 归档写入后不可改、不可删 | `UPDATE`/`DELETE` 均 `ARCHIVE_IMMUTABLE` | 两条 `BEFORE` 触发器 |
| `LMA-F` | 漂移定位到一份 | 报表仅返回 `DEPLOY` 一行，新旧摘要并列 | `drift_report.sql` |
| `LMA-G` | 版本进摘要输入，换版摘要变 | v2 `c01eaf6f` vs v3 `bc7ea39b` | `part_digest(kind,payload,ver)` |
| `LMA-H` | 反向探针：卸触发器可插漂移项 | 影子库 `DROP TRIGGER` 后 `n=1` | 影子库构造 |

另含两条过程断言（不计入判据表）：`A3` 归档项恰 4 行、`A9` 漂移报表仅 1 行，合计 **10 条断言**。

## 三、如何验证

在自己的工程目录新建 `lh_manifest_archive.py`，把 2.2 的 DDL、2.3 的触发器、2.4 的报表与下面的断言完整落地后执行：

```shell
python3 lh_manifest_archive.py; echo "EXIT=$?"
```

**本机实测输出**（Python 3.13.12 + 内存 SQLite 3.50.4，seed=20261228，脚本不入库）：

```log
PASS A1_SCHEMA_4T_4TRG tables=4 triggers=4
PASS A2_ARCHIVE_DIGEST_RECOMPUTABLE d=4599fbe5576b6c12
PASS A3_ARCHIVE_FOUR_ITEMS n=4
PASS A4_VERSION_CHANGES_DIGEST v2=c01eaf6f v3=bc7ea39b
PASS A5_ARCHIVE_MISSING_PART_BLOCKED RAISE ABORT DIGEST_DRIFT
PASS A6_ARCHIVE_IMMUTABLE RAISE ABORT ARCHIVE_IMMUTABLE
PASS A7_ARCHIVE_NO_DELETE RAISE ABORT ARCHIVE_IMMUTABLE
PASS A8_ARCHIVE_ONCE_UNIQUE UNIQUE(manifest_no)
PASS A9_DRIFT_REPORT_LOCATES_PART rows=['DEPLOY']
PASS A10_REVERSE_NO_TRIGGER_ALLOWS n=1

RESULT: PASS / 10 passed / 0 failed
```

看到 `10 passed` 且 `EXIT=0`，说明归档摘要可复算、缺项被拦、归档不可改、漂移能定位到一份，且拦截确实来自触发器（`A10` 的 `n=1`）。

### 反向探针为什么必须成对

- `A5`（缺项归档被 `DIGEST_DRIFT` 拦）单看会「假绿」：如果触发器的 `WHEN` 根本没命中（例如子查询返回 `NULL` 而未 `COALESCE`），它拦的也是空气。
- `A10`（影子库 `DROP TRIGGER trg_archive_item_drift` 后同一条能插进去，`n=1`）证明**拦截确实来自那个触发器**。
- 这条与本仓 [加油站油品进销存与税控结算工程 · 实战](../../../../docs/Backend/FuelStationOps/Practice/index.md) 的 `N1` 同法：**删掉门，东西能进来，才说明门是门**。

## 四、下一步

1. 把 `archive_digest` 与 `archive_no` 写进交付包清单（第 271 天 `LLF` 的干净目录复现包），使交付包解压后能回查「这份包对应哪次归档、哪四份证据」。
2. 给 `archive_item.item_digest` 补一层「物料行摘要」：同一 `part_kind` 下多份附件（日志、截图、签名）各自摘要，避免「一份证据多个文件」时只剩一个总摘要。
3. 做 v3 快照（payload 语义变更）在归档门禁下的表现：归档表只允许 `schema_version IN ('v2','v3')`，下一页给出两代并存的归档清单与迁移口径——**旧归档不改、新归档标版本**。

## 五、参考资料

- [第 290 天 · 发布单摘要门禁：四份证据各存摘要，主摘要串进发布单](../ReleaseManifestDigest/index.md)
- [第 289 天 · 跨版本重放：同一快照在相邻两版下得到同样四口径](../CrossVersionReplay/index.md)
- [第 271 天 · 干净目录从零复现与交付包收口](../CleanRoomRepro/index.md)
- [加油站油品进销存与税控结算工程](../../../../docs/Backend/FuelStationOps/index.md)
- SQLite 官方文档：触发器与 `RAISE`（https://sqlite.org/lang_createtrigger.html）
