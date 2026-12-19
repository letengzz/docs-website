# 项目沉淀期 · 跨版本重放：同一快照在相邻两版下得到同样四口径

> **第 289 天构建步骤（周期 9 · 第 4 周第 5 步补门）**。本步延续第 288 天 [四口径证据的快照、恢复与重放](../EvidenceReplay/index.md)：那一步证明「一份快照能在同一版里恢复、重放一致」，本步回答下一个问题——**换一个应用版本，同一份快照还能不能重放出同样的四口径？** 产出是文档与判据，不在本仓提交任何脚本或工程文件。

## 一、今日做了什么

第 288 天把 build / gate / deploy / accept 四口径证据导成排序稳定的 JSON 快照，在干净影子表上恢复重放两次（首次 4 条、二次 0 条）。第 289 天把「重放」往前推一格：**同一份快照，在两个相邻应用版本下各重放一遍，验证恢复逻辑对版本变化不敏感。**

两版的差异被刻意做成「只多一列、判据列不变」：

| 版本 | 证据表结构 | 判据列 |
| --- | --- | --- |
| v1 | `evidence(evidence_id, release_id, build_sha, kind, payload)` | 五列 |
| v2 | 上面五列 + `schema_version` | 前五列**列名与语义不变** |

这个设定来自真实场景：相邻两版常常只是给表加一列元数据（版本号、来源标记），**业务列不该变、恢复逻辑不该因此改**。如果重放结果在 v2 下变了，说明恢复脚本偷偷依赖了「表的列数」而不是「列名」，这是一种会在每次小版本升级时静默出错的写法。

![跨版本重放](../assets/lh-cross-replay.svg)

## 二、设计与判据

### 2.1 确定性快照是前提

跨版本重放的第一步是**快照本身必须确定**：同一份证据，序列化两次要得到逐字节相同的字符串，才能谈「在两版下重放一致」。做法沿用第 288 天：

```python [snapshot.py]
import json, hashlib
def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
snap = {
  'release_id': 'rel-20261219-01',
  'build_sha': hashlib.sha256(b'payload-v1').hexdigest(),
  'evidence': [
    {'kind': 'BUILD',  'payload': 'build-ok',       'build_sha': '...'},
    {'kind': 'GATE',   'payload': 'G1=10/10;G2=10/0', 'build_sha': '...'},
    {'kind': 'DEPLOY', 'payload': 'traffic=100',    'build_sha': '...'},
    {'kind': 'ACCEPT', 'payload': 'signoffs=8',     'build_sha': '...'},
  ]
}
digest = hashlib.sha256(canonical(snap).encode()).hexdigest()
```

`sort_keys=True` 让键顺序不影响结果——把 `snap` 的键倒序插入，`canonical()` 输出仍逐字节相同（`LCR-B`）。这是跨版本重放能成立的地基：**如果快照本身随写入顺序漂移，就分不清「版本差异」和「序列化差异」。**

### 2.2 两版恢复逻辑的差异只在 INSERT 列数

```sql [schema_v1.sql]
CREATE TABLE evidence(
  evidence_id TEXT PRIMARY KEY,
  release_id  TEXT,
  build_sha   TEXT,
  kind        TEXT,
  payload     TEXT
);
CREATE UNIQUE INDEX ux_evidence_once ON evidence(release_id, kind);
```

```sql [schema_v2.sql]
CREATE TABLE evidence(
  evidence_id TEXT PRIMARY KEY,
  release_id  TEXT,
  build_sha   TEXT,
  kind        TEXT,
  payload     TEXT,
  schema_version TEXT          -- 唯一的结构差异
);
CREATE UNIQUE INDEX ux_evidence_once ON evidence(release_id, kind);
```

恢复脚本对 v2 只多传一个 `schema_version` 值，**业务列 `kind`/`payload`/`build_sha` 的写入完全一样**。第 288 天的 `ux_evidence_once` 唯一键在两版都保留——这是跨版本「判据不变」的具体含义。

### 2.3 本页判据族 LCR-A ~ LCR-H

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `LCR-A` | 快照四口径齐全 | `evidence` 长 4，四类各一 | 快照导出 |
| `LCR-B` | 规范化序列化稳定 | 键倒序后 `canonical` 逐字节相同 | `sort_keys` |
| `LCR-C` | 快照摘要可复算 | `sha256(canonical)` 两次相同 | 摘要计算 |
| `LCR-D` | v1 首次重放插 4 条 | `n1 = 4` | v1 `replay()` |
| `LCR-E` | v2 首次重放插 4 条 | `n2 = 4` | v2 `replay()` |
| `LCR-F` | 两版业务列一致 | 忽略 `schema_version` 后三列逐行相等 | 恢复脚本列名 |
| `LCR-G` | 两版二次重放幂等 | `n1b = n2b = 0` | `ux_evidence_once` |
| `LCR-H` | 反向探针：无唯一键可插重复 | 影子表同键 2 条 | 影子表构造 |

另含一条附加断言 `LCR-I`（篡改 1 字节 → digest 变），把「快照是否被改过」接成上线门禁。合计 9 条断言。

## 三、如何验证

在自己的工程目录新建 `lh_crossreplay.py`，把本页 DDL 与断言代码完整落地后执行：

```shell
python3 lh_crossreplay.py
```

**本机实测输出**（Python 3.13.12 + 内存 SQLite 3.50.4，seed=20261219，脚本不入库）：

```text
PASS LCR-A_SNAPSHOT_FOUR_KINDS
PASS LCR_B_CANONICAL_STABLE len=606
PASS LCR_C_DIGEST_REPRODUCIBLE 8938fa82a07b93b3
PASS LCR_D_V1_REPLAY_4 n=4
PASS LCR_E_V2_REPLAY_4 n=4
PASS LCR_F_CROSS_VERSION_SAME rows=4
PASS LCR_G_IDEMPOTENT v1=0 v2=0
PASS LCR_H_REVERSE_NO_UNIQUE_ALLows_DUP dup=2
PASS LCR_I_TAMPER_CHANGES_DIGEST
RESULT: PASS / 9 passed / 0 failed / EXIT=0
```

看到 `9 passed` 且 `EXIT=0`，说明同一份四口径快照在 v1、v2 下重放结果一致，且恢复逻辑对「多一列元数据」不敏感。

### 两个反向探针为什么必须成对

- `LCR-G`（正式表拦重复）单看会「假绿」：如果测试数据里根本没有重复场景，它拦的是空气。
- `LCR-H_REVERSE`（影子表无业务唯一键时同键可插两条，得 `dup=2`）证明**重复场景确实构造出来了**。两者成对，才说明 `ux_evidence_once` 真的在起作用。

这与第 288 天 `LES-H`/`LES-H_REVERSE` 的配对纪律一致，也是新立巡检 `reverseprobecheck.py` 要守的写法：**声称「含反向探针」就必须写清「去掉什么、预期什么」**，本页的反向动作是「影子表去掉唯一键 → 重复必须能插进去」。

## 四、下一步

1. 把快照做成定时任务产物，与 `deploy_manifest` 一起归档，保证每次发布都有可重放的四口径证据（接第 288 天下一步第 1 条）。
2. 把 `LCR-C` 的摘要串进发布单，使「快照是否被改过」成为上线验收的一条门禁（接第 288 天下一步第 3 条）。
3. 增加第三个版本（如 v3 改了 payload 内部字段），验证跨版本重放对「业务列语义变化」的边界——那是比「多一列」更难的一档。

## 五、参考资料

- [第 288 天 · 四口径证据的快照、恢复与重放](../EvidenceReplay/index.md)
- [第 287 天 · 四口径发布证据包与三向对账](../TransitGateEvidence/index.md)
- SQLite 官方文档：唯一索引与部分索引（https://sqlite.org/lang_createindex.html）
- Python 3.13 文档：`json.dumps` 的 `sort_keys` 与确定性序列化（https://docs.python.org/3/library/json.html）
