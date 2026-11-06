# 上架：一物一码与分级定价

上架这一步做的事只有一件：**把一台具体的机器，变成一个可售的 SKU 实例**。听起来简单，但它引入了零售侧没有的三个约束：一台上架位只能有一条记录、价格必须能解释成本、周转必须能算。

![成色与周转](../assets/rc-listing.svg)

::: tip 一句话理解
零售的上架是「把一个 SKU 的库存数从 0 改成 100」；回收的上架是「给这一台机器开一个号」。前者可以批量，后者只能逐台——**这就是为什么回收的运营永远比零售累**。
:::

## 一、上架位的唯一性

```sql
CREATE TABLE listing(
  listing_no INTEGER PRIMARY KEY,
  sn         TEXT NOT NULL REFERENCES device(sn),
  price      INTEGER NOT NULL CHECK (price > 0),
  grade      TEXT NOT NULL CHECK (grade IN ('A','B','C','D')),
  state      TEXT NOT NULL DEFAULT 'ON' CHECK (state IN ('ON','OFF','SOLD')),
  listed_at  TEXT NOT NULL,
  UNIQUE (sn)                 -- 一台上架位：下架再上必须换号
);
```

`UNIQUE(sn)` 这条约束容易被误读为「防止一台机器上架两次」。它真正的意思是：**同一台机器在同一时刻只能有一个价格**。

| 没有这条约束 | 有这条约束 |
| --- | --- |
| 下架后重新上架，旧记录留在 `ON` | 必须先 `OFF`，新开一条 |
| 两个价格同时在线，卖出时不知道按哪个 | 卖出的价就是当时唯一在线的价 |
| 报表里「在售台数」大于库存台数 | 在售台数 = `COUNT(state='ON')` |

::: danger 这条约束和「改价」是冲突的，必须选一个
要么允许 `UPDATE listing.price`（改价留版本表），要么禁止改价、每次改价换号（`listing_no` 变多）。**不能两个都要**：允许 `UPDATE` 又不留版本，等于价格历史丢失；每次换号又不清理 `OFF` 记录，`listing` 表会膨胀到「一台机器十条记录」。本专题选的是「允许改价 + 留版本」，见下文第五节。
:::

## 二、定价：成本加成，但不是固定加成

```text
price = cost × (1 + margin[grade])
margin = A 26% / B 31% / C 38% / D 46%
```

档位越差，加成越高——这不是贪心，是**风险补偿**：

| 档 | 加成 | 理由 |
| --- | --- | --- |
| A | 26% | 好卖，周转 8 天，资金占用短 |
| B | 31% | 主力档位，周转 12 天 |
| C | 38% | 需要更长的销售窗口，返修率 5.8% |
| D | 46% | 周转 30 天，返修率 9.7%，且必然进清仓 |

::: warning 加成是「成本加成」而不是「售价倒推」
两种算法在单台上看起来差不多，但在组合上完全不同：成本加成保证了「每台都有毛利」，售价倒推（按市场价 × 系数）会在成本高的机器上亏钱——而成本高的机器恰好是 D 档，也就是**最难卖的那一批**。
:::

实测的单台毛利分布（4,334 台已售）：

| 指标 | 数值 |
| --- | --- |
| 中位 | 320 元 |
| 均值 | 452 元 |
| P10 | 42 元 |
| P90 | 1,078 元 |
| 负毛利 | 1 台（−10 元，清仓导致） |

P10 只有 42 元这件事说明：**有 10% 的机器毛利不到 50 元**。这批机器的共同点是「结算价接近上架价」，通常是报价时对成色估得太乐观（见[报价](Quote/index.md)的降档一节）。

## 三、周转：三种口径，只有一个能用

| 口径 | 公式 | 数值 | 问题 |
| --- | --- | --- | --- |
| 自然日 | 售出日 − 回收日 | 中位 11 / P90 24 / 最长 56 | 包含质检与翻新等待，不能归因 |
| 可售日 | 售出日 − 上架日 | 中位 7 / P90 18 | 只反映销售能力 |
| 库龄 | 今天 − 回收日（未售） | 109 台 > 30 天（6.5%） | 只对未售有意义 |

按档位的自然日周转：

| 档 | 中位周转 | 库存占比 |
| --- | --- | --- |
| A | 8 天 | 31% |
| B | 12 天 | 38% |
| C | 20 天 | 23% |
| D | 30 天 | 8% |

::: tip 周转要和资金占用一起看
未售 1,666 台占压资金 **2,290,306 元**。按 A 档 8 天、D 档 30 天算，同样是 100 万元的库存，全 A 档一年能转 45 次，全 D 档只能转 12 次——**档位结构决定了资金效率**，这比「毛利率」更能解释为什么两家回收商的 ROE 差三倍。
:::

## 四、清仓：主动的负毛利

库龄超过 30 天进清仓，价格下调 15%：

| 指标 | 实测值 |
| --- | --- |
| 清仓台数 | 205 台 |
| 清仓价合计 | 249,980 元 |
| 让价金额 | 44,114 元 |

清仓不是「卖不掉才降价」，而是**在正确的时间认亏**。一条机器放在仓库里，每天的成本不是 0：仓储、资金、以及「新一代发布后价格跳崖」的风险。

::: danger 清仓的两个错误做法
1. **不设阈值，靠人判断**：结果是「谁也不愿意承认自己收高了」，清仓永远不发生，直到某天一次性计提。
2. **一次降到底（−40%）**：会吸引来一堆「只买清仓货」的用户，正价商品的转化被侵蚀。15% 是实测下来「能出清且不伤正价」的区间。
:::

## 五、改价要留版本

```sql
CREATE TABLE listing_price_history(
  listing_no INTEGER NOT NULL REFERENCES listing(listing_no),
  price      INTEGER NOT NULL CHECK (price > 0),
  changed_at TEXT NOT NULL,
  reason     TEXT NOT NULL CHECK (reason IN ('INIT','COMPETE','CLEARANCE','PROMO')),
  PRIMARY KEY (listing_no, changed_at)
);
```

四个 `reason` 覆盖了 95% 的改价场景。留版本的价值在于**事后能回答「为什么这台机器卖了 2,400 而不是 2,990」**：

| 原因码 | 含义 | 典型降幅 |
| --- | --- | --- |
| `INIT` | 首次上架 | — |
| `COMPETE` | 跟随竞品 | 3%~8% |
| `CLEARANCE` | 库龄清仓 | 15% |
| `PROMO` | 活动 | 5%~10% |

## 六、上架前的四道检查

| # | 检查 | 不通过的后果 |
| --- | --- | --- |
| 1 | `wipe_ok = 1` | 客户数据跟着机器走了（合规事故） |
| 2 | `lock_hit = 0` | 买家收到后无法激活，必然退货 |
| 3 | `cost > 0` | 成本没归集，毛利虚高 |
| 4 | `price > cost`（D 档或清仓除外） | 上架即亏，且不自知 |

前两条用触发器硬拦（见[擦除与合规](DataWipe/index.md)），后两条用上架前的查询拦：

```sql
-- 上架前必须为 0 行
SELECT sn, cost, price FROM listing l JOIN device d USING(sn)
WHERE l.grade <> 'D' AND l.price <= d.cost;
```

## 七、本页判据族（`RCM-A` ~ `RCM-H`）

| 编号 | 判据 | 判定方式 |
| --- | --- | --- |
| `RCM-A` | 一台设备同时最多一条 `ON` 的上架记录 | `UNIQUE(sn)` + 状态检查 |
| `RCM-B` | 上架前 `wipe_ok=1` 且 `lock_hit=0` | 触发器 `LIST_WITH_ACTIVATION_LOCK` / `LIST_WITHOUT_WIPE` |
| `RCM-C` | 非 D 档上架价高于成本 | 上架前查询为 0 行 |
| `RCM-D` | 改价必留版本与原因码 | `listing_price_history` 行数 = 改价次数 |
| `RCM-E` | 在售台数不超过库存台数 | `COUNT(ON) ≤ COUNT(state IN ('LISTED','REFURB'))` |
| `RCM-F` | 库龄超 30 天必进清仓或说明原因 | 每日巡检，`state='ON' AND 库龄>30 AND 无 CLEARANCE 记录` 为 0 |
| `RCM-G` | 售出时上架状态置 `SOLD` | `sale` 插入后同事务更新 |
| `RCM-H` | 单台毛利率不低于 −5% | `v_device_pnl` 中 `margin_pct < -5` 为 0 |

## 八、验证方式

```shell
cd /tmp && python3 rc_practice.py 2>&1 | grep -E "C1|N3|N4|N5"
```

预期：

```text
PASS C1 全流程六态走通
PASS N3 带激活锁上架  <- IntegrityError: LIST_WITH_ACTIVATION_LOCK
PASS N4 未擦除上架  <- IntegrityError: LIST_WITHOUT_WIPE
PASS N5 同一台卖两次  <- IntegrityError: UNIQUE constraint failed: sale.sn
```

`N3` / `N4` 是两条独立的闸门：先解了锁但没擦除，`N4` 会拦；擦除了但还有锁，`N3` 会拦。**两条必须都测**，因为现实中「解了锁但没擦」和「擦了但没解锁」都会发生。

## 参考资料

- 《中华人民共和国电子商务法》关于二手商品信息披露的规定——成色、维修史的告知义务。
- GS1 General Specifications：SGTIN 在单品级标识与追溯中的应用。
- 库内[电子商务 · 库存](../../Backend/Ecommerce/Inventory/index.md)：SKU 维度的库存扣减与预占，与本页的单台维度互为补充。
