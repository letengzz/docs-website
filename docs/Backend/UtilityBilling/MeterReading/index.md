# 抄表：估抄、换表与更正留痕

抄表是把物理底数翻译成系统记录的那一步。这页写清三种来源（远程 / 人工 / 估抄）、换表分段算法、以及为什么更正必须留痕而不是覆盖。

## 一、三种抄表来源

| 来源 | 编码 | 特点 | 本册占比 |
| --- | --- | --- | --- |
| 远程自动集抄 | `REMOTE` | 粒度细、无人工误差、需通信 | 多数 |
| 人工入户抄表 | `MANUAL` | 成本高、可核对实际情况 | 少数 |
| 估抄 | `ESTIMATED` | 用上月值 + 估计，不进门 | `6.23%` |

估抄 `3,591 / 57,600` 次，绝对偏差均值 `1.365` 吨、相对偏差均值 `11.98%`、系统偏差 `+0.137` 吨。

![估抄与追平：偏差不会消失，只会换一期出现](../assets/ub-estimate.svg)

## 二、估抄追平：偏差换一期出现

当期估抄系统偏差 `+490.78` 吨，下一期若全部追平，反向校正是 `−490.78` 吨。但账期切点不同，校正落在**另一张账单**上：

- 当期：客户少收（`490.78` 吨对应的金额）；
- 下期：客户多收同额，看到「这个月怎么突然多了」；
- 累计：两期总额对，但每期都不对。

::: danger 估抄的三个坑
1. **估抄不留标记**：`estimated=0` 掩盖真实来源。正确：`estimated=1` 且 `source='ESTIMATED'` 双标记。
2. **估抄偏差当期抹平**：把估抄值当实抄值直接计费。正确：单独记 `qty_est`，下期出账时反冲。
3. **追平落当期**：当期少收又当期补收，客户看不出问题。正确：追平落下一账期，并在账单上注明「上期估抄调整」。
:::

## 三、换表分段算法

换表当月要做三件事：

1. 旧表读到止码，记 `removed_on`；
2. 新表从起码起，记 `install_on`；
3. 本期用量 = 旧表段 + 新表段，两段分别算差再相加。

```sql [reading-schema.sql]
CREATE TABLE reading(
  read_id INTEGER PRIMARY KEY,
  meter_id TEXT NOT NULL REFERENCES meter(meter_id),
  period TEXT NOT NULL, read_at TEXT NOT NULL,
  prev_idx REAL NOT NULL,
  curr_idx REAL NOT NULL CHECK(curr_idx >= prev_idx),
  estimated INTEGER NOT NULL DEFAULT 0 CHECK(estimated IN(0,1)),
  source TEXT NOT NULL CHECK(source IN('REMOTE','MANUAL','ESTIMATED')),
  UNIQUE(meter_id, period)
);
```

`CHECK(curr_idx >= prev_idx)` 拦下的是「直接把新表起码 0 填进旧表记录的上一期」这种错误插入，但**正确的换表算法必须落在分段上**，不是靠 CHECK 兜底。

## 四、更正留痕：触发器记录旧值新值

```sql [reading-log.sql]
CREATE TABLE reading_log(
  log_id INTEGER PRIMARY KEY, meter_id TEXT NOT NULL,
  period TEXT NOT NULL, old_curr REAL, new_curr REAL,
  op TEXT NOT NULL, at TEXT NOT NULL
);
CREATE TRIGGER trg_reading_update AFTER UPDATE OF curr_idx ON reading
BEGIN
  INSERT INTO reading_log(meter_id,period,old_curr,new_curr,op,at)
  VALUES(OLD.meter_id,OLD.period,OLD.curr_idx,NEW.curr_idx,'CORRECT',datetime('now'));
END;
```

实测：把读数从 15 改到 16，`reading_log` 增 1 行，旧值 15、新值 16。账单一旦出具，金额还要冻结：

```sql
CREATE TRIGGER trg_bill_amount_frozen BEFORE UPDATE OF amount ON bill
WHEN OLD.state='PAID'
BEGIN SELECT RAISE(ABORT,'E_AMOUNT_FROZEN'); END;
```

## 五、本页判据族

本页判据族 `UBM-A` ~ `UBM-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `UBM-A` | 三种来源分列 | `source` CHECK 三值 | 抄表模型 |
| `UBM-B` | 估抄独立标记 | `estimated=1` 可查 3,591 条 | 抄表模型 |
| `UBM-C` | 估抄偏差给出绝对与相对 | 1.365 吨 / 11.98% 两数 | 读数节 |
| `UBM-D` | 追平落下一账期 | 文字说明 + `qty_est` 字段 | 追平节 |
| `UBM-E` | 底数单调有 CHECK | `CHECK(curr_idx>=prev_idx)` | 表约束 |
| `UBM-F` | 换表分两段算 | 公式两段相加 | 换表节 |
| `UBM-G` | 更正留痕有触发器 | `trg_reading_update` 写入 log | 留痕节 |
| `UBM-H` | 已付金额冻结 | `trg_bill_amount_frozen` 拒绝 | 留痕节 |

## 六、验证方式

1. 插入 `prev_idx=12000, curr_idx=0` 的记录，确认被 `CHECK` 拒绝；
2. 按换表分段算法算 `20 + 15 = 35` 吨，确认不是负数；
3. `UPDATE reading SET curr_idx=16`，确认 `reading_log` 增 1 行；
4. 已付账单 `UPDATE amount`，确认报 `E_AMOUNT_FROZEN`。

## 参考资料

- SQLite 3.50.4 文档：`CREATE TRIGGER`、`RAISE()`。
- 城镇供水管网计量与抄表技术规范。
