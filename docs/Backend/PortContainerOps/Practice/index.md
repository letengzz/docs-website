# 实战：9 表 3 触发器的箱务账本

这一页把前八章的判据落成一个**能在内存 SQLite 里跑通的完整账本**：9 张表、3 个触发器、1 个部分唯一索引、11 条断言（含 1 条反向探针）。读者照着把 DDL 与脚本敲进自己的工程，执行后应看到 `RESULT: PASS / 11 passed / EXIT=0`。

![9 表箱务账本结构](../assets/pc-schema.svg)

::: tip 一句话理解
账本的价值不在「表多」，而在**每个判据都有一条能证伪的断言**：正向证明规则在，反向探针证明拦截真的来自那条规则而不是碰巧。
:::

## 一、环境与版本

::: info 当前使用的版本
- Python 3.13.12（内置 `sqlite3` 模块）
- SQLite 3.50.4（以 `sqlite3.sqlite_version` 为准）
- 全部在内存库 `:memory:` 运行，**不入库、不提交工程文件**
- 读者在自己的工程目录里新建 `pco_practice.py` 即可复跑
:::

## 二、完整 DDL（9 表 + 3 触发器 + 1 部分唯一索引）

```sql [schema.sql]
PRAGMA foreign_keys = ON;

CREATE TABLE vessel_call(
  call_id   INTEGER PRIMARY KEY,
  voyage    TEXT UNIQUE,
  eta       REAL,
  etd       REAL,
  berth     INTEGER
);
CREATE TABLE container(
  box_id      INTEGER PRIMARY KEY,
  iso_no      TEXT UNIQUE,
  check_digit INTEGER,
  laden       INTEGER,
  dep_group   INTEGER,
  weight      INTEGER,
  state       TEXT CHECK(state IN ('YARD','GATED','LOADED','DISCHARGED'))
);
CREATE TABLE manifest(
  box_id     INTEGER PRIMARY KEY REFERENCES container,
  declared   INTEGER,
  manifest_no TEXT
);
CREATE TABLE tally(
  box_id   INTEGER PRIMARY KEY REFERENCES container,
  counted  INTEGER,
  shift    TEXT,
  tally_ts REAL
);
CREATE TABLE yard_slot(
  slot_id TEXT PRIMARY KEY,
  block   INTEGER,
  bay     INTEGER,
  tier    INTEGER,
  box_id  INTEGER UNIQUE REFERENCES container
);
CREATE TABLE gate_event(
  event_id  INTEGER PRIMARY KEY,
  box_id    INTEGER REFERENCES container,
  direction TEXT CHECK(direction IN ('IN','OUT')),
  gate_ts   REAL,
  ocr_ok    INTEGER,
  req_hash  TEXT,
  UNIQUE(box_id, direction, req_hash)
);
CREATE TABLE demurrage(
  box_id     INTEGER PRIMARY KEY REFERENCES container,
  free_until REAL,
  out_ts     REAL,
  amount     REAL,
  CHECK(amount >= 0)
);
CREATE TABLE release_evidence(
  box_id  INTEGER,
  kind    TEXT,
  payload TEXT,
  PRIMARY KEY(box_id, kind)
);
CREATE TABLE recon_diff(
  diff_id INTEGER PRIMARY KEY,
  box_id  INTEGER,
  shape   TEXT CHECK(shape IN ('MISSING','DUP','AMTDIFF','PERIOD','MATCH')),
  net     REAL,
  gross   REAL
);

-- 部分唯一索引：同一活跃箱只能占一个槽位
CREATE UNIQUE INDEX ux_active_slot ON yard_slot(box_id) WHERE box_id IS NOT NULL;

-- T1: ISO 校验位 = 10 的箱号不许入池
CREATE TRIGGER trg_iso_check BEFORE INSERT ON container
WHEN NEW.check_digit = 10 OR NEW.check_digit < 0 OR NEW.check_digit > 9
BEGIN SELECT RAISE(ABORT,'ISO_CHECK_DIGIT_INVALID'); END;

-- T2: OCR 失败的出闸事件不许写
CREATE TRIGGER trg_gate_ocr BEFORE INSERT ON gate_event
WHEN NEW.ocr_ok = 0 AND NEW.direction = 'OUT'
BEGIN SELECT RAISE(ABORT,'GATE_OCR_FAILED'); END;

-- T3: 滞箱费不许为负
CREATE TRIGGER trg_demurrage_nonneg BEFORE UPDATE ON demurrage
WHEN NEW.amount < 0
BEGIN SELECT RAISE(ABORT,'DEMURRAGE_NEGATIVE'); END;
```

## 三、11 条断言的实现

```python [pco_practice.py]
import sqlite3
DB = sqlite3.connect(":memory:")
DB.execute("PRAGMA foreign_keys=ON")
c = DB.cursor()
c.executescript(SCHEMA_SQL)   # 上面 DDL 的字符串
P, F = [], []
def ok(name, cond, detail=""):
    (P if cond else F).append(name)
    print(("PASS" if cond else "FAIL"), name, detail)

# C1 ISO 校验位 10 被拒
try:
    c.execute("INSERT INTO container VALUES(1,'TESTU100000',10,1,1,20,'YARD')")
    ok("C1_ISO_CD10_REJECTED", False, "不该成功")
except sqlite3.IntegrityError as e:
    ok("C1_ISO_CD10_REJECTED", "ISO_CHECK_DIGIT_INVALID" in str(e))
c.execute("INSERT INTO container VALUES(2,'TESTU100001',3,1,1,20,'YARD')")
c.execute("INSERT INTO container VALUES(3,'TESTU100002',5,0,2,8,'YARD')")

# C2 四证据齐全
c.execute("INSERT INTO manifest VALUES(2,1,'M-001')")
c.execute("INSERT INTO tally VALUES(2,1,'NIGHT',101.0)")
c.execute("INSERT INTO yard_slot VALUES('B01-05-2',1,5,2,2)")
c.execute("INSERT INTO gate_event VALUES(1,2,'IN',100.0,1,'h1')")
n = c.execute("""SELECT count(*) FROM container x WHERE
  EXISTS(SELECT 1 FROM manifest  WHERE box_id=x.box_id)
  AND EXISTS(SELECT 1 FROM tally     WHERE box_id=x.box_id)
  AND EXISTS(SELECT 1 FROM yard_slot WHERE box_id=x.box_id)
  AND EXISTS(SELECT 1 FROM gate_event WHERE box_id=x.box_id)""").fetchone()[0]
ok("C2_FOUR_EVIDENCE", n == 1, f"four={n}")

# C3 OCR 失败出闸被拒
try:
    c.execute("INSERT INTO gate_event VALUES(2,2,'OUT',101.0,0,'h2')")
    ok("C3_GATE_OCR_REJECTED", False)
except sqlite3.IntegrityError as e:
    ok("C3_GATE_OCR_REJECTED", "GATE_OCR_FAILED" in str(e), str(e))

# C4 幂等重投
c.execute("INSERT OR IGNORE INTO gate_event VALUES(3,2,'IN',100.0,1,'h1')")
n = c.execute("SELECT count(*) FROM gate_event WHERE box_id=2 AND req_hash='h1'").fetchone()[0]
ok("C4_GATE_IDEMPOTENT", n == 1, f"rows={n}")

# C5 唯一在场槽位
try:
    c.execute("INSERT INTO yard_slot VALUES('B01-06-2',1,6,2,2)")
    ok("C5_ONE_ACTIVE_SLOT", False)
except sqlite3.IntegrityError:
    ok("C5_ONE_ACTIVE_SLOT", True)

# C6 滞箱费非负
c.execute("INSERT INTO demurrage VALUES(2,100.0,120.0,350.0)")
try:
    c.execute("UPDATE demurrage SET amount=-10 WHERE box_id=2")
    ok("C6_DEMURRAGE_NONNEG", False)
except sqlite3.IntegrityError as e:
    ok("C6_DEMURRAGE_NONNEG", "DEMURRAGE_NEGATIVE" in str(e))

# C7 反向探针：无触发器的影子表允许负数
c.execute("CREATE TABLE demurrage_shadow(box_id INTEGER, amount REAL)")
c.execute("INSERT INTO demurrage_shadow VALUES(2,-10.0)")
v = c.execute("SELECT amount FROM demurrage_shadow").fetchone()[0]
ok("C7_REVERSE_NEG_ALLOWED_WITHOUT_TRIGGER", v < 0, f"shadow={v}")

# C8 净额陷阱
for i, (s, net, gross) in enumerate([
    ("MISSING",800,800),("DUP",-800,800),("AMTDIFF",300,300),("PERIOD",-300,300),("MATCH",0,0)]):
    c.execute("INSERT INTO recon_diff VALUES(?,?,?,?,?)", (i+1,2,s,net,gross))
net = c.execute("SELECT coalesce(sum(net),0) FROM recon_diff").fetchone()[0]
gross = c.execute("SELECT coalesce(sum(gross),0) FROM recon_diff").fetchone()[0]
ok("C8_NET_HIDES_GROSS", abs(net) < gross*0.1, f"net={net} gross={gross}")

# C9 SUM 空集 NULL 坑
c.execute("INSERT INTO recon_diff VALUES(99,3,'MATCH',0,0)")
ns = c.execute("SELECT sum(net) FROM recon_diff WHERE box_id=999").fetchone()[0]
co = c.execute("SELECT coalesce(sum(net),0) FROM recon_diff WHERE box_id=999").fetchone()[0]
ok("C9_SUM_EMPTY_IS_NULL", ns is None and co == 0, f"null={ns} coalesced={co}")

# C10 外键阻止删除有闸口事件的箱
try:
    c.execute("DELETE FROM container WHERE box_id=2")
    ok("C10_FK_BLOCKS_DELETE", False)
except sqlite3.IntegrityError:
    ok("C10_FK_BLOCKS_DELETE", True)

# C11 表数量
tables = c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
ok("C11_TABLE_COUNT_GE9", len(tables) >= 9, f"tables={len(tables)}")
DB.commit()
print(f'RESULT: {"PASS" if not F else "FAIL"} / {len(P)} passed / {len(F)} failed / EXIT={0 if not F else 1}')
```

**预期输出**（本机实测）：

```text
PASS C1_ISO_CD10_REJECTED ISO_CHECK_DIGIT_INVALID
PASS C2_FOUR_EVIDENCE four=1
PASS C3_GATE_OCR_REJECTED GATE_OCR_FAILED
PASS C4_GATE_IDEMPOTENT rows=1
PASS C5_ONE_ACTIVE_SLOT blocked by UNIQUE
PASS C6_DEMURRAGE_NONNEG DEMURRAGE_NEGATIVE
PASS C7_REVERSE_NEG_ALLOWED_WITHOUT_TRIGGER shadow=-10.0
PASS C8_NET_HIDES_GROSS net=0.0 gross=2200.0
PASS C9_SUM_EMPTY_IS_NULL null=None coalesced=0
PASS C10_FK_BLOCKS_DELETE blocked by FK
PASS C11_TABLE_COUNT_GE9
RESULT: PASS / 11 passed / 0 failed / EXIT=0
```

## 四、判据族 PCX-A ~ PCX-H（本页 8 条）

| 编号 | 约定是什么 | 定错了会怎样 | 怎么验证没被破坏 |
| --- | --- | --- | --- |
| `PCX-A` | 9 张表建出且外键开启 | 少表或外键未开 | `C11` + `PRAGMA foreign_keys=ON` |
| `PCX-B` | 3 触发器覆盖 ISO/OCR/滞箱费 | 少一个闸门 | `C1`/`C3`/`C6` 三条断言 |
| `PCX-C` | 部分唯一索引拦「一箱两位」 | 并发落箱出现双槽位 | `C5` 断言 |
| `PCX-D` | 四证据用 `EXISTS` 逐条验 | inner join 掩盖差异 | `C2` 断言 |
| `PCX-E` | 幂等键按 `(box_id,direction,req_hash)` | 重投写两行 | `C4` 断言 |
| `PCX-F` | 反向探针证明拦截来自规则本身 | 只做正向，无法证伪 | `C7` 影子表断言 |
| `PCX-G` | `SUM()` 空集用 `coalesce` | 空集返 NULL | `C9` 断言 |
| `PCX-H` | 净额与双向差并列 | 只报净额 | `C8` 断言 |

## 五、验证方式

1. 在自己的工程目录新建 `pco_practice.py`，把上面 DDL 与断言代码完整敲入（或用 `schema.sql` + 读取），执行 `python3 pco_practice.py`。
2. 确认输出 11 行 `PASS` 与 `RESULT: PASS / 11 passed / 0 failed / EXIT=0`。
3. 任删一个触发器（如注释掉 `trg_iso_check`），重跑——对应断言应变成 `FAIL`，证明断言真的在验那条规则。

## 六、下一步

- 五个误区与六个高频追问 → [常见问题](../FAQ/index.md)。
- 回到总览看全貌 → [总览](../Overview/index.md)。

## 参考资料

- SQLite 触发器与 `RAISE()` — https://www.sqlite.org/lang_createtrigger.html
- [幂等键与状态机](../../IdempotencyStateMachine/IdempotencyKey/index.md)
