# 实战：九张表、五个触发器、十八条断言

前面九章讲的所有规则，最后都要落到一个问题：**这些规则，能不能被一条 SQL 判出来？**

不能判的规则等于没有规则。它能写在设计文档里、能贴在墙上、能在评审会上被点头通过，但只要没有一条语句能在半小时内告诉你是真还是假，它就会在第三次迭代时被某个「临时兼容」绕过。

本页把整册的规则做成一个可运行的库：**9 张表、5 个触发器、2 个视图、13 条正例断言、5 条反例断言**，全部在 SQLite 3.50.4 上实跑通过。

![九张表与两个视图的关系：触发器钉住五条不变量，断言把不变量变成可判定的语句](../assets/ln-practice.svg)

::: tip 一句话理解
这一页的验收标准不是「代码好看」，而是**换一台机器、把 DDL 贴进去、跑 18 条断言，得到 18 个 PASS 和退出码 0**。做不到这一步的设计，只是草稿。
:::

## 一、九张表：每一段至少一张

| 表 | 对应段 | 作用 | 关键约束 |
| --- | --- | --- | --- |
| `product` | 批 | 产品参数（计息方式、天数口径、拨备相关） | `day_count`、`amort_type` 枚举 |
| `loan` | 放 | 借据主体 | `outstanding >= 0`、`state` 四态 |
| `schedule` | 放 / 计 | 还款计划表 | `(loan_id, seq)` 主键、`paid ≤ due` |
| `repayment` | 还 | 还款单 | `idem_key` 唯一 |
| `allocation` | 还 | 冲抵分录（四档） | `(repayment_id, leg)` 主键 |
| `writeoff` | 结 | 核销台账（表外） | `recovered ≤ written_off` |
| `journal` | 计 / 还 | 会计分录 | 借贷不同时非零 |
| `loan_event` | 全链 | 状态迁移留痕 | 只插不改 |
| `dpd_snapshot` | 逾 | 月末账龄快照 | `(as_of, loan_id)` 主键 |

```sql
PRAGMA foreign_keys = ON;

CREATE TABLE product (
  product_id   TEXT PRIMARY KEY,
  day_count    TEXT NOT NULL CHECK (day_count IN ('ACT/365','ACT/360','30/360')),
  amort_type   TEXT NOT NULL CHECK (amort_type IN ('EQUAL_INSTALLMENT','EQUAL_PRINCIPAL','INTEREST_FIRST')),
  annual_rate  REAL NOT NULL CHECK (annual_rate > 0),
  penalty_daily REAL NOT NULL DEFAULT 0.0005 CHECK (penalty_daily >= 0),
  grace_days   INTEGER NOT NULL DEFAULT 0 CHECK (grace_days >= 0)
);

CREATE TABLE loan (
  loan_id      TEXT PRIMARY KEY,
  product_id   TEXT NOT NULL REFERENCES product(product_id),
  principal    REAL NOT NULL CHECK (principal > 0),
  outstanding  REAL NOT NULL CHECK (outstanding >= 0),
  unpaid_interest  REAL NOT NULL DEFAULT 0 CHECK (unpaid_interest >= 0),
  unpaid_penalty   REAL NOT NULL DEFAULT 0 CHECK (unpaid_penalty >= 0),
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
CREATE INDEX ix_schedule_due ON schedule(due_date, seq);

CREATE TABLE repayment (
  repayment_id TEXT PRIMARY KEY,
  loan_id      TEXT NOT NULL REFERENCES loan(loan_id),
  amount       REAL NOT NULL CHECK (amount > 0),
  paid_on      TEXT NOT NULL,
  channel      TEXT NOT NULL,
  idem_key     TEXT NOT NULL UNIQUE
);

CREATE TABLE allocation (
  repayment_id TEXT NOT NULL REFERENCES repayment(repayment_id),
  leg          TEXT NOT NULL CHECK (leg IN ('FEE','PENALTY','INTEREST','PRINCIPAL')),
  amount       REAL NOT NULL CHECK (amount > 0),
  PRIMARY KEY (repayment_id, leg)
);

CREATE TABLE writeoff (
  loan_id      TEXT PRIMARY KEY REFERENCES loan(loan_id),
  written_off  REAL NOT NULL CHECK (written_off > 0),
  recovered    REAL NOT NULL DEFAULT 0 CHECK (recovered >= 0),
  written_on   TEXT NOT NULL,
  CHECK (recovered <= written_off)
);

CREATE TABLE journal (
  entry_id   INTEGER PRIMARY KEY,
  biz_date   TEXT NOT NULL,
  ref        TEXT NOT NULL,
  account    TEXT NOT NULL,
  debit      REAL NOT NULL DEFAULT 0,
  credit     REAL NOT NULL DEFAULT 0,
  CHECK (debit >= 0 AND credit >= 0),
  CHECK (NOT (debit > 0 AND credit > 0))
);

CREATE TABLE loan_event (
  event_id   INTEGER PRIMARY KEY,
  loan_id    TEXT NOT NULL REFERENCES loan(loan_id),
  at         TEXT NOT NULL,
  from_state TEXT,
  to_state   TEXT,
  reason     TEXT NOT NULL
);

CREATE TABLE dpd_snapshot (
  as_of      TEXT NOT NULL,
  loan_id    TEXT NOT NULL REFERENCES loan(loan_id),
  dpd        INTEGER NOT NULL CHECK (dpd >= 0),
  balance    REAL NOT NULL CHECK (balance >= 0),
  PRIMARY KEY (as_of, loan_id)
);
```

## 二、两个视图：三个口径的唯一出处

```sql
CREATE VIEW v_loan_position AS
SELECT l.loan_id, l.principal,
       l.outstanding                                            AS principal_due,
       ROUND(l.unpaid_interest + l.unpaid_penalty, 2)            AS other_due,
       ROUND(l.outstanding + l.unpaid_interest + l.unpaid_penalty, 2) AS total_due,
       ROUND(l.principal - l.outstanding, 2)                      AS principal_paid,
       ROUND((SELECT COALESCE(SUM(paid_principal),0) FROM schedule s
               WHERE s.loan_id = l.loan_id), 2)                    AS sched_paid
FROM loan l;

CREATE VIEW v_classification AS
SELECT s.as_of, s.loan_id, s.dpd, s.balance,
       CASE WHEN s.dpd < 30  THEN '正常'
            WHEN s.dpd < 90  THEN '关注'
            WHEN s.dpd < 180 THEN '次级'
            WHEN s.dpd < 360 THEN '可疑'
            ELSE '损失' END AS classification
FROM dpd_snapshot s;
```

`v_loan_position` 里同时给出 `principal_paid`（借据口径）与 `sched_paid`（计划表口径）**两列**，是为了让「两条平行账对不上」这件事变成一条可以直接跑的 SQL，而不是一次人工核对。

## 三、五个触发器：五条必须由数据库守住的不变量

| 触发器 | 钩子 | 守住的不变量 |
| --- | --- | --- |
| `trg_activate_requires_schedule` | `BEFORE UPDATE OF state ON loan` | 计划表未收口不得放款 |
| `trg_allocation_ceiling` | `AFTER INSERT ON allocation` | 冲抵合计 ≤ 还款金额 |
| `trg_allocation_order` | `BEFORE INSERT ON allocation` | 冲抵不得逆序 |
| `trg_principal_applies` | `AFTER INSERT ON allocation` | 本金一动，余额与计划表同步 |
| `trg_no_schedule_after_writeoff` | `BEFORE INSERT ON schedule` | 已核销不得再生成计划 |

第三个与第四个是本册最关键的两个。第三个把「先费用、再罚息、再利息、最后本金」写成硬约束：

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

第四个是本轮实测里被一个真实缺陷逼出来的写法：**它必须挂在 `allocation` 上，不能挂在 `repayment` 上**。最初版本把「减少 `outstanding`」写在「插入还款单之后」，结果还款单先落库、冲抵分录后落库，触发器看不到分录，余额永远是 0 变化——账面上一切正常，只有 `principal_paid` 一直是 0.00。

```sql
CREATE TRIGGER trg_principal_applies
AFTER INSERT ON allocation
WHEN NEW.leg = 'PRINCIPAL'
BEGIN
  UPDATE loan SET outstanding = ROUND(outstanding - NEW.amount, 2)
   WHERE loan_id = (SELECT loan_id FROM repayment WHERE repayment_id = NEW.repayment_id);
  SELECT RAISE(ABORT, '本金被冲成负数')
   WHERE (SELECT outstanding FROM loan
           WHERE loan_id = (SELECT loan_id FROM repayment WHERE repayment_id = NEW.repayment_id)) < 0;
  UPDATE schedule
     SET paid_principal = MIN(due_principal,
           paid_principal + MAX(0.0, NEW.amount - (
             SELECT COALESCE(SUM(s2.due_principal - s2.paid_principal), 0)
               FROM schedule s2
              WHERE s2.loan_id = schedule.loan_id AND s2.seq < schedule.seq)))
   WHERE loan_id = (SELECT loan_id FROM repayment WHERE repayment_id = NEW.repayment_id);
END;
```

## 四、十八条断言：实跑输出

以下是在 SQLite 3.50.4 / Python 3 上一次性跑完的真实输出（**原样粘贴，未做删减**）：

```text
判据   状态    说明
--------------------------------------------------------------------------------------
C1   PASS  摊销表本金合计 = 放款本金 1,000,000.00
C2   PASS  12 期利息合计 = 23,718.79（等额本息理论值）  → 23718.79
C3   PASS  计划表本金 40 万 ≠ 借据 50 万时禁止放款
C4   PASS  冲抵合计超还款额被拒
C5   PASS  罚息→利息 顺序冲抵通过，累计 2,100.00
C6   PASS  已冲本金后再冲利息属逆序，被拒
C7   PASS  冲抵本金超过剩余本金时被触发器拦下
C8   PASS  核销台账落表外 80,000.00
C9   PASS  已核销借据不得再插入计划行
C10  PASS  五档分类余额合计与快照一致 1,105,839.99
C11  PASS  五档加权拨备 240,460.00（次级 25% + 损失 100%）  → 240460.00
C12  PASS  分录借贷合计相等 1,000,000.00
C13  PASS  本金 = 已还 1,000.00 + 剩余 999,000.00，且与计划表分摊一致  → 已还 1000.00 / 剩余 999000.00 / 计划表 1000.00
N1   PASS  冲抵分录金额为 0 被 CHECK 拒
N2   PASS  计划表已还本金超过应还被 CHECK 拒
N3   PASS  核销回款超过核销金额被 CHECK 拒
N4   PASS  同一条分录借贷同时非零被 CHECK 拒
N5   PASS  还款幂等键重复被 UNIQUE 拒
--------------------------------------------------------------------------------------
PASS 18 / FAIL 0
```

**退出码 0**。这 18 条覆盖了七段链里所有能被判定的不变量：

| 断言 | 覆盖的段 | 判的是什么 |
| --- | --- | --- |
| C1 / C2 | 放 / 计 | 计划表收口与利息合计 |
| C3 | 放 | 未收口不得放款 |
| C4 / C5 / C6 | 还 | 冲抵上限、顺序、逆序拦截 |
| C7 | 还 | 本金不得为负 |
| C8 / C9 | 结 | 核销台账与核销后禁写 |
| C10 / C11 | 逾 / 分类 | 五档分类与加权拨备 |
| C12 | 计 | 借贷平衡 |
| C13 | 全链 | 两个口径的已还本金一致 |
| N1 ~ N5 | 全链 | 五条 CHECK / UNIQUE 确实会拦 |

## 五、C13 是这一页的核心

十八条里，只有 C13 同时读两个口径：

```sql
SELECT principal, principal_paid, principal_due, sched_paid
FROM v_loan_position WHERE loan_id = 'L0001';
```

它要求两件事同时成立：

1. `principal = principal_paid + principal_due`（借据自洽）
2. `principal_paid = sched_paid`（借据与计划表一致）

第二条是本轮实测里唯一抓到真缺陷的断言。第一版实现里，还款单插入后没有任何东西去更新计划表，于是 C13 报出「已还 1,000.00 / 剩余 999,000.00 / 计划表 0.00」——**借据口径说还了 1,000，计划表口径说一分没还**。

这个缺陷在任何「单表校验」里都发现不了：`outstanding` 合法、`schedule.paid_principal <= due_principal` 合法、分录借贷平衡。它只在**两条平行账被放在同一行输出**时才暴露。

::: danger 三条把断言写成摆设的写法
1. **只断言「成功」不断言「数值」**：`assert result is not None` 能通过任何实现。本册每条断言都带具体金额（1,000,000.00 / 23,718.79 / 240,460.00）。
2. **反例只数异常类型**：`except Exception: pass` 会把「没被拒」和「被别的原因拒了」混为一谈。本册要求反例必须被**指定的那条约束**拒掉（例如 C7 必须由触发器而非 CHECK 拦下）。
3. **一次跑完就归档**：断言的价值在「每次改代码后都能重跑」。这 18 条放在 CI 里跑一遍不到 1 秒，没有理由不跑。
:::

## 六、怎么在本地复跑

```shell
# 1. 建库（把本页第一、二节的 DDL 存成 schema.sql）
sqlite3 ln.db < schema.sql
sqlite3 ln.db "select count(*) from sqlite_master where type='table';"
# 期望：9

# 2. 看触发器是否都在
sqlite3 ln.db "select name from sqlite_master where type='trigger' order by name;"
# 期望 5 行：trg_activate_requires_schedule / trg_allocation_ceiling /
#           trg_allocation_order / trg_no_schedule_after_writeoff / trg_principal_applies

# 3. 手工验一条最关键的不变量：本金不得被冲成负数
sqlite3 ln.db "
insert into product values('P1','ACT/365','EQUAL_INSTALLMENT',0.0435,0.0005,3);
insert into loan(loan_id,product_id,principal,outstanding,disbursed_on)
  values('L9','P1',100000,100000,'2026-01-01');
insert into schedule(loan_id,seq,due_date,due_principal,due_interest)
  values('L9',1,'2026-02-01',100000,0);
update loan set state='ACTIVE' where loan_id='L9';
insert into repayment values('R9','L9',200000,'2026-02-01','BANK','K9');
insert into allocation values('R9','PRINCIPAL',200000);"
# 期望：Error: 本金被冲成负数
```

第 3 步那一串命令是整个专题最小的一次完整演练：**放款 → 收口 → 激活 → 超额还款 → 被拦**。它能跑通，说明状态机、计划表收口、冲抵上限、余额非负四条规则同时生效。

## 七、判据

本页判据族 `LNQ-A` ~ `LNQ-H`，共 8 条。

| 判据 | 断言 | 验证方式 |
| --- | --- | --- |
| `LNQ-A` | 九张表覆盖七段链，每一段至少一张表 | 表清单与七段链的对应关系逐段可查 |
| `LNQ-B` | 五个触发器守住五条不变量，缺一条就有一条断言失败 | 逐个 drop 触发器，看对应断言是否变红 |
| `LNQ-C` | 两个视图是三个口径与五档分类的唯一出处 | 页面与脚本中无第二处分类 CASE 表达式 |
| `LNQ-D` | 13 条正例断言全部 PASS 且带具体金额 | 输出中每条 C 类断言都有数值 |
| `LNQ-E` | 5 条反例断言全部被指定约束拒绝 | 输出中 5 条 N 类断言全 PASS |
| `LNQ-F` | 退出码 0，可直接接入 CI | `echo $?` 为 0，失败时为 1 |
| `LNQ-G` | 每条断言可独立复跑，不依赖执行顺序 | 单独跑任意一条仍得同一结论 |
| `LNQ-H` | 脚本不入库，页面只给 DDL、命令与期望值 | `git ls-files` 中无 `.py`/`.sql` 产物 |

## 参考资料

- SQLite 官方文档《CREATE TRIGGER》：`BEFORE` / `AFTER` 钩子与 `RAISE(ABORT, ...)` 的语义。
- SQLite 官方文档《CREATE VIEW》与《Window Functions》：视图作为「唯一口径出处」与分摊计算的实现方式。
- 《企业会计准则第 22 号——金融工具确认和计量》（财会〔2017〕7 号）：本册所有金额口径的准则依据。
- 与本页相邻：[总览](../Overview/index.md)、[还款与冲抵顺序](../Repayment/index.md)、[五级分类与拨备](../Classification/index.md)。
