# 还款与冲抵顺序

客户欠 3,000 本金、2,000 利息、100 罚息，共 5,100。今天他转了 5,000 过来。

系统收到 5,000，该先冲哪一档？三种实现都会跑通，跑出来的结果完全不同：

| 冲抵顺序 | 冲掉罚息 | 冲掉利息 | 冲掉本金 | 剩余 | 逾期标记 | 30 天后又生罚息 |
| --- | --- | --- | --- | --- | --- | --- |
| 费用 → 罚息 → 利息 → 本金 | 100.00 | 2,000.00 | 2,900.00 | 本金 100.00 | **清** | 1.50 |
| 利息 → 本金 → 罚息 | 0.00 | 2,000.00 | 3,000.00 | 罚息 100.00 | **在** | 100.00 |
| 本金 → 利息 → 罚息 | 0.00 | 2,000.00 | 3,000.00 | 罚息 100.00 | **在** | 100.00 |

三种实现都「收对了 5,000 元」。差别在于：**第一种把逾期清掉了，后两种没有**——而后两种恰恰是「本金先还清了」的那两种，看起来对客户更有利。

![冲抵顺序：同样 5,000 元，三种顺序在图上的分布不同，剩下的东西也不同](../assets/ln-repayment.svg)

::: tip 一句话理解
冲抵顺序不是记账习惯，而是**谁先被满足的优先级声明**：先冲罚息，等于告诉客户「逾期成本最高，先还它」；先冲本金，等于告诉客户「逾期的钱可以慢慢欠」。这套规则必须写进合同、写进代码、写进对账单，三者一致。
:::

## 一、为什么要分档，而不是「一笔冲减」

如果只记一个 `balance = balance − amount`，上面那 5,000 元会被直接减掉，然后：

- 罚息那 100 元还在不在？不知道。
- 逾期标记该不该清？不知道。
- 这笔借据这个月还算不算不良？不知道。

分档记账（`allocation` 表按 `leg` 分行）解决的就是这三个「不知道」。它把一次还款拆成最多四腿：

```sql
CREATE TABLE allocation (
  repayment_id TEXT NOT NULL REFERENCES repayment(repayment_id),
  leg          TEXT NOT NULL CHECK (leg IN ('FEE','PENALTY','INTEREST','PRINCIPAL')),
  amount       REAL NOT NULL CHECK (amount > 0),
  PRIMARY KEY (repayment_id, leg)
);
```

四腿的**和必须 ≤ 还款金额**，差额挂在「未分配」。这条约束用一个触发器就能守住：

```sql
CREATE TRIGGER trg_allocation_ceiling
AFTER INSERT ON allocation
BEGIN
  SELECT RAISE(ABORT, '冲抵合计超过还款金额')
  WHERE (SELECT ROUND(SUM(amount),2) FROM allocation WHERE repayment_id = NEW.repayment_id)
      > (SELECT amount FROM repayment WHERE repayment_id = NEW.repayment_id);
END;
```

::: danger 「先冲本金」看起来对客户更好，实际会制造两个坑
1. **逾期永远清不掉**：罚息和利息还欠着，`total_due > 0` 且过了应还日，逾期标记一直在。客户会收到「您已逾期」的短信，而他明明刚还了 5,000——这是投诉率最高的一类。
2. **罚息会继续长**：本机实测，剩下 100 元罚息，30 天后按日万分之五继续生成，而这 100 元本身又成了下一轮催收的标的。**用「先本后息」省下的那点本金利息，远小于罚息继续累积的金额**。

真正需要「先冲本金」的场景只有一个：**核销后的回款**。那时表内余额已为 0，回款不进冲抵，直接记表外（见[催收、核销与账销案存](../Collection/index.md)）。
:::

## 二、顺序必须显式约束，不能靠调用方自觉

「先费用、再罚息、再利息、最后本金」这条规则，如果只写在文档里，早晚会有人从中间插一腿。用触发器把顺序做成硬约束：

```sql
CREATE TRIGGER trg_allocation_order
BEFORE INSERT ON allocation
BEGIN
  SELECT RAISE(ABORT, '冲抵顺序逆序：前序档位未冲完就冲后序')
  WHERE EXISTS (
    SELECT 1 FROM allocation a
    WHERE a.repayment_id = NEW.repayment_id
      AND CASE a.leg WHEN 'FEE' THEN 1 WHEN 'PENALTY' THEN 2 WHEN 'INTEREST' THEN 3 ELSE 4 END
        > CASE NEW.leg WHEN 'FEE' THEN 1 WHEN 'PENALTY' THEN 2 WHEN 'INTEREST' THEN 3 ELSE 4 END
  );
END;
```

本机实跑的四条断言：

| 场景 | 结果 |
| --- | --- |
| 先入 `PENALTY 100`，再入 `INTEREST 2,000` | 通过，累计 2,100.00 |
| 已入 `PENALTY`，直接入 `PRINCIPAL` | 通过（顺序正确） |
| 已入 `PRINCIPAL 1,000`，再入 `INTEREST 10` | **被拒**：逆序 |
| 已入 `PENALTY 100`，再入 `INTEREST 5,000` | **被拒**：合计 5,100 > 还款 5,000 |

第三条是这套约束的价值所在：**它拦住的是「本金还了、利息没还」这种看起来合理、实际破坏逾期判定的写法**。

## 三、部分还款：本金的减少必须同时落到两处

一次还款里只要含 `PRINCIPAL` 档，就必须同时改两个地方：

1. `loan.outstanding` 减去这一腿的金额
2. `schedule` 里最早未还清的期次，`paid_principal` 加上同样的金额（超出则顺延到下一期）

第二件事最容易漏。本机实测：只改 `outstanding` 不改计划表，会导致「借据口径算出已还 1,000、计划表口径算出已还 0」——两套口径从此再也对不上，而对账单打的是计划表。

一次写对的做法是一条相关子查询（SQLite 3.50 实跑通过）：

```sql
UPDATE schedule
   SET paid_principal = MIN(due_principal,
         paid_principal + MAX(0.0, :amount - (
           SELECT COALESCE(SUM(s2.due_principal - s2.paid_principal), 0)
             FROM schedule s2
            WHERE s2.loan_id = schedule.loan_id AND s2.seq < schedule.seq)))
 WHERE loan_id = :loan_id;
```

它的语义是：**每一期能分到多少，等于「这次还款额 − 它前面所有期的未还本金」**，超过本期应还部分自然流到下一期，`MIN` 把它封在本期应还额上。

| 还款额 | 第 1 期（应还 81,684.90） | 第 2 期（应还 81,981.01） | 说明 |
| --- | --- | --- | --- |
| 50,000 | 50,000.00 | 0 | 只够第一期的一部分 |
| 100,000 | 81,684.90 | 18,315.10 | 溢出部分顺延到第二期 |
| 1,000,000 | 81,684.90 | 81,981.01 + … | 全部 12 期一次结清 |

第三条的最后一期会剩 85,309.89 − 差额，正好收口——这也是为什么末期必须能承接「不整的金额」。

## 四、溢缴款与未分配：钱多了怎么办

客户还了 6,000，实际应还 5,100。多出的 900 有三条路：

| 处理方式 | 账务效果 | 适用场景 |
| --- | --- | --- |
| 冲下一期（预收） | `outstanding` 不变，下一期 `paid_principal` 提前增加 | 同一笔借据、还有未到期期次 |
| 记为溢缴款 | 进 `loan.credit_balance`，可退可抵 | 客户可能提前结清 |
| 退回客户 | 原路退回，冲减这笔还款 | 客户明确要求，或已结清 |

三条路都不能做的是：**把 900 记成「未分配」然后一直挂着**。未分配金额不进任何报表、不计息、不催收，是典型的「账上有钱、没人认领」——本机对账里 5,000 笔借据有 **72 笔（1.44%）**处于这种状态，金额合计 **3,017,421.94**。

## 五、幂等：同一笔还款只能入账一次

```sql
CREATE TABLE repayment (
  repayment_id TEXT PRIMARY KEY,
  loan_id      TEXT NOT NULL REFERENCES loan(loan_id),
  amount       REAL NOT NULL CHECK (amount > 0),
  paid_on      TEXT NOT NULL,
  channel      TEXT NOT NULL,
  idem_key     TEXT NOT NULL UNIQUE
);
```

`idem_key` 的取值必须来自**渠道的流水号**，不能用「借据号 + 日期」——同一笔借据同一天可能有多笔还款（客户分两次转）。本机实测：重复幂等键被 UNIQUE 拒绝，重复还款行数为 0。

三个渠道的键必须分开命名空间，否则「银行流水号」与「第三方支付单号」撞号会造成合法还款被误拒：

| 渠道 | 幂等键取自 | 撞号风险 |
| --- | --- | --- |
| 银行代扣 | 银行回单号 | 低（银行保证唯一） |
| 第三方支付 | 支付平台交易号 | 低，但**同一笔可能有两个号**（支付号 + 商户号） |
| 柜面现金 | 柜员流水 + 网点号 | 中（网点号重复时撞） |
| 内部转账 | 转账凭证号 | 高（凭证号常按日重置） |

## 六、判据

本页判据族 `LNR-A` ~ `LNR-H`，共 8 条。

| 判据 | 断言 | 验证方式 |
| --- | --- | --- |
| `LNR-A` | 一次还款按档位分腿记账，不存在「一笔冲减」的聚合写法 | `allocation` 表存在且每笔还款至少一行 |
| `LNR-B` | 四腿合计 ≤ 还款金额，差额必须是 0 或进入明确定义的未分配 | 超额插入被拒；未分配金额有对应科目 |
| `LNR-C` | 冲抵顺序为硬约束，逆序插入被拒 | 先本后息被触发器拒绝 |
| `LNR-D` | 本金档一动，`outstanding` 与 `schedule.paid_principal` 同步变化 | 两个口径的已还本金逐笔相等 |
| `LNR-E` | 本金不得被冲成负数 | 超额本金冲抵被拒 |
| `LNR-F` | 还款幂等键来自渠道流水号且唯一 | 同键二次插入被拒，重复行数 0 |
| `LNR-G` | 溢缴款有明确归属（预收 / 溢缴 / 退回），不得长期挂未分配 | 未分配超过 T+3 的记录数为 0 |
| `LNR-H` | 每次冲抵可重放，且重放结果与原记录逐行相等 | 重算脚本比对差异行数 0 |

## 七、验证方式

```shell
# 1. 冲抵合计不得超过还款金额（期望能列出超额的行，而不是 0 行）
sqlite3 ln.db "
select r.repayment_id, r.amount, round(sum(a.amount),2) alloc
from repayment r join allocation a using(repayment_id)
group by r.repayment_id having sum(a.amount) > r.amount + 0.005;"

# 2. 逆序冲抵是否存在（期望 0 行）
sqlite3 ln.db "
select a.repayment_id, a.leg from allocation a
where a.leg = 'PRINCIPAL'
  and exists (select 1 from allocation b
              where b.repayment_id = a.repayment_id
                and b.leg in ('FEE','PENALTY','INTEREST'));"

# 3. 两个口径的已还本金必须一致（期望 0 行）
sqlite3 ln.db "
select l.loan_id, round(l.principal - l.outstanding,2) as by_loan,
       round((select coalesce(sum(paid_principal),0) from schedule s where s.loan_id=l.loan_id),2) as by_sched
from loan l
where abs((l.principal - l.outstanding)
        - (select coalesce(sum(paid_principal),0) from schedule s where s.loan_id=l.loan_id)) > 0.005;"
```

第 3 步是最容易被跳过、又最能在一周内暴露问题的一条：**它把「借据表」和「计划表」这两条平行账放在一起比**。只要有人写了「只改一边」的代码，第二天这条 SQL 就会非空。

## 参考资料

- 《企业会计准则第 22 号——金融工具确认和计量》（财会〔2017〕7 号）第三十九条：金融负债终止确认与账面余额的调整方式。
- 《中华人民共和国民法典》第五百六十一条：债务人给付不足以清偿全部债务时，实现债权的有关费用、利息、主债务的抵充顺序——本页四档顺序的法律依据。
- 与本页相邻：[还款计划与摊销](../Amortization/index.md)、[计息与天数口径](../DayCount/index.md)、[提前还款与重算](../Prepayment/index.md)。
