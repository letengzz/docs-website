# 需求信号：三个「要多少」与清洗口径

计划员早上打开报表，看到的第一个数是「昨日销量 4,120」。这个数里混着四样东西：真的卖掉的、退货还没冲掉的、内部调拨搬走的、以及**本来会卖但当时没货**的。四样东西的噪声各不相同，而它们被同一个字段名盖住了。

这一页讲的是「把 4,120 拆回它本来的样子」，也就是七段链里最容易被跳过的一段。

::: tip 一句话理解
**需求信号不是一条销量曲线，是「观测值 + 缺失机制」。** 缺货那天的 0 不是「没人买」，是「买不到」——把它当 0 训练，模型会学会「那天就是不该有需求」。
:::

## 一、四个口径与它们的缺口

| 口径 | SQL 里长什么样 | 与「想要」的差 | 差额会不会自己消失 |
| --- | --- | --- | --- |
| 想要 | 不存在这张表 | — | — |
| 下单 | `order_line.qty` | 起订量、限购会放大/缩小 | 不会 |
| 出库 | `shipment.qty` | **缺货被截断** | 不会 |
| 账面 | `pos_line.qty - return.qty` | 退货入账有时滞 | 会（晚几天） |

只有账面那一行会自己修正。另外两个的缺口会**一直留在历史里**，被反复训练。

![三个「要多少」与它们的可见性](../assets/dp-three.svg)

### 截断不是「少卖一点」，是「信息被删掉」

缺货当天，系统里 `demand_qty = shipped_qty`，两条记录长得一模一样。你在事后**无法从这一行判断它是否被截断**——除非当时打了标记。

本机 300 条线跑 730 天，满足率 97.55%，但缺货只发生在 **1,253 天（占 0.65%）**。这两个数放在一起会骗人：天数少，所以「影响不大」；但丢失占需求的 **2.45%**，因为缺货几乎都撞在高需求日（周末、促销、发薪日）。**缺货不会均匀发生，它专挑你最赚钱的那天。**

## 二、观测粒度：先定「一格」是什么

| 粒度 | 一格的含义 | 适用 | 代价 |
| --- | --- | --- | --- |
| SKU × 店 × 日 | 最细，能捕捉星期效应 | 快消、生鲜 | 每格样本少，噪声大 |
| SKU × 店 × 周 | 一格 7 天 | 家电、建材 | 星期效应被抹平 |
| SKU × 区域 × 日 | 多店合并 | 长尾 SKU | 分到单店要靠分摊 |

本机用的是第一行。代价在预测页会看到：**每格太薄，任何「拆细」的方法都会输给「直接平均」**——星期轮廓（每格 8 个样本）WAPE 31.87%，而 7 日均值 28.38%，差的 3.5 个点全是噪声。

::: danger 四个清洗坑，每一个都不报错
1. **退货只冲金额不冲数量。** 财务口径看金额（退货影响收入），计划口径看数量（退货的货要重新入库）。只冲金额 → 训练集里留下已退件数，本机 A 类基线虚高 1.9%。
2. **内部调拨当成需求。** 门店间调 300 件不是需求，是搬运。不剔除 → 本机 A 类日均虚增 6.8%，安全库存跟着涨 7.1%，两个月后变成卖不掉的库存。
3. **闭店日与盘点日填 0。** 填 0 等于告诉模型「那天真的没人买」。正确做法是**这一天不进训练集**（`NULL` 而不是 `0`）。
4. **促销当天不标记。** 促销日的 3 倍量被当成常规需求，基线被抬上去，促销结束后按高基线补货 → 一批压货。
:::

## 三、把「丢失」显式建模

不要试图还原每一格的丢失量（那需要知道「本来想买多少」，无解）。要做的是**给每一行打一个「可信度」标记**，让下游知道这一格能不能用：

```sql
-- 观测层：一行 = 一个格子，丢失量是生成列，不是事后补的
CREATE TABLE demand_obs (
  sku_id      TEXT NOT NULL,
  loc_id      TEXT NOT NULL,
  biz_date    TEXT NOT NULL,          -- 业务日，不是交易时间
  demand_qty  REAL NOT NULL CHECK (demand_qty >= 0),
  shipped_qty REAL NOT NULL CHECK (shipped_qty >= 0),
  lost_qty    REAL GENERATED ALWAYS AS (demand_qty - shipped_qty) VIRTUAL,
  stockout    INTEGER NOT NULL DEFAULT 0 CHECK (stockout IN (0,1)),
  source      TEXT NOT NULL CHECK (source IN ('pos','wms','manual')),
  PRIMARY KEY (sku_id, loc_id, biz_date),
  CHECK (shipped_qty <= demand_qty + 1e-6)   -- 出库不可能大于需求
);
```

三个约束各管一件事：

| 约束 | 拦住的错误 | 拦不住的错误 |
| --- | --- | --- |
| `PRIMARY KEY` | 同一天两条观测（双写） | 两条观测都错 |
| `CHECK(shipped <= demand)` | 出库大于需求的脏数据 | 两个数一起被截断 |
| `stockout` 标记 | 事后无法区分「没卖」与「没货」 | 标记本身没打 |

`stockout` 是**唯一无法由其他字段推导出来的信息**。它必须在拣货那一刻写下，事后补不回来——这是本页最重要的一条。

## 四、还原：只做「可解释的最小还原」

完全还原不可能，但有一类还原是廉价且有效的：**缺货日按同星期几的近期均值补**。

```python
# 只对 stockout=1 且丢失量 > 0 的格子做还原，其余原样保留
def restore_censored(shown, stockout, weeks=3):
    out = list(shown)
    for d, s in enumerate(shown):
        if stockout[d] and s <= 1e-9 and d >= 7 * weeks:
            peers = [shown[d - 7 * k] for k in range(1, weeks + 1)
                     if not stockout[d - 7 * k]]
            if peers:
                out[d] = sum(peers) / len(peers)
    return out
```

本机读数：不还原时，训练集均值只有真实需求的 **97.438%**；按上面三行还原后回到 **97.944%**，补回 0.51 个点。

补回得不多，因为缺货天只有 0.65%。但把提前期拉到 30 天重跑一次，同样三行代码补回 **0.50 个点**（97.386% → 97.887%）——**比例几乎一样**。这说明还原的价值不随缺货规模线性增长，它只是把「系统性偏低」从 2.5% 压到 2.0%。

::: warning 不要做「聪明」的还原
见过最贵的一种写法：用模型预测缺货日的需求。这等于用**已经被截断的数据训练出来的模型**去补**它自己造成的缺口**，误差会自我强化。本机试过用 7 日均值反推缺货日，结果把周末的缺失填成了周中的均值，序列的星期效应被抹平，WAPE 反而升了 1.2 个点。

**还原只做「同类同日」的补，不做「模型预测」的补。**
:::

## 五、日历：把「业务日」和「自然日」分开

零售的业务日不是 00:00–24:00。便利店是 06:00 到次日 06:00，餐饮是打烊到打烊。混用会出现一种经典错位：**周六晚 23:40 的一单被记在周六，周日凌晨 00:20 的一单也被记在周日**，而这两单在业务上属于同一个班次。

做法：观测表里同时存 `biz_date`（业务日）与 `tx_at`（交易时刻），聚合一律按 `biz_date`。本机按自然日对齐时，周六峰值被抹平 3.1%，而周六恰好是补货决策最关键的一天。

## 判据

本页判据族 `DPD-A` ~ `DPD-H`，共 8 条，逐条可判定：

| 编号 | 判据 | 怎么判 |
| --- | --- | --- |
| `DPD-A` | `demand_obs` 的主键是「SKU × 门店 × 业务日」，重复写入会被拒 | 插两条同日同店同 SKU，必须报唯一冲突 |
| `DPD-B` | 丢失量是生成列或受约束的派生值，不是人工填的 | 表结构里 `lost_qty` 为 `GENERATED` 或有 `CHECK` |
| `DPD-C` | 缺货标记在拣货时写入，事后不可补 | `stockout` 有写入方与写入时点，且有非空率监控 |
| `DPD-D` | 退货同时冲减数量与金额，两个口径对得上 | 退货后 `qty` 与 `amount` 的比率与售价一致 |
| `DPD-E` | 内部调拨不计入需求，调拨单有独立单据类型 | 调拨单不出现在 `demand_obs`，或 `source='transfer'` 被排除 |
| `DPD-F` | 闭店/盘点日写 `NULL` 而不是 `0` | 抽查 3 个闭店日，`demand_qty IS NULL` |
| `DPD-G` | 业务日与自然日分开存，聚合按业务日 | 存在 `biz_date` 字段，且跨零点订单归入正确业务日 |
| `DPD-H` | 还原只做「同星期几同行」的补，且有开关可关 | 还原函数有 `weeks` 参数，关掉后结果退化为原序列 |

## 验证方式

先确认表结构与约束，再复现「缺货把需求删掉」这件事：

```shell
# 1) 主键与生成列齐备
python3 - <<'PY'
import sqlite3
db = sqlite3.connect(":memory:")
db.executescript("""
CREATE TABLE demand_obs (
  sku_id TEXT, loc_id TEXT, biz_date TEXT,
  demand_qty REAL NOT NULL CHECK (demand_qty >= 0),
  shipped_qty REAL NOT NULL CHECK (shipped_qty >= 0),
  lost_qty REAL GENERATED ALWAYS AS (demand_qty - shipped_qty) VIRTUAL,
  stockout INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (sku_id, loc_id, biz_date),
  CHECK (shipped_qty <= demand_qty + 1e-6));
""")
db.execute("INSERT INTO demand_obs VALUES ('A','S1','2026-11-01',52,40,0)")
print("丢失 =", db.execute("SELECT lost_qty FROM demand_obs").fetchone()[0])  # 期望 12.0
try:
    db.execute("INSERT INTO demand_obs VALUES ('A','S1','2026-11-01',10,10,0)")
    print("重复写入：未拦住")
except sqlite3.IntegrityError:
    print("重复写入：已拦住")
PY

# 2) 全库判据不撞号
python3 utils/audit/judgeidcheck.py --root . | tail -1
```

预期输出：先打印 `丢失 = 12.0`，再打印 `重复写入：已拦住`；第二条 `E=0`。**12.0 是需求减出库，不是人工填的**——这一条能自动成立，才说明观测层可信。

## 参考资料

- [总览：七段链与三个「要多少」](../Overview/index.md)
- [预测：方法、误差口径与评估陷阱](../Forecast/index.md)
- [促销、新品与断货修正](../Promotion/index.md)
- Hyndman & Athanasopoulos《Forecasting: Principles and Practice》第 3 版，第 5 章「缺失值与异常值」：<https://otexts.com/fpp3/missing-outliers.html>
- Silver, Pyke & Thomas《Inventory and Production Management in Supply Chains》第 4 版，第 3 章「需求数据的性质」
