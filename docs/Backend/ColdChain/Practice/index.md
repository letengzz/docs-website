# 实战：九张表跑通一箱货的温度证据

这页给出可直接落地的完整 DDL、核心算法与 **14 条断言**。按「建库 → 装车 → 采样 → 偏差 → 签收 → 索赔 → 对账」顺序走一遍，每条断言都能在 `sqlite3 :memory:` 里复现。

::: info 运行环境
Python **3.13.12** + SQLite **3.50.4**（以应用进程版本为准），脚本在仓库外运行、不入库；命令用 `python3 /tmp/cc_practice.py` 执行，判据输出 `RESULT: PASS / EXIT=0`。命令行 `sqlite3` 版本可能是 3.39.5，**以应用进程版本为准**，否则 `RAISE(ABORT)` 与部分索引行为会不一致。
:::

## 一、完整 DDL（九表 + 三触发器 + 两索引）

![九张表围住一箱货](../assets/cc-er.svg)

```sql [schema.sql]
CREATE TABLE shipment(
  id TEXT PRIMARY KEY, lane TEXT NOT NULL, depart_at TEXT NOT NULL, arrive_at TEXT,
  state TEXT NOT NULL CHECK(state IN('PLANNED','IN_TRANSIT','RECEIVED','BLOCKED')),
  cargo_value REAL NOT NULL CHECK(cargo_value>=0), freight REAL NOT NULL CHECK(freight>=0)
);
CREATE TABLE cold_box(
  box_id TEXT PRIMARY KEY, shipment_id TEXT NOT NULL REFERENCES shipment(id),
  sku TEXT NOT NULL, lot TEXT NOT NULL, expiry_on TEXT NOT NULL,
  qty INTEGER NOT NULL CHECK(qty>0), value REAL NOT NULL CHECK(value>=0)
);
CREATE TABLE device(
  device_id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN('LOGGER','PROBE','GATEWAY')),
  placement TEXT NOT NULL CHECK(placement IN('DOOR','CORE','CARGO')),
  calib_on TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN('ACTIVE','EXPIRED'))
);
CREATE TABLE temp_sample(
  sample_id INTEGER PRIMARY KEY AUTOINCREMENT,
  shipment_id TEXT NOT NULL REFERENCES shipment(id), device_id TEXT NOT NULL REFERENCES device(device_id),
  at TEXT NOT NULL, at_device TEXT, at_server TEXT,
  celsius REAL NOT NULL CHECK(celsius BETWEEN -80 AND 60),
  source TEXT NOT NULL CHECK(source IN('LOCAL','API')),
  UNIQUE(shipment_id,device_id,at)
);
CREATE TRIGGER trg_sample_after_depart BEFORE INSERT ON temp_sample
WHEN NOT EXISTS (SELECT 1 FROM shipment s WHERE s.id=NEW.shipment_id AND NEW.at>=s.depart_at)
BEGIN SELECT RAISE(ABORT,'E_SAMPLE_BEFORE_DEPART'); END;
CREATE TABLE excursion(
  ex_id INTEGER PRIMARY KEY AUTOINCREMENT, shipment_id TEXT NOT NULL REFERENCES shipment(id),
  device_id TEXT NOT NULL, start_at TEXT NOT NULL, end_at TEXT NOT NULL,
  peak REAL NOT NULL, minutes INTEGER NOT NULL CHECK(minutes>=0),
  UNIQUE(shipment_id,device_id,start_at)
);
CREATE TABLE receipt(
  receipt_id TEXT PRIMARY KEY, shipment_id TEXT NOT NULL UNIQUE REFERENCES shipment(id),
  received_at TEXT NOT NULL, cargo_peak REAL NOT NULL,
  verdict TEXT NOT NULL CHECK(verdict IN('PASS','REJECT'))
);
CREATE TRIGGER trg_receipt_open_deviation AFTER INSERT ON receipt
WHEN NEW.verdict='REJECT'
BEGIN
  INSERT INTO deviation(case_id,shipment_id,kind,opened_at,decision,affected_qty)
  VALUES('DEV-'||NEW.shipment_id,NEW.shipment_id,'TEMP_EXCURSION',NEW.received_at,'PENDING',
    (SELECT COALESCE(SUM(qty),0) FROM cold_box WHERE shipment_id=NEW.shipment_id));
END;
CREATE TABLE deviation(
  case_id TEXT PRIMARY KEY, shipment_id TEXT NOT NULL UNIQUE REFERENCES shipment(id),
  kind TEXT NOT NULL, opened_at TEXT NOT NULL,
  decision TEXT NOT NULL CHECK(decision IN('PENDING','RELEASE','SCRAP')),
  affected_qty INTEGER NOT NULL CHECK(affected_qty>=0),
  released_qty INTEGER NOT NULL DEFAULT 0 CHECK(released_qty>=0),
  scrapped_qty INTEGER NOT NULL DEFAULT 0 CHECK(scrapped_qty>=0)
);
CREATE TRIGGER trg_deviation_conservation BEFORE UPDATE OF decision ON deviation
WHEN NEW.decision IN('RELEASE','SCRAP') AND NEW.released_qty+NEW.scrapped_qty <> NEW.affected_qty
BEGIN SELECT RAISE(ABORT,'E_DISPOSITION_NOT_CONSERVED'); END;
CREATE TABLE claim(
  claim_id TEXT PRIMARY KEY, shipment_id TEXT NOT NULL UNIQUE REFERENCES shipment(id),
  amount REAL NOT NULL, cap REAL NOT NULL, state TEXT NOT NULL CHECK(state IN('DRAFT','PAID','REJECTED'))
);
CREATE TABLE recon_diff(
  diff_id INTEGER PRIMARY KEY AUTOINCREMENT, shipment_id TEXT NOT NULL REFERENCES shipment(id),
  shape TEXT NOT NULL CHECK(shape IN('MISSING','DUP','MISATTRIB','DRIFT')),
  delta REAL NOT NULL, at TEXT NOT NULL,
  UNIQUE(shipment_id,shape,at)
);
CREATE INDEX idx_sample_ship_at ON temp_sample(shipment_id,at);
CREATE INDEX idx_box_fefo ON cold_box(shipment_id,expiry_on);
```

**三道触发器的分工**：第一道拦「发车前的采样」；第二道在拒收时自动开偏差案；第三道拦「处置数量不守恒」。三者都不是业务计算，而是**写入时的硬门**。

## 二、种子数据

```sql [seed.sql]
INSERT INTO shipment VALUES('S1','华东-华北','2026-12-05 06:00',NULL,'IN_TRANSIT',800000.00,8000.00);
INSERT INTO shipment VALUES('S2','华南-华中','2026-12-05 08:00',NULL,'IN_TRANSIT',90000.00,6000.00);
INSERT INTO cold_box VALUES('B1','S1','SKU-A','L-2601','2027-03-31',4,48000.00);
INSERT INTO cold_box VALUES('B2','S1','SKU-B','L-2512','2026-12-28',6,72000.00);
INSERT INTO cold_box VALUES('B3','S2','SKU-C','L-2602','2027-06-30',5,90000.00);
INSERT INTO device VALUES('D-DOOR','LOGGER','DOOR','2026-11-01','ACTIVE');
INSERT INTO device VALUES('D-CORE','PROBE','CORE','2026-11-01','ACTIVE');
INSERT INTO device VALUES('D-API','GATEWAY','CARGO','2026-11-01','ACTIVE');
```

两箱同运单效期不同：`B1` 是 `2027-03-31`、`B2` 是 `2026-12-28`。**FEFO 会先出 `B2`，FIFO 会先出 `B1`**——`C12` 用这两个真实批次证明顺序不同。

## 三、核心算法一：MKT 与双向对账

```python [mkt.py]
import math
DH, R = 83140.0, 8.314
temps = [5.0, 5.0, 5.0, 5.0, 12.0, 5.0]
mean = sum(temps) / len(temps)
s = sum(math.exp(-DH / (R * (t + 273.15))) for t in temps)
mkt = -DH / (R * math.log(s / len(temps))) - 273.15
# mean=6.167, mkt=6.650, diff=0.483
```

```sql [recon.sql]
SELECT SUM(delta) net, SUM(ABS(delta)) gross FROM recon_diff WHERE shipment_id='S1';
-- net=70.00, gross=190.00, exposed=36.84%
```

**注意 `SUM()` 在空集上返回 `NULL` 而不是 `0`**：所有对账聚合都要 `COALESCE(SUM(...),0)`，否则第一行差异插入前报表会显示空白而不是 0。

## 四、核心算法二：FEFO 与责任上限

```sql [fefo_claim.sql]
SELECT lot FROM cold_box WHERE shipment_id='S1' ORDER BY expiry_on;
-- ['L-2512', 'L-2601']
SELECT lot FROM cold_box WHERE shipment_id='S1' ORDER BY box_id;
-- ['L-2601', 'L-2512']

SELECT cargo_value, freight, freight*3 AS cap FROM shipment WHERE id='S1';
-- cargo_value=800,000.00, freight=8,000.00, cap=24,000.00, gap=97.00%
```

本机全样本口径是 `97.60%`（货值 220,011,069.20 / 运费 1,760,088.55 / 上限 5,280,265.66）；这里单运是 `97.00%`，**两个分母不同，如实并存不覆盖**。

## 五、可复制的断言脚本

完整脚本约 150 行，本节给出结构与关键片段；读者按下列顺序在 `/tmp/cc_practice.py` 落地后一次运行：

1. `sqlite3.connect(':memory:')` 并执行上文 `schema.sql`；
2. 插入 `seed.sql`；
3. `C1` 数表、`C2` 数触发器；
4. 插入 5 条采样，`C3` 重放重复采样、`C4` 插入发车前采样；
5. 插入偏差段，`C5` 核对 35 分钟；
6. 插入 `REJECT` 签收，`C6` 核对自动开案、`C7` 反例守恒、`C8` 正例守恒；
7. `C9` 核对三倍上限、`C10` 重复索赔；
8. 插入四类差异，`C11` 核对 net/gross；
9. `C12` 核对 FEFO 与 FIFO、`C13` 核对 MKT；
10. `C14_REVERSE` 删除开案触发器后插入第二次拒收，确认不再自动开案。

```python [probe.py]
def must_fail(sql, label):
    try:
        DB.execute(sql); DB.commit()
        print(f'FAIL {label}: expected rejection but succeeded')
        return False
    except sqlite3.IntegrityError as e:
        print(f'PASS {label}: rejected ({e})')
        return True
```

**反向探针的意义**：`C14_REVERSE` 不验证「开案成功」，而验证「删掉触发器后开案不再发生」。如果不开这个探针，就算触发器根本没生效，`C6` 也可能因为别处恰好写了开案逻辑而过。

## 六、本机实测输出

```text [practice-output.txt]
PASS C1: tables=9 (expect 9)
PASS C2: triggers=3 (expect 3)
PASS C3: rejected (UNIQUE constraint failed: temp_sample.shipment_id, temp_sample.device_id, temp_sample.at)
PASS C4: rejected (E_SAMPLE_BEFORE_DEPART)
PASS C5: open 35 min = (06:45-06:10)
PASS C6: ('DEV-S1', 10, 'PENDING')
PASS C7: rejected (E_DISPOSITION_NOT_CONSERVED)
PASS C8: ('RELEASE', 6, 4)
PASS C9: cap=freight*3=24,000.00 (freight=8,000.00), cargo_value=800,000.00, gap=97.00%
PASS C10: rejected (UNIQUE constraint failed: claim.shipment_id)
PASS C11: net=70.00 gross=190.00 exposed=36.84%
PASS C12: FEFO=['L-2512', 'L-2601'] FIFO=['L-2601', 'L-2512'] (different first lot)
PASS C13: MKT=6.650 > mean=6.167 diff=0.483
PASS C14_REVERSE: after dropping trigger, S2 REJECT opened no deviation (count=1)
RESULT: PASS
EXIT=0
```

::: danger 三个真踩过的坑
1. **触发器引用尚未建的表**：`trg_receipt_open_deviation` 的 SQL 体里引用 `deviation`，而 `deviation` 表在触发器之后创建。SQLite 允许这样做（触发器只在执行时解析表名），但**换到 MySQL / PostgreSQL 会直接建触发器失败**——迁移时必须调整建表顺序。
2. **`SUM()` 空集返回 `NULL`**：`NULL > cap` 不成立，第一行差异永远不拦。所有聚合都加 `COALESCE`。
3. **`DROP INDEX sqlite_autoindex_*` 不被允许**：`UNIQUE` 约束创建的自动索引不能用 `DROP INDEX` 删除。反向探针要建一张没有唯一键的对照表，而不是试图删掉系统索引。
:::

::: tip 一句话记住这页
**九张表里真正值钱的是三道触发器**——它们把「看起来合理但算错了」的写入挡在数据库之外，构建和单元测试都不会替你发现。
:::

## 七、与其他专题的分工

| 专题 | 那册 | 本册 |
| --- | --- | --- |
| [IdempotencyStateMachine](../../IdempotencyStateMachine/index.md) | 幂等键通用设计 | `UNIQUE(shipment_id,device_id,at)` 落点 |
| [EventSourcing](../../EventSourcing/index.md) | 事件溯源通用机制 | 采样只追加不删除 |
| [Ledger](../../Ledger/index.md) | 借贷分录 | 责任上限与双向对账 |

## 八、本页判据族

本页判据族 `COX-A` ~ `COX-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `COX-A` | 九表建成 | `C1` 输出 9 | DDL |
| `COX-B` | 三触发器建成 | `C2` 输出 3 | DDL |
| `COX-C` | 重复采样被拒 | `C3` UNIQUE | 表结构 |
| `COX-D` | 发车前采样被拒 | `C4` RAISE | 触发器 |
| `COX-E` | 偏差自动开案 | `C6` 输出 DEV-S1 | 触发器 |
| `COX-F` | 处置守恒 | `C7` 拒 / `C8` 过 | 触发器 |
| `COX-G` | 对账双向 | `C11` net 70 / gross 190 | 查询 |
| `COX-H` | 反向探针成立 | `C14_REVERSE` count=1 | 测试脚本 |

## 九、验证方式

1. 按上文 `schema.sql` 与 `seed.sql` 在自己工程里建库；
2. 把脚本落到 `/tmp/cc_practice.py` 并运行 `python3 /tmp/cc_practice.py`；
3. 确认输出 `RESULT: PASS` 与 `EXIT=0`，且 14 条断言全 PASS；
4. 故意把 `trg_deviation_conservation` 注释掉再跑一次，确认 `C7` 变成 FAIL——证明门真的在拦。

## 参考资料

- SQLite 3.50.4 文档：`CREATE TRIGGER`、`RAISE()`、`UNIQUE` 约束与自动索引。
- USP <1079>：MKT 计算参数。
