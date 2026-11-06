# 费用明细与医嘱计费：一条医嘱怎么变成几行钱

明细是这套系统的地基——后面所有口径都从它出发。这一页只回答一个问题：**一条医生开的医嘱，经过哪些手，最后落成几行、每行多少钱、为什么这么拆。**

## 一、从医嘱到明细：不是一对一

医生开的是一条医嘱（「头孢曲松 2g 静滴 qd ×5 天」），系统里最终会有三种「行」：

| 行 | 存在哪 | 一行代表什么 | 谁产生 |
| --- | --- | --- | --- |
| 医嘱行 | 医嘱表（CPOE） | 一条医疗指令 | 医生 |
| 执行行 | 执行记录表 | 护士某一次实际执行 | 护士/移动护理 |
| 计费行 | `charge_item` | 一次可计价的收费动作 | 计费引擎 |

一条医嘱可以对应 5 条执行行、5 条计费行；也可以对应 1 条执行行、3 条计费行——如果它被拆成了「药费 + 输液费 + 注射器」三项。

![从一条医嘱到一行明细：四个会变形的地方](../assets/md-fee.svg)

### 组套：一个动作，三个价

「静脉输液」在价表里往往是一个**组套**，拆开是三行：

```text
静脉输液（组套）
├── 输液费      12.00 元/次   甲类
├── 一次性输液器  8.50 元/个   乙类（先自付 10%）
└── 静脉穿刺费    6.00 元/次   甲类
```

组套拆成几行，直接决定**目录归属落在哪一行**。如果拆成「输液费 26.50 元（甲类）」一行，患者少自付 0.85 元，医保多付 0.72 元。单例看起来无所谓，3,000 例 × 平均 8 次输液 = 24,000 次，差额就到万级。

::: danger 组套维护的三个坑
1. **组套内单项改了价，组套总价没改。** 组套价与明细之和不等，计费引擎按组套价收，明细按单项记——两张表从这一天起对不上。
2. **组套里的乙类项被合并进甲类行。** 医院少收患者自付、医保多付，属于「串换目录」，是稽查重点。
3. **同一个组套被两个科室各维护一份。** 两个版本同时生效，同一项操作在不同科室价格不同。
:::

## 二、数量与精度：钱是整数分，量不是

本机 60,472 行明细里，**39.40% 的金额不是整元**（23,826 行）。这不是脏数据，而是「单价带角分 × 数量」的必然结果：

| 项目 | 单价 | 数量 | 金额 | 记法 |
| --- | --- | --- | --- | --- |
| 床位费 | 180.00 | 7 天 | 1,260.00 | 整元 |
| 头孢曲松 | 26.80 | 12 支 | 321.60 | 带角分 |
| 检验（生化） | 8.00 | 3 项 | 24.00 | 整元 |
| 护理费 | 15.00 | 5 天 | 75.00 | 整元 |

三条精度纪律：

1. **金额一律存整数分**（`amount_cents INTEGER`），浮点在求和时会漂（[实战](../Practice/index.md)里用 `REAL` 存分数会得到两种求和顺序不同结果）。
2. **数量允许小数，但要在同一层四舍五入。** 「0.5 支」不能既在明细里出现，又在结算清单里变成「1 支」。
3. **单价与金额不同源。** 单价来自价表快照，金额是 `单价 × 数量` 的结果；改价表不能改历史金额，所以明细行必须自带 `unit_price_cents` 快照。

```sql
CREATE TABLE charge_item (
  item_id        INTEGER PRIMARY KEY,
  case_id        TEXT    NOT NULL REFERENCES case_hdr(case_id),
  item_code      TEXT    NOT NULL REFERENCES catalog(item_code),
  cls            TEXT    NOT NULL CHECK (cls IN ('A','B','C')),
  qty            INTEGER NOT NULL,
  unit_price_cents INTEGER NOT NULL,        -- 价表快照，不跟随调价
  amount_cents   INTEGER NOT NULL,          -- = qty × unit_price_cents（整数分）
  charge_date    TEXT    NOT NULL,
  order_id       TEXT,                      -- 医嘱号：区分「合法分次」与「重复计费」
  is_red         INTEGER NOT NULL DEFAULT 0 CHECK (is_red IN (0,1)),
  CHECK (is_red = 0 OR (is_red = 1 AND amount_cents < 0))
);
```

## 三、退费：不删行，插一行负数

退费有两种做法，只有一种能过审计：

| 做法 | 表现 | 后果 |
| --- | --- | --- |
| 删除原行 | 明细少一行，总额变小 | 无法回答「这笔钱曾经收过吗」，稽查直接判不合规 |
| 插负数行（红冲） | 原行还在，多一行负数 | 净额正确，且能追溯到「哪一行被冲、为什么」 |

本机 213 例（7.10%）有红冲，红冲金额 **277,377.15 元**。关键读数是两个比例：

| 口径 | 占明细 | 说明 |
| --- | --- | --- |
| 净额占比 | **0.55%** | `ABS(SUM(red))` / 明细合计 |
| 双向占比 | **1.11%** | `SUM(ABS(red))` / 明细合计 |

净额只暴露一半——因为正负相抵。**如果你只看「退费率 0.55%」就判断「退费很少」，你已经漏掉了一半的退费行为。**

::: tip 退费率的正确分母
退费率 = 红冲金额 / 当期收费金额，但分母要选「发生红冲那一期的收费额」，不是「红冲所属期的收费额」。跨月退费会让两个月的退费率都不准——这也是[对账](../Reconciliation/index.md)里「跨月归属」要单独成一类的原因。
:::

## 四、同日同项目多行：合法与违规长得一样

本机有 **1,630 组**（同例 + 同项目 + 同日）出现多行，共 3,284 行，占明细 **5.43%**。它们当中绝大多数是合法的：

| 场景 | 是否合法 | 怎么区分 |
| --- | --- | --- |
| 一天输液两次，每次一行 | 合法 | 两条不同 `order_id`，或同一医嘱的两次执行 |
| 抢救时同一药品分次推注 | 合法 | 执行时间不同，有执行记录 |
| 系统重试导致同一笔写两次 | 违规 | `order_id` 与执行时间完全相同 |
| 手工补录时重复补 | 违规 | 无执行记录，只有计费行 |

所以「同例同日同项目多行」不能直接判重，必须带上 `order_id` 与执行时间。**只按「病例 + 项目 + 日期」去重，会误删合法的分次执行**——这是很多医院上线 DRG 后「明细突然变少」的真实原因。

```sql
-- 可疑重复：同例、同项目、同日、同医嘱号、且金额相同
SELECT case_id, item_code, charge_date, order_id, COUNT(*) AS n, SUM(amount_cents) AS amt
FROM charge_item
WHERE is_red = 0
GROUP BY case_id, item_code, charge_date, order_id
HAVING COUNT(*) > 1 AND MIN(amount_cents) = MAX(amount_cents);
```

## 五、明细行数决定「能不能查得动」

本机单例明细行数：**P50 = 19、P90 = 31、最大 55、均值 19.5**。这个量级意味着：

- 单例对账可以逐行看，不需要抽样；
- 全院 3,000 例就是 6 万行，任何「逐行 join 逐行」的写法都会在月末卡住；
- 索引必须建在 `(case_id)` 上，而 `(case_id, item_code, charge_date)` 用于去重检查。

::: warning 月末跑批的常见死法
`charge_item` 与 `catalog` 的 join 如果没走索引，6 万行 × 72 条目录还能忍；真实三甲医院一个月 8 万出院人次、160 万明细行，同样的 SQL 会从 0.4 秒变成十几分钟，然后被运维 kill。
:::

## 六、判据族 `MIF-A ~ MIF-H`

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `MIF-A` | 金额一律整数分，无浮点列 | 表结构里金额列全是 `INTEGER` | `charge_item` / `settle` DDL |
| `MIF-B` | 明细自带单价快照 | `unit_price_cents` 非空且不被调价回写 | 计费引擎写入逻辑 |
| `MIF-C` | 退费只插负数行，不删行 | `SELECT count(*) FROM charge_item WHERE amount_cents=0` 为 0 且红冲行有 `is_red=1` | 退费接口 |
| `MIF-D` | 红冲行必须挂原行 | `red_refund.orig_item_id` 非空 | `red_refund` 表 |
| `MIF-E` | 重复检查带 `order_id` | 去重 SQL 的 `GROUP BY` 含 `order_id` | 稽查脚本 |
| `MIF-F` | 组套总价 = 明细之和 | 组套表与明细按 `order_id` 汇总相等 | 组套维护 |
| `MIF-G` | 单例行数可解释 | 行数 > 60 的病例有人工说明 | 病案/计费复核 |
| `MIF-H` | 退费率同时给净额与双向 | 日报两个数都出现 | 报表模板 |

## 七、验证方式

```shell
# 1. 明细规模与例均（期望 60472 / 16673.73 量级）
sqlite3 ms.db "SELECT COUNT(*), ROUND(SUM(amount_cents)/100.0/3000, 2) FROM charge_item;"

# 2. 非整元行占比（期望 39.40 附近）
sqlite3 ms.db "SELECT ROUND(100.0*SUM(amount_cents % 100 <> 0)/COUNT(*), 2) FROM charge_item;"

# 3. 红冲的净额与双向占比（期望 0.55 与 1.11）
sqlite3 ms.db "SELECT
  ROUND(100.0*ABS(SUM(CASE WHEN is_red=1 THEN amount_cents ELSE 0 END))/SUM(ABS(amount_cents)), 2),
  ROUND(100.0*SUM(CASE WHEN is_red=1 THEN ABS(amount_cents) ELSE 0 END)/SUM(ABS(amount_cents)), 2)
  FROM charge_item;"

# 4. 可疑重复组数（期望远小于 1,630 —— 因为带上了 order_id）
sqlite3 ms.db "SELECT COUNT(*) FROM (SELECT 1 FROM charge_item WHERE is_red=0
  GROUP BY case_id, item_code, charge_date, order_id HAVING COUNT(*)>1);"

# 5. 红冲是否都挂了原行（期望 0）
sqlite3 ms.db "SELECT COUNT(*) FROM charge_item i WHERE i.is_red=1
  AND NOT EXISTS (SELECT 1 FROM red_refund r WHERE r.orig_item_id = i.item_id);"
# 期望输出：0
```

::: tip 第 4 条为什么必然小于 1,630
1,630 是「不带 `order_id`」的分组数；带上 `order_id` 后，同一天两次输液属于两条不同医嘱，会被分到两组。**这个差值是「合法分次」的规模**，可以拿来当稽查基线：如果某科室的「带 order_id 仍重复」比例显著高于全院，才需要人工看。
:::

## 参考资料

- 国家医疗保障局《医疗保障标准化工作指导意见》（医保发〔2019〕39 号）：药品、诊疗项目、耗材编码标准，`item_code` 的编码依据。
- 国家卫生健康委员会《医疗机构财务会计制度》：医疗收入按项目核算的口径来源。
- 《医疗保障基金使用监督管理条例》（国务院令第 735 号）：串换药品、耗材、诊疗项目属于违规行为，是「组套拆错」段落的法规依据。
- 与本页相邻：[目录三分类与先行自付](../Catalog/index.md)（这些行怎么归类）、[结算清单与基金支付](../Settlement/index.md)（这些行怎么压成 12 个数）。
