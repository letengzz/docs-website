# 订座与超售：PNR 的三种库存

订座（Booking）回答的是「这班飞机还能卖几个座」。它比看起来复杂：**可售座位、已订座位数、可超售上限是三个不同的数**，把它们混成一个字段，就会出现「系统显示售罄、飞机半空」或「超售过头、登机口赶人」。

## 一、一句话定位

本页给出 PNR（Passenger Name Record，旅客姓名记录）的身份定义、座位的三层库存模型，以及**超售档位的实证平衡点**——本机实测 `seed=20261206`：8% 超售每班净损失最低（5,962 元），10% 起因拒载赔付反超（6,263 元）。

![超售平衡点](../assets/av-oversell.svg)

## 二、PNR 不是票：三个身份要分开

| 概念 | 英文 / 缩写 | 定义 | 生命周期 | 常见误解 |
| --- | --- | --- | --- | --- |
| 订座记录 | PNR（Passenger Name Record） | 一组旅客 + 行程的**预订容器** | 建 → 出票 → 取消/过期 | 以为 PNR = 票 |
| 客票 | Ticket | 由 PNR 出票产生的**运输凭证** | 出 → 作废/退/使用 | 以为票号 = PNR 号 |
| 座位库存 | Seat Inventory | 某航段某舱位的可售座位数 | 放开 → 锁 → 释放 | 以为库存 = 物理座位 |

::: danger 三个身份混在一起的后果
1. **PNR 持久化票号**：一张 PNR 里多个旅客各出一张票，票号写进 PNR 单字段 → 第二张票覆盖第一张，第一张旅客到机场查无此票。
2. **票号当库存扣减键**：出票失败回滚时只回退了票号没回退库存 → 少卖一个座。正确做法是库存扣减与 PNR 状态在同事务，票号是结果不是键。
3. **超售上限写死在物理座位数上**：`capacity = 180` 直接当可售上限，no-show 的 8% 座位白白空飞。正确做法是 `allowed = int(seats * (1 + oversell_pct))`，且 `oversell_pct` 有独立 CHECK（见 [实战](../Practice/index.md) 的 C12）。
:::

## 三、座位的三层库存

```text
物理座位 seats          = 180        （飞机装得下的人）
超售上限 allowed        = seats×(1+oversell)  系统允许订座的上限
实际可承运 Shows        = booked − no_show    真正来登机的人
```

- **第一层：物理座位**。固定 180，由机型决定，不随销售变化。
- **第二层：超售上限**。本册实测用 4%（`oversell_pct = 0.04`），但**optimum 是 8%**（见下）。
- **第三层：实际到达**。no-show 率按航班波动 2%~15%，不是固定常数。旺季商务线 2%，淡季休闲线 15%——**同一个超售档位在不同航班上的风险完全不同**。

实测（`seed=20261206`，每档模拟 100 班，no-show 率按航班 2%~15% 波动，拒载赔付 1,200 元/人、空座机会成本 700 元/座）：

| 超售 | 拒载人数 | 空座数 | 每班净损失（元） | 判读 |
| ---: | ---: | ---: | ---: | --- |
| 0% | 0 | 1,415 | 9,905 | 空座最多，损失最大 |
| 4% | 34 | 962 | 7,142 | 常规档位，仍有改善空间 |
| 6% | 86 | 764 | 6,380 | 接近最优点 |
| **8%** | **197** | **514** | **5,962** | **最优：拒载赔付与空座成本在此交汇** |
| 10% | 351 | 293 | 6,263 | 反转：拒载赔付开始超过省下的空座 |
| 12% | 581 | 238 | 8,638 | 显著恶化 |

**怎么读这张表**：净损失 = (拒载人数 × 1,200 + 空座数 × 700) / 100。超售太少 → 空座多 → 损失大；超售太多 → 拒载多 → 赔付大。8% 是最优不是「一般经验值」，而是这条 U 形曲线的实测最低点。

::: info 口径声明
1,200 元/人的拒载赔付包含改签、住宿、现金补偿与商誉成本；700 元/座的空座机会成本是按平均折扣票价的边际收益估的。这两个数是**本实验的输入参数**，不是行业公布值——换航线、换舱位结构必须重算。
:::

## 四、判据族 AVR-A~AVR-H

| 判据 | 约定 | 定错了会怎样 | 怎么验证 |
| --- | --- | --- | --- |
| `AVR-A` | PNR 身份：一个 PNR 可含多旅客、多票号 | 票号写 PNR 单字段会覆盖 | 构造 2 旅客 PNR，断言出 2 张票 |
| `AVR-B` | 库存三层：`seats` / `allowed` / `shows` 三字段独立 | 混成一个字段无法解释售罄但空飞 | 查三字段在同一航班行上互不相等 |
| `AVR-C` | 超售上限：`oversell_pct ∈ [0, 0.15]` | 无上限可设 50% 引发大规模拒载 | 断言 0.20 被 CHECK 拦（实战 C12） |
| `AVR-D` | no-show 分布：按航班 2%~15% 波动，非常数 | 固定 8% 会低估旺季拒载风险 | 抽样 100 班，断言 no-show 率极差 > 8 点 |
| `AVR-E` | 平衡点：8% 为当前参数下最优 | 凭经验写死 4% 多损失 1,180 元/班 | 跑七档模拟，断言 U 形最低点在 8% |
| `AVR-F` | 弃票识别：PNR 建了未支付 → `state=BOOKED` 超期 | 把订座当销售虚增 3.5% | 统计 `BOOKED` 超 48h 的 PNR 数 |
| `AVR-G` | 条款快照：退改签规则随 PNR 存快照 | 规则变更后历史票按新规算 | 断言两个日期的 PNR 带不同规则版本 |
| `AVR-H` | 反向探针：删掉 `oversell_pct` CHECK 后 0.20 必须能插入 | 若仍被拦说明拦截来自别的约束 | 对照表无 CHECK 时插入成功 |

## 五、实践：一张可抄的订座表结构

```sql
-- 航班：超售上限是可控参数，不是常数
CREATE TABLE flight (
  flight_id INTEGER PRIMARY KEY,
  flight_no TEXT NOT NULL,
  dep_date TEXT NOT NULL,             -- 航季日（本地）
  seats INTEGER NOT NULL CHECK(seats > 0),
  oversell_pct REAL NOT NULL DEFAULT 0.04
    CHECK(oversell_pct >= 0 AND oversell_pct <= 0.15)
);
-- 订座：状态机 BOOKED → TICKETED → CANCELLED
CREATE TABLE pnr (
  pnr_id INTEGER PRIMARY KEY,
  flight_id INTEGER NOT NULL REFERENCES flight(flight_id),
  cabin TEXT NOT NULL CHECK(cabin IN ('Y','B','M','Q','L','U','T')),
  pax_name TEXT NOT NULL,
  created_at TEXT NOT NULL,
  state TEXT NOT NULL DEFAULT 'BOOKED'
    CHECK(state IN ('BOOKED','TICKETED','CANCELLED'))
);
```

**验证**：执行 `INSERT INTO flight VALUES(2,'CA1502','2026-01-15',180,0.20);` 必须报 `CHECK constraint failed: oversell_pct <= 0.15`。完整 9 表 DDL 与 14 条断言见 [实战](../Practice/index.md)。

## 六、易错点与最佳实践

::: danger 三个真坑
1. **超售上限设成可空**：`oversell_pct` 允许 NULL 时，`seats*(1+NULL)=NULL`，可售库存变 NULL，应用若用 `COALESCE` 兜底成 0 就完全没超售。必须 `NOT NULL DEFAULT 0.04`。
2. **no-show 用常量 8% 做容量规划**：实测旺季 2%、淡季 15%，固定 8% 会让旺季航班超售不足、淡季超售过度。正确做法是按航班历史 no-show 率分桶。
3. **弃票 PNR 永不清理**：`BOOKED` 超 48h 未支付的 PNR 若不过期，会长期占用库存。正确做法是加 `expire_at` 字段 + 定时释放。
:::

::: tip 建议
- 超售档位做成**配置参数**而非代码常量，改一档只需改 `flight.oversell_pct`。
- 每次调整超售档位，重跑七档模拟并留档——8% 是当前参数下的最优，参数变了最优点也会变。
- PNR 状态机与客票状态机分开维护，不要用一个 `state` 字段同时表达两者。

## 七、验证方式

```shell
# 复跑超售七档模拟（脚本在实战页给出，读者保存到本地）
python3 av_measure.py | sed -n '/超售/,/运价/p'
# 期望：8% 净损失 5,962 元最低，10% 反转到 6,263 元

# 验证超售 CHECK 约束（实战脚本）
python3 av_practice.py | grep C12
# 期望：PASS C12 超售超过 15% 被 CHECK 拦
```

## 八、下一步

- 支付与出票怎么不发生重复扣款 → [支付与出票](../PaymentTicketing/index.md)
- 值机与 no-show 怎么落到系统 → [值机与登机](../CheckInBoard/index.md)
- 完整 DDL 与断言 → [实战](../Practice/index.md)

## 参考资料

- IATA, *Passenger Revenue Accounting* — https://www.iata.org/en/programs/finance/settlement/
- 中国民用航空局，《航班超售服务规范》相关行业惯例
