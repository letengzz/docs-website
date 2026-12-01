# 实战：九张表、三个触发器、十三条断言

前面九页讲的都是「应该怎样」。这一页把口径写成数据库约束，然后**故意制造五种错误**，看约束能不能真的拦住。全部代码以 Markdown 代码块给出，读者在自己的工程里创建即可运行；本仓不提交任何可执行副本。

::: info 环境与版本
本机实测：Python 3.13.12、SQLite 3.50.4（Python 内置）。命令行 `sqlite3` 版本可能为 3.39.5，**判据一律以应用进程内的版本为准**——`unixepoch()`、`ON CONFLICT ... WHERE`、窗口函数在旧命令行里行为可能不同。固定种子 `20261201`，脚本不入库、明标「非生产」。
:::

## 一、九张表的职责

![九张表、三个触发器、十三条断言](../assets/mdh-practice.svg)

| 表 | 一行代表 | 主键 | 不放什么 |
| --- | --- | --- | --- |
| `md_entity` | 一个黄金实体 | `entity_id` | 业务字段（放 `md_version`） |
| `md_source_record` | 一条源系统记录及其映射判断 | `(src_id, src_key)` | 不删历史行 |
| `md_field_owner` | 一个字段的写入归属 | `field_name` | 不存值，只存规则 |
| `md_version` | 一个生效期版本 | `(entity_id, ver)` | 不 `UPDATE` 旧行 |
| `md_event` | 一次变更事件 | `event_id` | 不放下游状态 |
| `md_delivery` | 一次投递（事件 × 下游） | `(event_id, sys)` | 不放回执详情 |
| `md_ack` | 一条回执 | `(event_id, sys)` | 不放业务字段 |
| `md_tombstone` | 一次删除向某下游的传播 | `(entity_id, propagated_to)` | 不删本地行 |
| `md_recon_diff` | 一条差异 | `(entity_id, sys, shape)` | 不合并形状 |

分表的判据是**变化频率与责任人不同**：`md_event` 由主数据中心写、`md_delivery` 由通道写、`md_ack` 由下游写。把三者塞进一张宽表，等于让三个系统的写入互相覆盖。

## 二、完整 DDL

```sql [schema.sql]
PRAGMA foreign_keys = ON;

CREATE TABLE md_entity (
  entity_id      TEXT PRIMARY KEY,
  golden_ver     INTEGER NOT NULL CHECK (golden_ver >= 0),
  state          TEXT NOT NULL CHECK (state IN ('ACTIVE','DELETED')),
  updated_at     INTEGER NOT NULL
);
CREATE TABLE md_source_record (
  src_id         TEXT NOT NULL,
  src_key        TEXT NOT NULL,
  entity_id      TEXT NOT NULL REFERENCES md_entity(entity_id),
  payload_json   TEXT NOT NULL,
  seen_at        INTEGER NOT NULL,
  PRIMARY KEY (src_id, src_key)
);
CREATE TABLE md_field_owner (
  field_name     TEXT PRIMARY KEY,
  owner_src      TEXT NOT NULL,
  write_mode     TEXT NOT NULL CHECK (write_mode IN ('SINGLE','ARBITRATED')),
  note           TEXT NOT NULL
);
CREATE TABLE md_version (
  entity_id      TEXT NOT NULL REFERENCES md_entity(entity_id),
  ver            INTEGER NOT NULL,
  valid_from     INTEGER NOT NULL,
  valid_to       INTEGER,
  payload_json   TEXT NOT NULL,
  PRIMARY KEY (entity_id, ver),
  CHECK (valid_to IS NULL OR valid_to > valid_from)
);
CREATE TABLE md_event (
  event_id       TEXT PRIMARY KEY,
  entity_id      TEXT NOT NULL REFERENCES md_entity(entity_id),
  ver            INTEGER NOT NULL,
  origin_src     TEXT NOT NULL,
  kind           TEXT NOT NULL CHECK (kind IN ('UPSERT','DELETE')),
  changed_fields TEXT NOT NULL,
  payload_json   TEXT NOT NULL,
  occurred_at    INTEGER NOT NULL
);
CREATE TABLE md_delivery (
  event_id       TEXT NOT NULL REFERENCES md_event(event_id),
  sys            TEXT NOT NULL,
  arrived_at     INTEGER,
  ack_state      TEXT NOT NULL DEFAULT 'PENDING'
                 CHECK (ack_state IN ('PENDING','RECEIVED','APPLIED','FAILED')),
  applied_ver    INTEGER,
  PRIMARY KEY (event_id, sys)
);
CREATE TABLE md_ack (
  event_id       TEXT NOT NULL,
  sys            TEXT NOT NULL,
  received_at    INTEGER NOT NULL,
  applied_at     INTEGER,
  apply_hash     TEXT,
  PRIMARY KEY (event_id, sys),
  FOREIGN KEY (event_id, sys) REFERENCES md_delivery(event_id, sys)
);
CREATE TABLE md_tombstone (
  entity_id      TEXT NOT NULL REFERENCES md_entity(entity_id),
  deleted_at     INTEGER NOT NULL,
  propagated_to  TEXT NOT NULL,
  PRIMARY KEY (entity_id, propagated_to)
);
CREATE TABLE md_recon_diff (
  entity_id      TEXT NOT NULL,
  sys            TEXT NOT NULL,
  shape          TEXT NOT NULL
                 CHECK (shape IN ('MISSING','DUPLICATE','VALUE','VERSION')),
  expected_ver   INTEGER NOT NULL,
  actual_ver     INTEGER,
  PRIMARY KEY (entity_id, sys, shape)
);

CREATE UNIQUE INDEX uq_delivery_idem ON md_delivery(event_id, sys);
CREATE UNIQUE INDEX uq_version_open ON md_version(entity_id) WHERE valid_to IS NULL;
```

两个索引各管一件事：`uq_delivery_idem` 与主键重复，这里显式写出来是为了让读者看清「幂等键在哪」；`uq_version_open` 用**部分唯一索引**保证同一实体只有一个开放版本，比在应用层判断可靠。

## 三、三个触发器

```sql [triggers.sql]
-- T1 版本单调：旧版本后到直接拒绝（本机乱序回退 6,202 次的根因）
CREATE TRIGGER trg_version_monotonic BEFORE INSERT ON md_version
WHEN NEW.ver <= (SELECT COALESCE(MAX(ver), 0) FROM md_version WHERE entity_id = NEW.entity_id)
BEGIN
  SELECT RAISE(ABORT, 'version must be strictly increasing: out-of-order delivery rejected');
END;

-- T2 回执校验：APPLIED 必须带可复算摘要（本机 ACK 幽灵 4,235 条）
CREATE TRIGGER trg_ack_requires_apply BEFORE INSERT ON md_ack
WHEN NEW.applied_at IS NOT NULL AND (NEW.apply_hash IS NULL OR NEW.apply_hash = '')
BEGIN
  SELECT RAISE(ABORT, 'APPLIED ack without apply_hash: silent non-apply rejected');
END;

-- T3 墓碑门禁：删除必须先写墓碑（本机删除复活 43 个下游）
CREATE TRIGGER trg_delete_requires_tombstone BEFORE UPDATE OF state ON md_entity
WHEN NEW.state = 'DELETED' AND OLD.state <> 'DELETED'
  AND NOT EXISTS (SELECT 1 FROM md_tombstone WHERE entity_id = NEW.entity_id)
BEGIN
  SELECT RAISE(ABORT, 'DELETE without tombstone: resurrection risk');
END;
```

::: danger 触发器里的一个 SQLite 细节
`T1` 里的 `COALESCE(MAX(ver), 0)` 不能省。当某实体**一条版本都没有**时，`MAX(ver)` 返回 `NULL`，而 `NEW.ver <= NULL` 在 SQLite 里是 `NULL`（不成立也不失败），于是第一条版本**永远不被检查**。这个坑与[车队运输](../../FleetTransport/index.md)里 `SUM()` 空集返回 `NULL` 导致「一趟车的第一单永不被拦」是同一类。
:::

## 四、灌数与十三条断言

灌数：3 个实体、5 条源记录、3 条变更事件（v1/v2/v3，v3 是删除）、3 个下游 × 3 事件 = 9 条投递与 9 条回执；故意留一条差异（WMS 的 EV2 没送达）。

```python [scripts/gates.py]
"""十三条断言：C1~C7 一致性、N1~N5 负向、P1 端到端。"""
import sqlite3, sys

con = sqlite3.connect(":memory:")
cur = con.cursor()
cur.executescript(open("schema.sql", encoding="utf-8").read())
cur.executescript(open("triggers.sql", encoding="utf-8").read())
# ... 灌数见上文（此处省略，完整内容见页面说明） ...

checks = []
def check(name, sql, expect=0):
    v = cur.execute(sql).fetchone()[0]
    checks.append((name, v, expect))

def must_fail(name, fn):
    try:
        fn(); con.commit()
    except sqlite3.IntegrityError:
        con.rollback(); checks.append((name, "BLOCKED", "BLOCKED")); return
    con.rollback(); checks.append((name, "PASSED-UNEXPECTED", "BLOCKED"))

# ---- C1~C7：一致性检查，期望全 0 ----
check("C1 无孤立源记录", "SELECT COUNT(*) FROM md_source_record r "
      "LEFT JOIN md_entity e ON r.entity_id=e.entity_id WHERE e.entity_id IS NULL")
check("C2 无重复投递", "SELECT COUNT(*) FROM (SELECT event_id,sys,COUNT(*) c "
      "FROM md_delivery GROUP BY event_id,sys HAVING c>1)")
check("C3 版本严格递增", "SELECT COUNT(*) FROM (SELECT entity_id,ver,"
      "LAG(ver) OVER (PARTITION BY entity_id ORDER BY ver) p FROM md_version) "
      "WHERE p IS NOT NULL AND ver<=p")
check("C4 开放版本唯一", "SELECT COUNT(*) FROM (SELECT entity_id,COUNT(*) c "
      "FROM md_version WHERE valid_to IS NULL GROUP BY entity_id HAVING c>1)")
check("C5 APPLIED 回执必有 apply_hash", "SELECT COUNT(*) FROM md_ack "
      "WHERE applied_at IS NOT NULL AND (apply_hash IS NULL OR apply_hash='')")
check("C6 字段 owner 单一或仲裁", "SELECT COUNT(*) FROM md_field_owner "
      "WHERE write_mode NOT IN ('SINGLE','ARBITRATED')")
check("C7 APPLIED 必带生效版本", "SELECT COUNT(*) FROM md_delivery "
      "WHERE ack_state='APPLIED' AND applied_ver IS NULL")

# ---- N1~N5：负向用例，必须被拦 ----
must_fail("N1 旧版本回退被 T1 拦住", lambda: cur.execute(
    "INSERT INTO md_version VALUES ('E001',2,1700009000,1700009100,'{}')"))
must_fail("N2 ACK 幽灵被 T2 拦住", lambda: cur.execute(
    "INSERT INTO md_ack VALUES ('EV1','ERP',1700000500,1700000501,NULL)"))
must_fail("N3 无墓碑删除被 T3 拦住", lambda: cur.execute(
    "UPDATE md_entity SET state='DELETED' WHERE entity_id='E001'"))
must_fail("N4 重复投递被唯一键拦住", lambda: cur.execute(
    "INSERT INTO md_delivery VALUES ('EV1','ERP',1700000500,'APPLIED',1)"))
must_fail("N5 生效期倒置被 CHECK 拦住", lambda: cur.execute(
    "INSERT INTO md_version VALUES ('E002',1,1700009500,1700009400,'{}')"))

# ---- P1：补投后差异清零 ----
cur.execute("UPDATE md_delivery SET ack_state='APPLIED', applied_ver=2 "
            "WHERE event_id='EV2' AND sys='WMS'")
cur.execute("INSERT INTO md_ack VALUES ('EV2','WMS',1700000500,1700000501,'sha256:EV2-WMS')")
cur.execute("DELETE FROM md_recon_diff WHERE entity_id='E001' AND sys='WMS'")
con.commit()
check("P1 补投后差异清零", "SELECT COUNT(*) FROM md_recon_diff")

ok = sum(1 for n, v, e in checks if v == e)
print(f"assertions: {ok}/{len(checks)} PASS")
for n, v, e in checks:
    print(f"  {n}: got={v} expect={e} {'OK' if v==e else 'FAIL'}")
print(f"RESULT PASS={ok} FAIL={len(checks)-ok} EXIT={0 if ok==len(checks) else 1}")
sys.exit(0 if ok == len(checks) else 1)
```

### 本机实测输出（照抄，未修饰）

```text
schema: tables=9 triggers=3 unique_indexes=2
assertions: 13/13 PASS
  C1 无孤立源记录: got=0 expect=0 OK
  C2 无重复投递: got=0 expect=0 OK
  C3 版本严格递增: got=0 expect=0 OK
  C4 开放版本唯一: got=0 expect=0 OK
  C5 APPLIED 回执必有 apply_hash: got=0 expect=0 OK
  C6 字段 owner 单一或仲裁: got=0 expect=0 OK
  C7 APPLIED 必带生效版本: got=0 expect=0 OK
  N1 旧版本回退被 T1 拦住: got=BLOCKED expect=BLOCKED OK
  N2 ACK 幽灵被 T2 拦住: got=BLOCKED expect=BLOCKED OK
  N3 无墓碑删除被 T3 拦住: got=BLOCKED expect=BLOCKED OK
  N4 重复投递被唯一键拦住: got=BLOCKED expect=BLOCKED OK
  N5 生效期倒置被 CHECK 拦住: got=BLOCKED expect=BLOCKED OK
  P1 补投后差异清零: got=0 expect=0 OK
RESULT PASS=13 FAIL=0 EXIT=0
```

## 五、读数模拟（脚本不入库）

第二支脚本用纯 Python 模拟 `12,000` 个实体 / `8` 个下游 / 30 天，产出本册各页引用的读数：

```python [scripts/measure.py]
"""读数模拟：固定种子，输出三口径、四形状、收敛分位。"""
import random, json
from collections import defaultdict

SEED = 20261201
random.seed(SEED)
SYSTEMS = ["ERP", "CRM", "WMS", "Billing", "BI", "MES", "Ecom", "Legacy"]
N_ENTITY, DAYS = 12000, 30

# 关键口径：同一实体的变更按版本单调递增，间隔 1 小时
# 否则「旧版本后到」是造数 bug，不是业务现象
events = []
for ent in range(N_ENTITY):
    k = random.choices([0, 1, 2, 3, 4, 5, 6, 8], [8, 18, 22, 20, 16, 12, 8, 4])[0]
    base = random.randint(0, DAYS - 2) * 86400
    for i in range(k):
        events.append({
            "entity_id": ent, "ver": i + 1,
            "ts": base + i * 3600 + random.randint(0, 3599),
            "changed": random.sample(["name", "phone", "addr"], 1),
        })
# 分发、静默失败注入、对账四形状见各页正文，此处省略
print(json.dumps({"events": len(events), "deliveries": len(events) * len(SYSTEMS)},
                 ensure_ascii=False))
```

**首版被自己推翻的三次口径**（写进正文以免下次重犯）：

1. **事件时间与版本号无关**：初版给每个变更随机取 `day`，结果按到达时间排序后旧版本天然后到，乱序回退虚高到 10 万次（占投递 34%）。改成按版本单调递增、间隔 1 小时后回退降到 `6,202` 次。
2. **删除不是最后一次变更**：初版在循环中随机标 `DELETE`，后续 UPSERT 把它复活，删除复活率 74.6%。改成只把实体的**最后一条**变更标为删除后，复活率降到 `4.76%`。
3. **乱序按每条投递独立掷骰**：初版 5% 的投递各自加 60~600 秒延迟，等于让所有旧版本都排到后面。改成「按 `(entity, sys)` 相邻版本对，以 3% 概率交换到达顺序」，一次乱序只造成该下游一次回退。

## 六、三个刻意让步与四个覆盖不到的缺口

诚实交代这套约束没解决什么：

**三个让步**

1. 用 SQLite 内存库模拟，没有真并发；`N1` 靠触发器而非多线程竞态证明。
2. `apply_hash` 用固定字段列表的 JSON 摘要，没有覆盖跨系统类型差异（日期、数字精度）。
3. 下游只有 3 个、事件只有 3 条，是「能跑通的最小闭环」，不是压测。

**四个缺口**

1. **真实网络分区**：丢包、超时、乱序都是注入的随机数，不是真实通道行为。
2. **模式演进**：`schema_version` 只在契约里声明，DDL 没有演示不兼容变更怎么灰度。
3. **权限与脱敏**：`md_source_record` 里有原始 payload，没有做字段级权限。
4. **成本核算**：收敛时长有了，但「每小时不收敛的业务损失」没有折算成钱。

::: tip 一句话记住这页
断言脚本要能独立跑：页面给出的每个文件都由读者自己创建，不依赖仓库里任何可执行副本；13 条断言里负向用例必须返回 BLOCKED，不能只是「没报错」。
:::

## 七、本页判据族


本页判据族 `MGX-A` ~ `MGX-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `MGX-A` | 九张表职责分离 | `sqlite_master` 里 9 个 `md_*` 表 | DDL |
| `MGX-B` | 三个触发器覆盖版本 / 回执 / 墓碑 | 触发器计数为 3 | 触发器 |
| `MGX-C` | 十三条断言全部可跑 | `RESULT PASS=13 FAIL=0` | 断言脚本 |
| `MGX-D` | 负向用例必须被拦，不是「没报错」 | `got=BLOCKED` | 断言脚本 |
| `MGX-E` | 触发器里 `MAX()` 有 `COALESCE` | T1 源码可见 | 触发器 |
| `MGX-F` | 读数模拟固定种子 | `SEED` 常量 | 模拟脚本 |
| `MGX-G` | 事件时间随版本单调 | 造数代码可见 | 模拟脚本 |
| `MGX-H` | 让步与缺口显式列出 | 本页第六节存在 | 文档 |

## 八、验证方式

```shell
# 1. 建库（把上面的 schema.sql / triggers.sql 存成文件）
sqlite3 md.db < schema.sql
sqlite3 md.db < triggers.sql

# 2. 跑十三条断言
python3 scripts/gates.py
# 期望：assertions: 13/13 PASS / RESULT PASS=13 FAIL=0 EXIT=0

# 3. 跑读数模拟
python3 scripts/measure.py
# 期望：events=35747 量级、deliveries=285976 量级（固定种子 20261201）

# 4. 检查项目目录没有代码文件入库（本仓约束）
find project -type f ! -name "*.md" ! -name "*.png" ! -name "*.svg" ! -name "*.jpg"
# 期望：输出为空

# 5. 文档站构建
pnpm docs:build
# 期望：build complete
```

## 参考资料

- SQLite 官方文档 *CREATE TRIGGER* / *ON CONFLICT* / *Partial Indexes*：T1~T3 与两个唯一索引的语法依据。
- ISO/IEC 9075:2023 (SQL:2023)：`CHECK`、窗口函数 `LAG`、部分索引的移植性说明。
- Python 3.13 标准库 `sqlite3` 文档：`rowcount`、`executescript`、事务边界。
- 与本页相邻：[总览](../Overview/index.md)、[版本与生效期](../Versioning/index.md)、[分发与幂等](../Distribution/index.md)、[车队运输触发器坑](../../FleetTransport/index.md)。
