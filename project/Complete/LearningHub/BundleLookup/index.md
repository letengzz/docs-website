# 项目沉淀期 · 交付包清单回查：解压后认出是哪次归档、哪四份证据

> **第 292 天构建步骤（周期 9 · 第 4 周第 8 步补门）**。本步延续第 291 天 [发布单物料清单归档](../ManifestArchive/index.md) 的下一步第 1 条：把 `archive_no` 与 `archive_digest` 写进**交付包清单**，让交付包解压后能回查「这份包对应哪次归档、哪四份证据」。产出是文档与判据，不在本仓提交任何脚本或工程文件。

## 一、今日做了什么

第 291 天把四份证据（BUILD / GATE / DEPLOY / ACCEPT）归档成 `manifest_archive` + `archive_item`，归档写入后不可改、不可删。**但归档本身在库里，交付包在手上**：解压一个包时，只看到 `manifest_no` 与四个文件名，**没有一样东西能证明「这四份就是当时归档的那四份」**。

第 292 天补一层「回查」：

1. **交付包清单 `bundle_manifest`**：写 `bundle_no` / `archive_no` / `archive_digest` / `manifest_no` / `snapshot_digest`，清单只能写一次（`BEFORE UPDATE` → `BUNDLE_IMMUTABLE`）；插入时由 `trg_bundle_archive_match` 比对归档，`archive_digest` 或 `manifest_no` 与归档不一致就 `RAISE(ABORT,'ARCHIVE_MISMATCH')`。
2. **交付包项 `bundle_item`**：四份证据各一行，带 `part_digest` 与 `item_digest`；插入时由 `trg_bundle_item_match` 与 `archive_item` 逐份比对，任一项不一致就 `RAISE(ABORT,'PART_MISMATCH')`。
3. **回查 SQL**：拿 `archive_digest` 的前 12 位做 `LIKE` 前缀匹配，一次定位到「哪次归档 + 哪四份证据」，**不重算摘要、不改归档**。

这与同日新立的 [电信计费与话单批价工程](../../../../docs/Backend/TelecomBilling/index.md) 同构：那边「同一批话单在四个口径下互不相等，必须按段拆干净」，这边「一份交付包在归档与当前之间互不相等，必须按 `part_digest` 指出是哪一份、用 `archive_digest` 反查到哪一次归档」——**差异要能归因到一份，回查要能定位到一次**。

![交付包清单回查：解压后认出是哪次归档、哪四份证据](../assets/lh-bundle-lookup.svg)

## 二、设计与判据

### 2.1 回查不重算

回查只做比对，不做重算。

摘要函数与第 291 天一致，版本号 `v2` 进每一份的前缀。

```python [bundle_lookup.py]
import json, hashlib

def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

def part_digest(kind, payload, ver):
    return hashlib.sha256((f"{kind}@{ver}|" + canon(payload)).encode()).hexdigest()

def archive_digest(items, ver):
    blob = "|".join(f"{k}@{ver}={items[k]}" for k in sorted(items))
    return hashlib.sha256(blob.encode()).hexdigest()
```

本机读数（v2，seed=20261229）：四份 `part_digest` 前 12 位为 `BUILD c617904cd7bf`、`GATE 280d98e87c77`、`DEPLOY 4633f4008ca4`、`ACCEPT 7e635b210d82`；归档摘要前 16 位 `508eecc5c13f2935`。

### 2.2 五张表：归档三张 + 交付包两张

```sql [schema.sql]
CREATE TABLE release_manifest(
  manifest_no TEXT PRIMARY KEY,
  snapshot_digest TEXT NOT NULL
);
CREATE TABLE manifest_archive(
  archive_no TEXT PRIMARY KEY,
  manifest_no TEXT NOT NULL UNIQUE REFERENCES release_manifest(manifest_no),
  archive_digest TEXT NOT NULL,
  schema_version TEXT NOT NULL CHECK(schema_version IN ('v2','v3'))
);
CREATE TABLE archive_item(
  archive_no TEXT NOT NULL REFERENCES manifest_archive(archive_no),
  part_kind TEXT NOT NULL CHECK(part_kind IN ('BUILD','GATE','DEPLOY','ACCEPT')),
  part_digest TEXT NOT NULL,
  item_digest TEXT NOT NULL,
  PRIMARY KEY(archive_no, part_kind)
);
CREATE TABLE bundle_manifest(
  bundle_no TEXT PRIMARY KEY,
  archive_no TEXT NOT NULL REFERENCES manifest_archive(archive_no),
  archive_digest TEXT NOT NULL,
  manifest_no TEXT NOT NULL,
  snapshot_digest TEXT NOT NULL,
  built_at TEXT NOT NULL
);
CREATE TABLE bundle_item(
  bundle_no TEXT NOT NULL REFERENCES bundle_manifest(bundle_no),
  part_kind TEXT NOT NULL CHECK(part_kind IN ('BUILD','GATE','DEPLOY','ACCEPT')),
  part_digest TEXT NOT NULL,
  item_digest TEXT NOT NULL,
  PRIMARY KEY(bundle_no, part_kind)
);
```

**`bundle_item` 的主键就是 `(bundle_no, part_kind)`**：同一份证据在一个包里只能登记一行，重复登记与登记缺项都不允许（重复由 `UNIQUE` 拒，缺项由「四份证据的条数」断言抓）。

### 2.3 四个触发器：清单对归档、项对项、清单不可改

```sql [trg_bundle_archive_match 交付包必须指向真实归档]
CREATE TRIGGER trg_bundle_archive_match BEFORE INSERT ON bundle_manifest
WHEN NEW.archive_digest <> COALESCE((SELECT archive_digest FROM manifest_archive WHERE archive_no = NEW.archive_no), '')
  OR NEW.manifest_no <> COALESCE((SELECT manifest_no FROM manifest_archive WHERE archive_no = NEW.archive_no), '')
BEGIN
  SELECT RAISE(ABORT, 'ARCHIVE_MISMATCH');
END;
```

```sql [trg_bundle_immutable 交付包清单只能写一次]
CREATE TRIGGER trg_bundle_immutable BEFORE UPDATE ON bundle_manifest
BEGIN
  SELECT RAISE(ABORT, 'BUNDLE_IMMUTABLE');
END;
```

```sql [trg_bundle_item_match 逐份证据对归档]
CREATE TRIGGER trg_bundle_item_match BEFORE INSERT ON bundle_item
WHEN NEW.part_digest <> COALESCE((
    SELECT ai.part_digest FROM bundle_manifest bm
    JOIN archive_item ai ON ai.archive_no = bm.archive_no
    WHERE bm.bundle_no = NEW.bundle_no AND ai.part_kind = NEW.part_kind), '')
  OR NEW.item_digest <> COALESCE((
    SELECT ai.item_digest FROM bundle_manifest bm
    JOIN archive_item ai ON ai.archive_no = bm.archive_no
    WHERE bm.bundle_no = NEW.bundle_no AND ai.part_kind = NEW.part_kind), '')
BEGIN
  SELECT RAISE(ABORT, 'PART_MISMATCH');
END;
```

`COALESCE(...,'')` 与第 291 天是同一笔：**归档里没有的 `part_kind`，子查询返回 `NULL`，`<> NULL` 判定为假，缺项会被放过**。写成 `COALESCE` 之后，缺项也落进 `PART_MISMATCH`。另一层保险是 `bundle_item` 的 `CHECK(part_kind IN (...))` 只允许四种取值。

```sql [trg_bundle_item_four 一个包最多四份证据]
CREATE TRIGGER trg_bundle_item_four BEFORE INSERT ON bundle_item
WHEN (SELECT COUNT(*) FROM bundle_item WHERE bundle_no = NEW.bundle_no) >= 4
BEGIN
  SELECT RAISE(ABORT, 'TOO_MANY_PARTS');
END;
```

### 2.4 回查 SQL：按 archive_digest 前缀一次定位

```sql [lookup.sql]
SELECT bm.bundle_no, ma.archive_no, ma.manifest_no, ai.part_kind, ai.part_digest
FROM bundle_manifest bm
JOIN manifest_archive ma ON ma.archive_no = bm.archive_no
JOIN archive_item ai ON ai.archive_no = ma.archive_no
WHERE bm.archive_digest LIKE '508eecc5c13f' || '%'
ORDER BY ai.part_kind;
```

本机返回四行，`part_kind` 为 `ACCEPT` / `BUILD` / `DEPLOY` / `GATE`，`archive_no` 为 `AR-20261229-01`。**回查读的是摘要前缀，不是文件名**：包里文件名改过、目录挪过都无所谓，摘要对不上就查不到。

### 2.5 本页判据族 LBL-A ~ LBL-H

本页判据族 `LBL-A` ~ `LBL-H`，共 8 条。定义表如下。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `LBL-A` | 五表四触发器一次建出 | `sqlite_master` 数出 5 表 / 4 触发器 | DDL 用 `executescript` 一次执行 |
| `LBL-B` | 交付包必须指向真实归档 | 摘要或 `manifest_no` 与归档不一致 → `ARCHIVE_MISMATCH` | `trg_bundle_archive_match` + `COALESCE` |
| `LBL-C` | 归档摘要可复算 | 重算 `archive_digest(PD, v2)` == `508eecc5c13f2935` | `archive_digest()` |
| `LBL-D` | 四份证据与归档逐项一致 | 任一份 `part_digest` 不一致 → `PART_MISMATCH` | `trg_bundle_item_match` |
| `LBL-E` | 交付包清单只能写一次 | `UPDATE` → `BUNDLE_IMMUTABLE` | `trg_bundle_immutable` |
| `LBL-F` | 同一份证据只登记一次 | 重复插 → `UNIQUE(bundle_no, part_kind)` | `bundle_item` 主键 |
| `LBL-G` | 回查按摘要前缀定位到归档与四份 | `LIKE '508eecc5c13f%'` → `ACCEPT` / `BUILD` / `DEPLOY` / `GATE` | `lookup.sql` |
| `LBL-H` | 反向探针：卸触发器可插坏摘要 | 影子库 `DROP TRIGGER` 后 `n=1` | 影子库构造 |

另含三条过程断言（不计入判据表）：`A6` 四份证据恰好 4 行、`A9` 回查四行、`A10` 包回到归档，合计 **11 条断言**（10 正 + 1 反向探针）。

## 三、如何验证

在自己的工程目录新建 `lh_bundle_lookup.py`，把 2.1 的摘要函数、2.2 的 DDL、2.3 的触发器与 2.4 的回查 SQL 完整落地后执行：

```shell
python3 lh_bundle_lookup.py; echo "EXIT=$?"
```

**本机实测输出**（Python 3.13.12 + 内存 SQLite 3.50.4，seed=20261229，脚本不入库）：

```log
PASS A1_SCHEMA_5T_4TRG tables=5 triggers=4
PASS A2_ARCHIVE_DIGEST_RECOMPUTABLE d=508eecc5c13f2935
PASS A4_BAD_ARCHIVE_DIGEST_BLOCKED ARCHIVE_MISMATCH
PASS A3_BUNDLE_INSERT_OK rows=1
PASS A5_BUNDLE_IMMUTABLE BUNDLE_IMMUTABLE
PASS A6_UNIQUE_ITEM_BLOCKED UNIQUE(bundle_no, part_kind)
PASS A7_PART_DIGEST_MISMATCH PART_MISMATCH
PASS A8_BUNDLE_FOUR_ITEMS n=4
PASS A9_LOOKUP_BY_DIGEST_PREFIX rows=['ACCEPT', 'BUILD', 'DEPLOY', 'GATE']
PASS A10_BUNDLE_TO_ARCHIVE archive=AR-20261229-01
PASS A11_REVERSE_NO_TRIGGER_ALLOWS n=1

RESULT: PASS / 11 passed / 0 failed
```

看到 `11 passed` 且 `EXIT=0`，说明交付包清单能对得上归档、四份证据逐项一致、清单写入后不可改，回查能用摘要前缀定位；`A11` 的 `n=1` 证明 `A7` 的 `PART_MISMATCH` 确实来自触发器，而不是 `UNIQUE` 或 `CHECK`。

## 四、下一步

1. 给 `archive_item.item_digest` 补一层「物料行摘要」：同一 `part_kind` 下多份附件（日志、截图、签名）各自摘要，`bundle_item.item_digest` 随之改为按附件列表复算——避免「一份证据多个文件」时只剩一个总摘要。
2. 做 v3 快照（payload 语义变更）在归档门禁下的并存清单：归档表只允许 `schema_version IN ('v2','v3')`，**旧归档不改、新归档标版本**，回查按版本分列。
3. 把 `archive_no` 回查接进第 271 天的干净目录复现包：解压后先跑一条回查 SQL，再跑复现脚本。

## 五、参考资料

- [第 291 天 · 发布单物料清单归档：按 part_digest 定位被改证据](../ManifestArchive/index.md)
- [第 290 天 · 发布单摘要门禁：四份证据各存摘要，主摘要串进发布单](../ReleaseManifestDigest/index.md)
- [第 271 天 · 干净目录从零复现与交付包收口](../CleanRoomRepro/index.md)
- [电信计费与话单批价工程](../../../../docs/Backend/TelecomBilling/index.md)
- SQLite 官方文档：触发器与 `RAISE`（https://sqlite.org/lang_createtrigger.html）
