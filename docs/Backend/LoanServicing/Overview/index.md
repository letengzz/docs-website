# 总览：七段链与三个「欠多少钱」

一个客户在 App 上看到「剩余应还 8,532.40 元」，点了「全额还款」，付完款页面跳到「已结清」。同一天，客服系统里这笔借据还挂着「逾期 3 天」，催收任务照常派给了外呼坐席；月底计提时，这笔已经结清的借据又按次级提了一笔 25% 的拨备。

**三处都没有报错。** 客户确实还清了，催收系统确实认为它逾期，拨备确实按它上个月的分类提了。错的地方在于：「欠多少钱」这个数被三个系统各算了一遍，而三套算法的分母不是同一个。

::: tip 一句话理解
信贷系统里最贵的不是「利息算错了」，而是**三个系统对「欠多少钱」有三个答案**——因为每一笔利息、每一次催收、每一分拨备，都是从这三个答案里取一个乘出来的。
:::

## 一、为什么贷款不是「一张借据 + 一个余额」

很多人第一版会做成这样：一张 `loan` 表存本金、一个 `balance` 字段记余额，还款就 `balance = balance - amount`。这一版能放款、能还款、能出对账单，然后会在四个地方同时坏掉。

| 维度 | 「一张借据 + 一个余额」 | 信贷账（`loan` + `schedule` + `allocation`） |
| --- | --- | --- |
| 未来 | 只有一个当期余额，算不出下一期该还多少 | 计划表逐期展开，**未来每一期的本金与利息都落库** |
| 追溯 | 余额被一路减下去，回不到「第 7 期时的余额」 | 每期一行，任意时点可重放 |
| 冲抵 | 一次扣减，分不清扣的是本、息还是罚息 | `allocation` 按档位分腿记账 |
| 逾期 | 逾期要靠「余额 > 0」猜 | 逾期由 `dpd` 定义，与余额无关（欠 1 分和欠 100 万都算逾期） |

四个维度里，**只有第一个是「够不够用」的问题，其余三个都是「能不能解释」的问题**。把贷款做成一个余额字段的人，通常只看到了第一行；而真正让核心系统重构的，是审计问「这笔 5,000 元当时冲的是利息还是本金」。

## 二、七段链与它们的失败形态

| 段 | 关键判断 | 失败形态 | 谁先发现 |
| --- | --- | --- | --- |
| 批 | 这笔额度还能不能再借一次 | 半显性：额度占用没回滚，客户被拒时说不出原因 | 客户投诉 |
| 放 | 计划表的本金合计是不是等于放款额 | **安静**：差几分钱，试算照样平 | 永远没人发现 |
| 计 | 这一期的天数按哪个口径数 | **安静**：单笔差几块，一万笔差几十万 | 年审 / 监管检查 |
| 还 | 这 5,000 先冲哪一档 | **安静**：剩下的是本金还是罚息，两回事 | 催收外呼时 |
| 逾 | 宽限期第 3 天算不算逾期 | **安静**：两套口径同时存在，报表互相打架 | 报送对不上时 |
| 催 | 这个案子该派给谁、承诺还款有没有兑现 | 半显性：任务漏派不报错，只是没人跟进 | 回收率下滑 |
| 结 | 核销后回款记在哪一栏 | **安静**：表内表外一起乱，拨备重复计提 | 年报审计 |

「安静」的意思是：**没有任何一处会抛异常**。放款成功、还款成功、短信发出、试算平，只有「这笔账现在到底欠多少」是错的。

### 为什么「安静」比「报错」更危险

报错会被处理，安静的偏差会被**解释掉**。本机实测里有一组特别典型的读数：

- 20,000 笔借据的整体逾期率 **21.89%**，看起来像一个风控很差的盘子
- 但其中 2,570 笔只逾期 1~29 天（占全部 12.85%），90 天以上只有 **830 笔（4.15%）**
- 也就是说，**一个 21.89% 的逾期率里，真正构成不良的只有 4.15%**

任何用「逾期率」当唯一风控指标的看板，都会在这一步失效：早期逾期与真实坏账混在同一个分子里，而分母永远是全部借据。这两个数需要分开看——**逾期率回答「有多少人在拖」，不良率回答「有多少钱回不来」**。

## 三、三个「欠多少钱」与它们之间的桥

| 口径 | 数据来源 | 什么时候成立 | 差在哪 |
| --- | --- | --- | --- |
| 合同本金 `principal` | 放款时写死，终身不变 | 合同、诉讼、报送 | 提前还款后有人去改它，于是「已还多少」永远算不出 |
| 剩余本金 `outstanding` | 本金 − 已冲抵本金 | 每次冲抵后 | 用「本金 − 累计还款额」，把利息也减了 |
| 应还合计 `total_due` | `outstanding + 未付利息 + 未付罚息` | 逾期判定、催收 | 只算本金，于是「欠 0 元本金但欠 200 元利息」判不出逾期 |

三者之间的关系可以写成两个恒等式，缺一不可：

![三个「欠多少钱」：同一个借据的三个数，与把它们绑在一起的恒等式](../assets/ln-overview.svg)

```text
principal   = outstanding + Σ已冲抵本金
total_due   = outstanding + 未付利息 + 未付罚息
```

这两个恒等式有三个用途：

1. **放款校验**：`SUM(schedule.due_principal)` 必须等于 `principal`，否则这笔借据从一开始就带着一个错误的分母。
2. **还款校验**：冲抵分录里 `leg='PRINCIPAL'` 的合计，必须同时减少 `outstanding` 与计划表的 `paid_principal`——本机实测两处不一致时，借据口径算出「已还 1,000」，计划表口径算出「已还 0」。
3. **逾期判定**：`total_due > 0` 且过了应还日，才算逾期。只看 `outstanding > 0` 的系统，会把「本金还完但欠着 200 元利息」的借据判成正常。

::: danger 四个最容易写错的字段
1. **`state` 不能包含 `DELINQUENT`**：逾期是 `dpd` 的函数，不是状态。一旦做成状态，计息、还款、批处理、人工调整四个写入点都要记得改它，漏一个就永久错。本册的 `state` 只有 `PENDING / ACTIVE / SETTLED / WRITTEN_OFF`。
2. **`outstanding` 不能被「累计还款额」推出来**：那笔 5,000 元的还款里有 100 元罚息、2,000 元利息、1,000 元本金、1,900 元仍是未分配——用累计还款额去减，本金一次少算 2,100.00，之后每期利息都按错的基数计。
3. **`due_interest` 必须逐期落库**，不能「用余额乘利率现算」：现算的写法在利率调整、提前还款、罚息资本化三种情况下都会与已出账的计划表不一致，而对账单打的是计划表。
4. **`dpd` 不能由「今天 − 首个未还日」现算**：现算在补数据、批量展期、时钟回拨时都会给出历史不一致的值；月末快照必须落一张 `dpd_snapshot`，否则上个月的账龄分布下个月就复现不出来。
:::

## 四、一笔借据的最小字段集

下面这几组字段，少任何一组都会在某个环节算不出数：

```sql
CREATE TABLE loan (
  loan_id      TEXT PRIMARY KEY,
  product_id   TEXT NOT NULL REFERENCES product(product_id),
  principal    REAL NOT NULL CHECK (principal > 0),      -- 合同本金，终身不变
  outstanding  REAL NOT NULL CHECK (outstanding >= 0),   -- 剩余本金
  unpaid_interest REAL NOT NULL DEFAULT 0 CHECK (unpaid_interest >= 0),
  unpaid_penalty  REAL NOT NULL DEFAULT 0 CHECK (unpaid_penalty >= 0),
  disbursed_on TEXT NOT NULL,
  state        TEXT NOT NULL DEFAULT 'PENDING'
               CHECK (state IN ('PENDING','ACTIVE','SETTLED','WRITTEN_OFF'))
);

CREATE TABLE schedule (
  loan_id      TEXT NOT NULL REFERENCES loan(loan_id),
  seq          INTEGER NOT NULL CHECK (seq >= 1),
  due_date     TEXT NOT NULL,
  due_principal REAL NOT NULL CHECK (due_principal >= 0),
  due_interest  REAL NOT NULL CHECK (due_interest >= 0),
  paid_principal REAL NOT NULL DEFAULT 0 CHECK (paid_principal >= 0),
  paid_interest  REAL NOT NULL DEFAULT 0 CHECK (paid_interest >= 0),
  PRIMARY KEY (loan_id, seq),
  CHECK (paid_principal <= due_principal + 0.005)
);

-- 三个口径的唯一出处
CREATE VIEW v_loan_position AS
SELECT l.loan_id, l.principal,
       l.outstanding                                            AS principal_due,
       ROUND(l.unpaid_interest + l.unpaid_penalty, 2)            AS other_due,
       ROUND(l.outstanding + l.unpaid_interest + l.unpaid_penalty, 2) AS total_due,
       ROUND(l.principal - l.outstanding, 2)                      AS principal_paid
FROM loan l;
```

`schedule` 是最容易被省略、又最不该省略的表。它的作用不是「存一份还款日历给客户看」，而是**让「未来」变成可以被审计的数据**：三个月后有人问「为什么这笔提前还款只省了 20,543 而不是 31,420」，只有计划表能回答——因为两种重算方式改的正是这张表的不同列。

## 五、「安静」的四种形态

把七段链里所有安静失败归纳一遍，其实只有四种：

| 形态 | 表现 | 实测读数 | 对应页 |
| --- | --- | --- | --- |
| 算错口径 | 天数、余额、分类各算一遍 | ACT/360 比 ACT/365 多 1.39%；30/360 在 28 天月多 8.63% | [计息与天数口径](../DayCount/index.md) |
| 尾差没收口 | 逐期四舍五入，最后一期不调整 | 10 万笔里 94.39% 的末期金额与其它期不等 | [还款计划与摊销](../Amortization/index.md) |
| 顺序错 | 冲抵先后不同，剩下的东西不同 | 同样还 5,000，3 种顺序里 1 种清逾期、2 种仍逾期 | [还款与冲抵顺序](../Repayment/index.md) |
| 搬错栏 | 核销、回款、拨备记到了不该记的栏 | 核销后回款 3 万，直接冲本金得 −970,000.00 | [催收、核销与账销案存](../Collection/index.md) |

四种形态有一个共同点：**它们的错误量都不会超过「一笔借据」这个量级，所以永远不会触发任何单笔阈值告警**。一笔 100 万的贷款在「缩期 vs 降月供」上差 10,877.15（占本金 1.09%），看起来像手续费级别的噪声；但一个有 20 万笔在贷的盘子，这就是 21 亿的量级。

## 六、七段链的判据

本页判据族 `LNO-A` ~ `LNO-H`，共 8 条。八条都能被单独判定，任何一条不成立就不算这篇文档写完。

| 判据 | 断言 | 验证方式 |
| --- | --- | --- |
| `LNO-A` | `principal` 放款后不可变，任何 UPDATE 都被拒 | 全库检索无对 `principal` 列的 UPDATE；触发器拒绝 |
| `LNO-B` | `outstanding` 只由冲抵分录的 `PRINCIPAL` 档位驱动 | 关掉不必要写入后，`principal − outstanding = Σ paid_principal` |
| `LNO-C` | `∑schedule.due_principal = loan.principal` 才允许置 `ACTIVE` | 计划表合计差 1 分时置 `ACTIVE` 被拒 |
| `LNO-D` | 逾期由 `dpd` 派生，`state` 中不存在逾期态 | `state` 的枚举值与 `dpd` 无函数依赖 |
| `LNO-E` | 五级分类由 `dpd` 派生，不落 `loan` 表 | 分类列只出现在视图里，`loan` 表无该列 |
| `LNO-F` | 每次状态迁移与人工调整留痕 | `loan_event` 行数等于迁移次数 |
| `LNO-G` | 冲抵分录合计不超过还款金额 | 插入超额分录被拒 |
| `LNO-H` | 三个口径能各自求和且差值为零 | 两个恒等式在实战库上成立 |

## 七、验证方式

```shell
# 1. 恒等式 1：合同本金 = 剩余本金 + 已冲抵本金（期望输出 0）
sqlite3 ln.db "
select count(*) from v_loan_position
where abs(principal - (principal_due + principal_paid)) > 0.005;"

# 2. 计划表本金合计与借据本金的一致性（期望输出 0 行）
sqlite3 ln.db "
select l.loan_id, l.principal, round(sum(s.due_principal),2) as sched
from loan l join schedule s using(loan_id)
group by l.loan_id having abs(sum(s.due_principal) - l.principal) > 0.005;"

# 3. 逾期必须能由 total_due 判出，而不是只看本金（期望能列出具体行）
sqlite3 ln.db "
select loan_id, principal_due, other_due, total_due
from v_loan_position where principal_due = 0 and other_due > 0 limit 5;"
```

第 2 步那条 SQL 是整个专题的地基：**只要 `SUM(due_principal)` 与 `principal` 有偏差，这笔借据之后每一期的利息、每一次的拨备、每一份报送都是错的**，而且错得非常安静——因为它只差几分钱，任何「金额差异阈值」都会把它放过去。

## 参考资料

- 《企业会计准则第 22 号——金融工具确认和计量》（财会〔2017〕7 号）第三十四条至第四十条：实际利率法与摊余成本的计算口径。
- 《人民币利率管理规定》（银发〔1999〕77 号）第十四条：计息期间「算头不算尾」的基本规则。
- 《商业银行金融资产风险分类办法》（2023 年第 1 号令）第十一条：以逾期天数作为风险分类的硬性阈值。
- ISO 8601-1:2019《日期和时间 信息交换表示法 第 1 部分：基本规则》：日期表示与间隔计数。
- 与本页相邻：[还款计划与摊销](../Amortization/index.md)、[计息与天数口径](../DayCount/index.md)、[还款与冲抵顺序](../Repayment/index.md)。
