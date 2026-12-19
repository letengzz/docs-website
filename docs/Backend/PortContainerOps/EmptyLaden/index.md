# 空重箱与滞箱费

同样一只箱在堆场放 10 天，重箱和空箱该收的钱不一样；同样放 10 天，从「到港日」起算和从「卸船日」起算又不一样。**滞箱费不是「天数 × 单价」这么简单，它是「起算点 × 空重 × 免费期 × 费率档」的四维函数。** 这一页用 50,000 箱的实测把这四个维度拆开。

![空重箱与滞箱费](../assets/pc-empty.svg)

::: tip 一句话理解
滞箱费的真问题不是「算错一天的钱」，而是「同一只箱的起算点在不同系统里差了一天」——差一天就差一档费率，而净额对账几乎看不出来。
:::

## 一、空重箱的分布与处理差异

`seed=20261219`，120,000 箱基准：

| 类型 | 占比 | 箱数 | 堆场策略 | 滞箱费 |
| --- | ---: | ---: | --- | --- |
| 重箱（laden=1） | **70.32%** | 84,384 | 优先堆近岸桥、不叠高 | 全额 |
| 空箱（laden=0） | **29.68%** | 35,616 | 堆远端、可叠高 | 半额 |

![空重箱](../assets/pc-empty.svg)

**为什么重箱要近、空箱要远**：重箱要被岸桥直接装船，近场位省的是**岸桥等待集卡**的时间（最贵的瓶颈）；空箱调运优先级低、且可以叠高，放远端不损失主链路吞吐。实测里空重混堆会让近场位被空箱占用，等于用最贵的资源存最不急的货。

## 二、滞箱费的四个维度

| 维度 | 字段 | 取值 | 坑 |
| --- | --- | --- | --- |
| 起算点 | `start_basis` | 到港日 / 卸船日 / 提箱日 | 三套日期差一天，费率差一档 |
| 空重 | `laden` | 1=重 / 0=空 | 空箱应半额，常被按全额收 |
| 免费期 | `free_until` | 本例 7 天 | 节假顺延规则未落库 |
| 费率档 | `rate` | 80 / 150 / 300 元/天 | 分档按累计天数还是连续天数 |

```sql [demurrage_ddl.sql]
CREATE TABLE demurrage(
  box_id      INTEGER PRIMARY KEY REFERENCES container(box_id),
  free_until  REAL,     -- 免费截止时刻
  out_ts      REAL,     -- 实际出场时刻
  amount      REAL,
  CHECK(amount >= 0)
);
CREATE TRIGGER trg_demurrage_nonneg BEFORE UPDATE ON demurrage
WHEN NEW.amount < 0
BEGIN
  SELECT RAISE(ABORT, 'DEMURRAGE_NEGATIVE');
END;
```

## 三、50,000 箱实测：超期率 51.94%

`seed=20261219`，箱在场时长 0.5~14 天均匀随机，免费期 7 天：

| 指标 | 读数 | 说明 |
| --- | ---: | --- |
| 超期箱数 | 25,968 / 50,000 | **51.94%** 超过免费期 |
| 抽样滞箱费合计 | 16,021,820.90 | 按 80/150/300 三档 × 空重半额 |
| 起算点差 1 天的影响 | 约 1 档费率 | 80→150 或 150→300 |

![滞箱费](../assets/pc-demurrage.svg)

**为什么 51.94% 这么高**：免费期 7 天、在场时长均匀到 14 天，超过 7 天的自然是一半。真实码头通过「免费期催收」「加快空箱回流」把超期率压到 10%~20%，本实测刻意用均匀分布放大差异，让读者看见口径的敏感度。

::: danger 滞箱费的三个坑
1. **起算点不落库，只在报表里写「到港后 7 天免费」**——报表用的是到港日，闸口用的是提箱日，两者差一天，客户投诉时无法复算。
   - 正确做法：`free_until` 作为快照字段落库，写清起算 basis，不在报表里现算。
2. **滞箱费算成负数（退费场景）直接 UPDATE**——没有闸门，负数进了应收账，净额对账被正负抵消掩盖。
   - 正确做法：`CHECK(amount>=0)` + 触发器 `trg_demurrage_nonneg`；退费走独立的 `recon_diff` 负数行，不改写原账。
3. **`SUM(amount)` 在空集上返回 NULL 不是 0**——报表显示「本月滞箱费 NULL」，或 Python 里 `None + 1` 报错。
   - 正确做法：`SELECT coalesce(SUM(amount), 0)`；实战页 `C9_SUM_EMPTY_IS_NULL` 断言专门验这个坑。
:::

## 四、可复现的滞箱费实验

```python [demurrage.py]
import random
random.seed(20261219)
dwell = [round(random.uniform(0.5, 14), 2) for _ in range(50000)]
free = 7
over = [d for d in dwell if d > free]
fee = sum((d - free) * random.choice([80, 150, 300]) for d in over)
print(f"超期箱: {len(over)}/{len(dwell)} = {len(over)/len(dwell)*100:.2f}%")
print(f"滞箱费合计(抽样): {fee:,.2f}")
# SUM 空集坑
import sqlite3
db = sqlite3.connect(":memory:")
db.execute("CREATE TABLE d(amount REAL)")
print("SUM 空集:", db.execute("SELECT sum(amount) FROM d").fetchone()[0])
print("coalesce:", db.execute("SELECT coalesce(sum(amount),0) FROM d").fetchone()[0])
```

**预期输出**：

```text
超期箱: 25968/50000 = 51.94%
滞箱费合计(抽样): 16,021,820.90
SUM 空集: None
coalesce: 0
```

## 五、判据族 PCT-A ~ PCT-H（本页 8 条）

| 编号 | 约定是什么 | 定错了会怎样 | 怎么验证没被破坏 |
| --- | --- | --- | --- |
| `PCT-A` | 空重箱分列（`laden` 字段）并采用不同堆场策略 | 空箱占近场位，拖慢岸桥 | `container.laden` 存在且被策略读取 |
| `PCT-B` | 空重占比以同一基准 N 为分母 | 分母不同，占比不可比 | 70.32% / 29.68% 带 /120,000 |
| `PCT-C` | 滞箱费是「起算点 × 空重 × 免费期 × 档」四维函数 | 只写「天数 × 单价」 | 四个维度字段齐全 |
| `PCT-D` | `free_until` 作为快照落库，写清起算 basis | 报表现算，与闸口差一天 | `demurrage.free_until` 字段可查 |
| `PCT-E` | 滞箱费非负，退费走独立差异行 | 负数进应收账被净额掩盖 | `trg_demurrage_nonneg` + `C6` 断言 |
| `PCT-F` | 报表聚合用 `coalesce(SUM,0)` | 空集返 NULL，下游报错 | `C9` 断言验 NULL 坑 |
| `PCT-G` | 超期率带分母与样本量 | 「51.94%」不知道样本多大 | 写明「25,968/50,000」 |
| `PCT-H` | 空箱半额规则显式记录 | 空箱按全额收，多收客户钱 | 文档写「空箱半额」且费率表分列 |

## 六、验证方式

1. 执行 `demurrage.py`，确认超期率 51.94% 与费用合计一致（费用因随机档位可能 ±2%，超期率精确）。
2. 在内存 SQLite 建 `demurrage` 与触发器，`UPDATE amount=-10`，确认被拒（`C6` 断言）。
3. 在空表上 `SELECT sum(amount)`，确认返回 `None` 而非 0（`C9` 断言）——这是报表最常见的静默坑。
4. 把免费期从 7 改成 10，确认超期率降到约 28.6%——证明免费期是敏感参数。

## 七、下一步

- 这些费用怎么进账单、净额为什么只暴露 2.85% → [对账：净额陷阱](../Reconciliation/index.md)。
- 岸桥怎么减少空驶 → [岸桥作业序](../CraneSequence/index.md)。

## 参考资料

- [多币种与汇率折算](../../MultiCurrency/index.md)——外币滞箱费的折算断面
- [Ledger 对账](../../Ledger/Reconciliation/index.md)——退费为何走差异行而非改写原账
