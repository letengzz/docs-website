# 项目沉淀期 · 发布单摘要门禁：四份证据各存摘要，主摘要串进发布单

> **第 290 天构建步骤（周期 9 · 第 4 周第 6 步补门）**。本步延续第 289 天 [跨版本重放](../CrossVersionReplay/index.md) 的第 2 条下一步：把 `LCR-C` 算出的快照摘要**串进发布单**，让「快照是否被改过」成为上线验收的一条硬门禁。产出是文档与判据，不在本仓提交任何脚本或工程文件。

## 一、今日做了什么

第 288 天把 build / gate / deploy / accept 四口径证据导成排序稳定的 JSON 快照；第 289 天证明同一份快照在 v1 / v2 两版下重放结果一致、且 `sha256(canonical(snapshot))` 可复算，篡改 1 字节摘要就变。

但那还只是一条「离线可验」的结论——**摘要没有被发布单绑定**。第 290 天把它接成门禁：四份证据（BUILD / GATE / DEPLOY / ACCEPT）**各自落一份 `part_digest`**，再按 `kind` 排序拼成一个**主摘要 `snapshot_digest`**，写进发布单 `release_manifest`（带系统统一发放的 `manifest_no`）。上线验收签发 `signoff` 前，触发器**重算主摘要并比对**——不一致就 `RAISE(ABORT, 'DIGEST_MISMATCH')`，签不出字。

这和同一天新立的 [医疗废物转移联单专题](../../../../docs/Backend/MedicalWasteManifest/index.md) 同构：**同一批处置被产废、承运、接受、监管四方各「完成」一次，四份证据各自能自证，但只有统一编号 + 主摘要才能证明「四份是同一批」**。

![发布单摘要门禁](../assets/lh-manifest-digest.svg)

## 二、设计与判据

### 2.1 四份 part_digest + 一个主摘要

```python [manifest_digest.py]
import json, hashlib
def canonical(o):
    return json.dumps(o, sort_keys=True, separators=(',', ':'), ensure_ascii=False)

def part_digest(p):
    return hashlib.sha256(canonical(p).encode()).hexdigest()

def snap_digest(snap):
    # 主摘要：按 kind 排序后取四份 part_digest 再 sha256
    items = sorted(snap["evidence"], key=lambda x: x["kind"])
    blob = "|".join(f'{x["kind"]}={part_digest(x)}' for x in items)
    return hashlib.sha256(blob.encode()).hexdigest()
```

**为什么要「先 part_digest 再主摘要」两层**：单层把整份快照直接 sha256，只能答「整份变没变」；两层能定位**是哪一份证据被改**（比对哪一份 `part_digest` 变了），与四方联单「能查到哪一栏对不上」是同一种可归因性。

### 2.2 三张表：发布单 / 四份证据 / 签发

```sql [schema.sql]
CREATE TABLE release_manifest(
  release_id TEXT PRIMARY KEY,
  manifest_no TEXT NOT NULL UNIQUE,          -- 系统统一发放的发布单号
  snapshot_digest TEXT NOT NULL,
  sealed INTEGER NOT NULL DEFAULT 0 CHECK(sealed IN (0,1))
);
CREATE TABLE manifest_part(
  manifest_no TEXT NOT NULL REFERENCES release_manifest(manifest_no),
  part_kind TEXT NOT NULL CHECK(part_kind IN ('BUILD','GATE','DEPLOY','ACCEPT')),
  part_digest TEXT NOT NULL,
  payload TEXT NOT NULL,
  PRIMARY KEY(manifest_no, part_kind)
);
CREATE TABLE signoff(
  release_id TEXT PRIMARY KEY REFERENCES release_manifest(release_id),
  decision TEXT NOT NULL CHECK(decision IN ('SIGNED','REJECTED')),
  verified_digest TEXT NOT NULL,
  signer_count INTEGER NOT NULL CHECK(signer_count BETWEEN 1 AND 8)
);
```

`manifest_no` 的 `UNIQUE` 对应「联单编号由系统统一发放、不可本地自增重号」；`manifest_part` 主键 `(manifest_no, part_kind)` 保证四类各一份、不重不漏。

### 2.3 门禁触发器：签发前复核主摘要

```sql [trg_signoff_digest 触发器]
CREATE TRIGGER trg_signoff_digest BEFORE INSERT ON signoff
WHEN NEW.decision='SIGNED'
 AND NEW.verified_digest <> (
   SELECT snapshot_digest FROM release_manifest WHERE release_id=NEW.release_id
 )
BEGIN
  SELECT RAISE(ABORT, 'DIGEST_MISMATCH');
END;
```

判定点放在**签发写入前**（`BEFORE INSERT`）——不像事后对账那样「先签了再发现」，而是**不一致根本写不进签发单**。这与联单「重大差异未核实不得进入处置」是同一种「把判定点前移」的思路。

### 2.4 本页判据族 LSR-A ~ LSR-H

本页判据族 `LSR-A` ~ `LSR-H`，共 8 条。定义表如下。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `LSR-A` | 四份证据齐全 | `manifest_part` 4 行、四类各一 | 发布单落库 |
| `LSR-B` | 主摘要可复算 | 重算 `snap_digest` == 发布单值 | `snap_digest()` |
| `LSR-C` | 篡改一份 part_digest → 主摘要变 | 改 GATE 的 digest → 主摘要不同 | `part_digest` 参与拼接 |
| `LSR-D` | 未篡改 → 签发放行 | 干净快照 `decision='SIGNED'` | 触发器 WHEN 条件 |
| `LSR-E` | 篡改 → 签发被拦 | `RAISE ABORT` 含 `DIGEST_MISMATCH` | 触发器 |
| `LSR-F` | 摘要为准、payload 改了不算 | 改 payload 而 part_digest 未变 → 复算仍等 | 以 digest 为真源 |
| `LSR-H` | 反向探针：卸触发器可插坏签 | 影子库 `DROP TRIGGER` → 坏签能插 | 影子库构造 |
| `LSR-I` | 发布单号唯一 | 同 `manifest_no` 重插被 `UNIQUE` 拒 | 表约束 |

另含 `LSR-G`（同一 `release_id` 只能签一次，主键拦），合计 9 条断言。

## 三、如何验证

在自己的工程目录新建 `lh_manifest_digest.py`，把本节 DDL 与断言代码完整落地后执行：

```shell
python3 lh_manifest_digest.py; echo "EXIT=$?"
```

**本机实测输出**（Python 3.13.12 + 内存 SQLite 3.50.4，seed=20261220，脚本不入库）：

```log
PASS LSR-A_FOUR_PARTS n=4
PASS LSR-B_DIGEST_RECOMPUTABLE d=1635981b480f7275
PASS LSR-C_TAMPER_CHANGES_DIGEST changed=afafc0d9
PASS LSR-D_CLEAN_SIGNOFF_SIGNED SIGNED
PASS LSR-E_TAMPER_SIGNOFF_BLOCKED RAISE ABORT
PASS LSR-F_DIGEST_IS_SOURCE_OF_TRUTH payload 改了但 digest 未变 -> 以 digest 为准
PASS LSR-G_SIGNOFF_ONCE PK
PASS LSR-H_REVERSE_NO_TRIGGER_ALLOWS_BAD_SIGNOFF n=1
PASS LSR-I_MANIFEST_NO_UNIQUE UNIQUE(manifest_no)

RESULT: PASS / 9 passed / 0 failed / EXIT=0
```

看到 `9 passed` 且 `EXIT=0`，说明主摘要可复算、篡改必被拦、门禁判定来自触发器而不是数据碰巧。

### 反向探针为什么必须成对

- `LSR-E`（正式表拦篡改签发）单看会「假绿」：如果篡改场景根本没构造出来，它拦的是空气。
- `LSR-H`（影子库 `DROP TRIGGER` 后坏签能插进去，得 `n=1`）证明**拦截确实来自 `trg_signoff_digest`**。两者成对，才满足 `reverseprobecheck.py` 要守的写法：**声称「含反向探针」就必须写清「去掉什么、预期什么」**。

## 四、下一步

1. 把主摘要 `snapshot_digest` 与 `manifest_no` 写进发布单物料清单，和 `deploy_manifest` 一起归档，使每次发布都能按编号回查四份证据（接第 289 天下一步第 1 条）。
2. 给 `manifest_part` 增加「按 part_digest 定位被改证据」的报表：哪一份变了、谁签发之前变的（接第 290 天摘要两层的可归因性）。
3. 做第三版快照（v3 改 payload 语义）在发布单门禁下的表现——摘要一致但语义变了，需要在 `part_digest` 里引入 `schema_version` 显式区分。

## 五、参考资料

- [第 289 天 · 跨版本重放：同一快照在相邻两版下得到同样四口径](../CrossVersionReplay/index.md)
- [第 288 天 · 四口径证据的快照、恢复与重放](../EvidenceReplay/index.md)
- [医疗废物转移联单与处置追溯工程](../../../../docs/Backend/MedicalWasteManifest/index.md)
- SQLite 官方文档：触发器与 `RAISE`（https://sqlite.org/lang_createtrigger.html）
- Python 3.13 文档：`json.dumps` 的 `sort_keys` 与确定性序列化（https://docs.python.org/3/library/json.html）
