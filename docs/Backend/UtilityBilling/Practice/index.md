# 实战：九张表跑通一笔账

这页给出可直接落地的完整 DDL、核心算法与 **12 条断言**。按「建库 → 装表 → 抄表 → 计价 → 出账 → 收费 → 对账」顺序走一遍，每条断言都能在 `sqlite3 :memory:` 里复现。

::: info 运行环境
Python **3.13.12** + SQLite **3.50.4**（以应用进程版本为准），脚本在仓库外运行、不入库；命令用 `python3 /tmp/ub_practice.py` 执行，判据输出 `RESULT: PASS / EXIT=0`。
:::

## 一、完整 DDL（九表 + 两触发器 + 三索引）

```sql [schema.sql]
CREATE TABLE household(
  hid INTEGER PRIMARY KEY, name TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN('ACTIVE','CLOSED'))
);
CREATE TABLE meter(
  meter_id TEXT PRIMARY KEY, hid INTEGER NOT NULL REFERENCES household(hid),
  kind TEXT NOT NULL CHECK(kind IN('WATER','ELEC','GAS')),
  install_on TEXT NOT NULL, removed_on TEXT,
  multiplier REAL NOT NULL DEFAULT 1 CHECK(multiplier > 0)
);
CREATE TABLE reading(
  read_id INTEGER PRIMARY KEY, meter_id TEXT NOT NULL REFERENCES meter(meter_id),
  period TEXT NOT NULL, read_at TEXT NOT NULL,
  prev_idx REAL NOT NULL, curr_idx REAL NOT NULL CHECK(curr_idx>=prev_idx),
  estimated INTEGER NOT NULL DEFAULT 0 CHECK(estimated IN(0,1)),
  source TEXT NOT NULL CHECK(source IN('REMOTE','MANUAL','ESTIMATED')),
  UNIQUE(meter_id, period)
);
CREATE TABLE reading_log(
  log_id INTEGER PRIMARY KEY, meter_id TEXT NOT NULL, period TEXT NOT NULL,
  old_curr REAL, new_curr REAL, op TEXT NOT NULL, at TEXT NOT NULL
);
CREATE TRIGGER trg_reading_update AFTER UPDATE OF curr_idx ON reading
BEGIN
  INSERT INTO reading_log(meter_id,period,old_curr,new_curr,op,at)
  VALUES(OLD.meter_id,OLD.period,OLD.curr_idx,NEW.curr_idx,'CORRECT',datetime('now'));
END;
CREATE TABLE tariff(
  tariff_id TEXT PRIMARY KEY, kind TEXT NOT NULL,
  tier_upto REAL NOT NULL, price REAL NOT NULL, valid_from TEXT NOT NULL,
  UNIQUE(kind, tier_upto, valid_from)
);
CREATE TABLE bill(
  bill_id INTEGER PRIMARY KEY, hid INTEGER NOT NULL, period TEXT NOT NULL,
  kind TEXT NOT NULL, qty REAL NOT NULL CHECK(qty>=0),
  amount REAL NOT NULL, state TEXT NOT NULL CHECK(state IN('DUE','PAID','VOID')),
  due_on TEXT NOT NULL, paid_on TEXT, UNIQUE(hid, period, kind)
);
CREATE TRIGGER trg_bill_amount_frozen BEFORE UPDATE OF amount ON bill
WHEN OLD.state='PAID'
BEGIN SELECT RAISE(ABORT,'E_AMOUNT_FROZEN'); END;
CREATE TABLE payment(
  pay_id TEXT PRIMARY KEY, hid INTEGER NOT NULL, amount REAL NOT NULL,
  paid_at TEXT NOT NULL, alloc TEXT NOT NULL
);
CREATE TABLE recon_diff(
  diff_id INTEGER PRIMARY KEY, hid INTEGER NOT NULL, period TEXT NOT NULL,
  shape TEXT NOT NULL CHECK(shape IN('MISSING','DUP','AMOUNT','PERIOD')),
  delta REAL NOT NULL, note TEXT, UNIQUE(hid, period, shape)
);
CREATE INDEX idx_reading_meter_period ON reading(meter_id,period);
CREATE INDEX idx_bill_hid_period ON bill(hid,period);
CREATE INDEX idx_recon_shape ON recon_diff(shape);
```

![数据模型：九个表怎么围住「一户一份账单」](../assets/ub-er.svg)

## 二、核心算法：阶梯累进

```python [tariff.py]
def tier_amount(con, kind, qty, valid_from):
    rows = con.execute(
        "SELECT tier_upto,price FROM tariff WHERE kind=? AND valid_from<=? ORDER BY tier_upto",
        (kind, valid_from)).fetchall()
    amt, prev = 0.0, 0.0
    for cap, price in rows:
        if qty > prev:
            amt += (min(qty, cap) - prev) * price; prev = cap
        if qty <= cap: break
    return round(amt, 2)
# 15 吨 = 12*2.50 + 3*3.50 = 40.50
```

## 三、12 条断言与实测输出

本机跑出的真实输出（复制自终端）：

```text [assertions.txt]
=== 公共事业计费 Practice 断言 ===
C1 阶梯15吨=40.5
C2 一口价=52.50 多收=12.00
  C3 负用量被拦: PASS (CHECK constraint failed: curr_idx>=prev_idx)
C4 分段换表后用量=15.0
C5 更正留痕条数=1
C6 估抄标记=1
  C7 账单重复被拦: PASS (UNIQUE constraint failed: bill.hid, bill.period, bill.kind)
C8 逾期1天滞纳金=0.25 逾期30天=7.50
C9 销账顺序=[(1, 30.0), (2, 40.5), (3, 29.5)]
  C10 已付金额冻结: PASS (E_AMOUNT_FROZEN)
C11 净额=0.0 双向绝对=60.0 净额暴露=0.0%
C12 反向探针: 无唯一键写入重复行=2 (证明是 UNIQUE 在拦,不是 CHECK)

RESULT: PASS / EXIT=0
```

## 四、反向探针：C12 为什么重要

`C7` 证明「重复账单被拦」，但拦它的可能是 `UNIQUE`，也可能是别的约束。`C12` 建一张**没有唯一键**的对照表 `bill_nounique`，插入两条相同的 `(hid, period, kind)`，确认能写入 2 行 —— 这才证明 `C7` 的拦截确实来自 `UNIQUE(hid, period, kind)`。

::: danger 两条方言坑
1. **SQLite 不能 `DROP` UNIQUE 的隐式索引**：`DROP INDEX sqlite_autoindex_bill_1` 报 `index associated with UNIQUE ... cannot be dropped`。正确：用对照表做反向探针，不要试图删索引。
2. **`SUM()` 空集返回 `NULL`**：`SELECT sum(delta) FROM recon_diff WHERE ...` 在没有差异的月份返回 `NULL` 而不是 0， comparisons 全部失效。正确：`COALESCE(sum(delta), 0)`。
:::

## 五、本页判据族

本页判据族 `UBX-A` ~ `UBX-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `UBX-A` | 九表 DDL 完整 | 9 个 CREATE TABLE | 表结构 |
| `UBX-B` | 两触发器齐全 | reading_log + 金额冻结 | 触发器 |
| `UBX-C` | 阶梯算法只对超出部分 | 40.5 断言 | 算法节 |
| `UBX-D` | 负用量被 CHECK 拦 | C3 PASS | 断言输出 |
| `UBX-E` | 换表分段正确 | C4 = 15.0 | 断言输出 |
| `UBX-F` | 更正留痕 | C5 = 1 | 断言输出 |
| `UBX-G` | 反向探针证明 UNIQUE | C12 = 2 行 | 断言输出 |
| `UBX-H` | 12 条全 PASS 退出 0 | RESULT 行 | 断言输出 |

## 六、验证方式

1. 把上文 `schema.sql` 存盘，用 `sqlite3 :memory:` 读入；
2. 按断言顺序插入数据，确认 C1~C12 全部 PASS；
3. 单独删除 `UNIQUE(hid,period,kind)` 约束，确认重复账单可以写入（反向探针）。

## 参考资料

- SQLite 3.50.4 文档：`CREATE TRIGGER`、`RAISE()`、`UNIQUE`、`COALESCE`。
- Python 3.13 文档：`sqlite3` 模块 `:memory:` 连接。
