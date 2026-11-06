# 起付线、封顶线与年度累计：两个只在边界上生效的规则

起付线和封顶线合起来叫「两条线」，它们的特点是：**平时完全不起作用，一旦起作用就是患者或基金的大钱**。这一页讲清三件事：起付线按次还是按年、封顶线怎么累计、两条线的边界在哪里。

## 一、起付线：按次、按年，还是按医院等级

「起付线」的官方定义是「统筹基金开始支付的起点」，但它有三种常见口径：

| 口径 | 规则 | 用一个患者举例（一年住院 3 次） |
| --- | --- | --- |
| 按次 | 每次住院都扣 | 3 × 1,200 = 3,600 元自付 |
| 按年 | 一年只扣一次 | 1 × 1,200 = 1,200 元自付 |
| 按等级 | 三级 1,200 / 二级 800 / 一级 500 | 取决于每次住哪一级 |

本机 3,000 例的两种口径对比：

| 口径 | 起付线合计（元） | 说明 |
| --- | --- | --- |
| 按次扣 | 3,600,000.00 | 3,000 例 × 1,200 |
| 按年扣 | 2,046,000.00 | 1,705 个「患者·年」× 1,200 |
| 差额 | **1,554,000.00** | 全部落在患者自付上 |

差额的成因是本机 **771 个「患者·年」有多次住院**（3,000 例分摊到 1,705 个患者·年）。真实世界里，肿瘤、透析、慢性病的患者一年住七八次很常见——**「按年只扣一次」不是优惠，是防止这类患者被起付线反复收割**。

![起付线按「次」还是按「年」：同一批病例，两个自付总额](../assets/md-deductible.svg)

::: danger 起付线实现的三个坑
1. **用「住院次数」判断「是否已扣过」**：换个医院、跨个统筹区就失效，必须用 `(pt_id, 医保年度)`。
2. **按 `settle_date` 判年度**：12 月 31 日出院的病例 1 月 3 日结算，会被算进新年度，白扣一次。判年度要用 `discharge_at`。
3. **把起付线记成 `settle` 的一列**：那只是「这一例扣了多少」，无法回答「这个患者今年已经扣过没有」。必须有独立的累计表。
:::

## 二、累计表：一行一患者一年

```sql
CREATE TABLE cap_ledger (
  pt_id      TEXT    NOT NULL,
  yr         TEXT    NOT NULL,              -- 医保年度，取 discharge_at 的年份
  used_cents INTEGER NOT NULL DEFAULT 0 CHECK (used_cents >= 0),   -- 已用基金额度
  cap_cents  INTEGER NOT NULL DEFAULT 20000000,                    -- 封顶线 200,000 元
  ded_used   INTEGER NOT NULL DEFAULT 0 CHECK (ded_used IN (0,1)),  -- 起付线是否已扣
  PRIMARY KEY (pt_id, yr),
  CHECK (used_cents <= cap_cents)
);
```

这张表有两个用途，不能用一张「结算表」代替：

1. **判起付线是否已扣**：`ded_used = 1` 时，新结算的 `deductible_cents` 必须为 0。
2. **判封顶线是否撞上**：`used_cents + 本次基金 ≤ cap_cents`，超出部分不再由统筹支付。

对应的两个触发器：

```sql
-- 起付线一个医保年度只扣一次
CREATE TRIGGER t2_deductible_once BEFORE INSERT ON settle
WHEN NEW.deductible_cents > 0 AND EXISTS (
  SELECT 1 FROM settle s
  WHERE s.pt_id = NEW.pt_id
    AND substr(s.settle_date, 1, 4) = substr(NEW.settle_date, 1, 4))
BEGIN
  SELECT RAISE(ABORT, 'DEDUCTIBLE_ONCE_PER_YEAR');
END;
```

::: warning 这个触发器的口径其实不严
它按 `settle_date` 的年份判，而正确口径是 `discharge_at` 的年份。两者在跨年结算时不同（本机跨年 51 例，1.70%）。严格的写法是让 `settle` 带一列 `policy_year`，由出院日生成，触发器只比 `policy_year`。**把「年度」做成列而不是函数，是所有跨年规则的通用解法。**
:::

## 三、封顶线：3,000 例里只撞 7 次

本机封顶线 200,000 元/年，触及的病例：**7 例（0.23%）**。

| 项 | 值 |
| --- | --- |
| 触发例数 | 7 |
| 占比 | 0.23% |
| 触发者的共同特征 | 同一患者年内多次住院 + 至少一例高倍率 |
| 未触发时的基金总额 | 35,571,654.59 元 |

这个数字看起来可以忽略，但它决定了三件事：

1. **必须实现「按年累计」**，否则这 7 例会多付；
2. **必须实现「大病保险接续」**，否则这 7 例的患者自付会爆掉（统筹封顶后，大病保险接着报）；
3. **必须有「年度重置」**，1 月 1 日要把 `used_cents` 归零——不是删行，是新建一行新年度。

::: tip 封顶线为什么必须按「年」而不是按「次」
按次封顶等于没有封顶（一次住院超过 20 万的极少）；按年封顶才是「防止一个家庭被一场病击穿」的制度设计。所以封顶线的单位天然是「人·年」，和起付线的「人·年」一致——两条线共用一张累计表，是同一个设计决策的两个面。
:::

## 四、大病保险：封顶之后的第二层

统筹基金封顶后，合规的自付部分进入大病保险，按另一套起付线和比例再报一次。本册不展开大病保险的精算，但必须把接口留出来：

| 层 | 起付 | 比例 | 封顶 | 资金来源 |
| --- | --- | --- | --- | --- |
| 基本医保（统筹） | 1,200 | 85% | 200,000 | 统筹基金 |
| 大病保险 | 15,000（合规自付累计） | 60% | 400,000 | 大病保险资金 |
| 医疗救助 | 按困难身份 | 70%~100% | 8,000 | 财政 |

三层的数据结构必须是「同一条结算记录上的三个字段」，不是三张互不关联的表：

```sql
ALTER TABLE settle ADD COLUMN dibao_cents INTEGER NOT NULL DEFAULT 0;   -- 大病保险支付
ALTER TABLE settle ADD COLUMN relief_cents INTEGER NOT NULL DEFAULT 0;  -- 医疗救助支付
-- 恒等式升级为：fund + dibao + relief + self = total
```

**恒等式一改，所有校验都要跟着改**——这是本册唯一一处「加字段就要改判据」的地方（见[实战](../Practice/index.md)的 `P2`）。

## 五、判据族 `MID-A ~ MID-H`

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `MID-A` | 起付线按「患者·年度」判，不按次 | 累计表主键 `(pt_id, yr)` | `cap_ledger` |
| `MID-B` | 年度取出院日，不取结算日 | `policy_year` 由 `discharge_at` 生成 | `settle.policy_year` |
| `MID-C` | 同一年度第二次起付线为 0 | `deductible_cents = 0`（本机 771 组） | 结算逻辑 |
| `MID-D` | 两个口径的差额可复算 | 360.00 万 − 204.60 万 = 155.40 万 | 报表 SQL |
| `MID-E` | 封顶累计不超上限 | `used_cents <= cap_cents`（`CHECK`） | `cap_ledger` DDL |
| `MID-F` | 年度重置只插行不删行 | 新年度生成新行，旧行保留 | 年初批处理 |
| `MID-G` | 大病与救助进同一恒等式 | `fund+dibao+relief+self = total` | `settle` DDL |
| `MID-H` | 撞封顶的病例可枚举 | 7 条记录带 `cap_hit=1` | `settle.cap_hit` |

## 六、验证方式

```shell
# 1. 起付线两种口径（期望 3600000.00 与 2046000.00）
sqlite3 ms.db "SELECT
  (SELECT COUNT(*)*1200.0 FROM settle) AS by_time,
  (SELECT COUNT(*)*1200.0 FROM (SELECT DISTINCT pt_id, substr(settle_date,1,4) FROM settle)) AS by_year;"

# 2. 撞封顶的病例（期望 7）
sqlite3 ms.db "SELECT COUNT(*) FROM settle WHERE cap_hit = 1;"
# 期望输出：7

# 3. 有没有患者在同一年被扣了两次起付线（期望 0）
sqlite3 ms.db "SELECT COUNT(*) FROM (
  SELECT pt_id, substr(settle_date,1,4) y FROM settle WHERE deductible_cents > 0
  GROUP BY pt_id, y HAVING COUNT(*) > 1);"
# 期望输出：0

# 4. 累计表是否越过封顶（期望 0）
sqlite3 ms.db "SELECT COUNT(*) FROM cap_ledger WHERE used_cents > cap_cents;"
# 期望输出：0
```

::: tip 第 1 条的 `COUNT(DISTINCT ...)` 陷阱
「按年扣」的分母是「患者·年」的组合数，不是患者数。本机 1,665 名患者产生 1,705 个患者·年——差 40 个，正是那些跨年住院的人。用患者数当分母会低估 4.8 万元。
:::

## 参考资料

- 国家医疗保障局《关于建立健全职工基本医疗保险门诊共济保障机制的指导意见》（国办发〔2021〕14 号）：起付线、封顶线与门诊共济的口径。
- 国家医疗保障局《城乡居民大病保险实施办法》：大病保险与基本医保的衔接顺序。
- 国家卫生健康委员会《医疗机构医疗保障定点管理暂行办法》：定点机构结算与年度清算要求。
- 与本页相邻：[目录三分类与先行自付](../Catalog/index.md)（减法里的第二、三项）、[结算清单与基金支付](../Settlement/index.md)（这些减法最终压成一个数）。
