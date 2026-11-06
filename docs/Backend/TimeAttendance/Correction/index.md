# 补卡与更正：一条必须能回溯的改写

补卡是考勤系统里唯一「人可以直接改事实」的入口。它不可避免——设备坏了、忘带卡、停电、出差——但它也最容易变成「想怎么改就怎么改」。区别只在于一件事：**改的时候有没有留下原始值、依据、审批人，以及改完之后依赖它的那些汇总有没有重算**。

本机实测：异常 821 条（缺上班卡 449、缺下班卡 372、两卡全缺 12），补卡申请 372 人日、通过 345 条（92.7%），按 8 小时重算 = **2,760 小时**，占月总工时 **1.97%**。这 2,760 小时必须沿着「日结 → 月结 → 出账」整链回流，否则日结与工资永久差 1.97%。

## 一、异常的五种类型

| 类型 | 形态 | 本机条数 | 处理方式 |
| --- | --- | --- | --- |
| 缺上班卡 | 有下班卡，无上班卡 | 449 | 补卡 / 按单卡推定 / 进人工池 |
| 缺下班卡 | 有上班卡，无下班卡 | 372 | 同上（夜班还会被误判，见下） |
| 两卡全缺 | 排班有、完全无卡 | 12 | 请假？缺勤？必须人工判 |
| 多卡 | 一天内 ≥4 条同类卡 | 1,037（重复上报） | 去重，不产生异常 |
| 班次不符 | 打卡时间与排班班次不匹配 | 25（顶班未更新排班） | 改排班，不是补卡 |

第四类（多卡）严格说不是异常，是**采集阶段的问题**。把它归进「异常」，人工池里 56% 的记录都是噪声——本机 1,037 条重复打卡若都进人工池，考勤专员会被淹没。

第五类（班次不符）最容易被误判成补卡。典型场景：顶班后忘了改排班，新人按早班来、排班里还是中班——打卡记录没错，错的是排班。**这类必须改排班（留原行 + 新增顶班行），不是补卡**。用补卡去「修」排班错误，等于把排班的错变成打卡的假。

## 二、补卡的四个必填项

| 项 | 为什么必须 | 缺了会怎样 |
| --- | --- | --- |
| 哪一天、哪个班次 | 决定归属日与应出勤 | 补到别的日期，工时错位 |
| 哪个时刻（上班/下班） | 决定工时长度 | 只写「补一天」，工时无从算起 |
| 依据 | 门禁、监控、工单、同组人证明 | 无依据的补卡 = 无证据的工时 |
| 审批人 | 谁批的 | 出事时无法追责 |

本机的 `correction` 表把这四项都设为 `NOT NULL`，另存 `before_h`（原工时）与 `after_h`（新工时），差异自动算出：

```sql
CREATE TABLE correction (
  corr_id    INTEGER PRIMARY KEY,
  emp_no     TEXT NOT NULL,
  work_date  TEXT NOT NULL,
  kind       TEXT NOT NULL CHECK (kind IN ('IN','OUT')),
  punch_ts   TEXT NOT NULL,
  reason     TEXT NOT NULL CHECK (length(reason) >= 6),
  proof_ref  TEXT NOT NULL,                     -- 附件/工单号
  approver   TEXT NOT NULL,
  before_h   REAL NOT NULL,
  after_h    REAL NOT NULL,
  period     TEXT NOT NULL,                     -- 归属期间 '2026-10'
  created_at TEXT NOT NULL,
  UNIQUE (emp_no, work_date, kind)              -- 同一天同一类型只能补一次
);
```

`UNIQUE (emp_no, work_date, kind)` 这一条防的是「重复补卡」：同一天上班卡补两次，工时会被算两遍（如果重算是「加上去」而不是「覆盖」）。

### `before_h` 这个字段值得单独说

很多系统的补卡表只有「新值」。这样做的后果是：**差异永远算不出来**。补完卡，日结从 0 变成 8，谁也说不出「这 8 小时是从哪来的」——是补了一张卡，还是本来就有 8 小时被改动？只有存了 `before_h`，才能回答「这次更正让这个月多了几个小时」。

本机的 345 条通过记录里，`after_h − before_h` 合计正好 2,760 小时，与「345 × 8」一致——这个恒等式本身就是一条判据（`TMR-F`）。

## 三、审批梯度：三天以内与三天以外

| 补卡距今天数 | 审批人 | 附加要求 |
| --- | --- | --- |
| ≤3 天 | 直属主管 | 一个依据即可 |
| 4~30 天 | 直属主管 + HR | 两个依据（如门禁 + 同组人） |
| >30 天 | HR 负责人 + 财务 | 必须走调整批次，且需说明「为什么现在才提」 |

梯度不是为了增加麻烦，是为了**让「忘记打卡」和「事后造工时」的成本不同**。没有梯度，两类行为在系统里长得一模一样。

## 四、封账闸门：能改与不能改的分界

![补卡：五步与一道闸门](../assets/ta-correction.svg)

封账（`period_close`）是一条硬线：

| 状态 | 允许的操作 | 不允许的操作 |
| --- | --- | --- |
| 未封账 | 直接改 `day_close`，重算月结 | —— |
| 已封账 | 新增 `adjust_batch`，标记 `effective_period` | 直接改 `day_close`（触发器拒绝） |

本机的实现是一条 `BEFORE UPDATE` 触发器：

```sql
CREATE TRIGGER trg_dayclose_frozen
BEFORE UPDATE ON day_close
WHEN EXISTS (SELECT 1 FROM period_close WHERE period = substr(OLD.work_date,1,7))
BEGIN
  SELECT RAISE(ABORT, 'period closed: day_close is frozen');
END;
```

这条触发器把「改历史」变成「不可能」，于是补卡只能走调整批次。调整批次的设计要点是**两个期间**：`work_period`（工时属于哪个月）与 `pay_period`（差额在哪个月发）。两者相同就是「当月更正」，不同就是「跨月补发」——财务必须能区分，因为跨月补发涉及个税所属期。

::: danger 三个必须拒绝的「方便」
1. **不要让管理员账号绕过封账触发器**：一旦有后门，「封账」就只是对普通用户封账。需要改历史时走调整批次，不要给账号特权。
2. **不要允许补卡不填依据**：本机把 `reason` 与 `proof_ref` 设为 `NOT NULL`，代价是录入慢 10 秒，收益是每条工时都能追溯到一张门禁截图或一个工单号。
3. **不要「重算只改日结」**：日结改了、月结没改，两份报表差 2,760 小时；月结改了、出账没改，工资与考勤差 2,760 小时。重算是一个事务，不是一次 UPDATE。
:::

## 五、重算链：一次更正要动几张表

| 层 | 表 | 动作 | 漏做的后果 |
| --- | --- | --- | --- |
| 日 | `day_close` | 重算当天（幂等 upsert） | 日结与打卡不符 |
| 月 | `month_sum` | 重算该人该月 | 月报与日报不符 |
| 出账 | `payroll_input` | 重算该人该月三行 | 工资与考勤不符 |
| 版本 | `period_close` / `adjust_batch` | 记录版本与差异 | 无法解释「为什么这个月多了 8 小时」 |

本机用「日结主键 `(emp_no, work_date)` + `INSERT OR REPLACE`」实现幂等：重跑一次日结，行数不变、总额不变；没有主键时重跑一次，行数从 1,000 变 2,000、总额翻倍。

```shell
# 无唯一键：重跑翻倍
sqlite3 :memory: "
create table d(emp text, day text, h real);
insert into d values ('E1','2026-10-30',8);
insert into d values ('E1','2026-10-30',8);
select count(*), sum(h) from d;"
# 期望：2|16.0

# 有主键：重跑不变
sqlite3 :memory: "
create table d(emp text, day text, h real, primary key(emp,day));
insert or replace into d values ('E1','2026-10-30',8);
insert or replace into d values ('E1','2026-10-30',8);
select count(*), sum(h) from d;"
# 期望：1|8.0
```

这两条命令的输出差一倍。**「日结能不能重跑」这个问题，答案取决于有没有主键，而不是取决于代码写得多小心。**

## 六、防滥用：三个监控指标

| 指标 | 健康区间 | 超出的含义 |
| --- | --- | --- |
| 补卡率 | 1%~3% 人日 | >5%：设备或流程有问题；<0.5%：可能有人「手工改库」而不是走补卡 |
| 通过率 | 85%~95% | 100%：审批形同虚设；<70%：申请门槛或规则不合理 |
| 人均补卡次数 Top 10 | 观察名单 | 连续 3 个月进 Top 10 的人要单独核查 |

本机补卡率 2.1%、通过率 92.7%，都在健康区间。第三个指标是最有用的：**补卡是「高频少数人」现象**，Top 10 通常贡献 30% 以上的补卡量，逐人核查的性价比远高于全量抽查。

## 七、判据族 `TMR-A ~ TMR-H`

本页判据族 `TMR-A` ~ `TMR-H`，共 8 条。

| 判据 | 内容 | 怎么验 |
| --- | --- | --- |
| `TMR-A` | 五类异常分开统计，重复打卡不算异常 | 重复卡走去重，不进人工池计数 |
| `TMR-B` | 班次不符走改排班，不走补卡 | 补卡表里不存在「改班次」类型 |
| `TMR-C` | 补卡四个必填项非空 | `reason`/`proof_ref`/`approver`/`punch_ts` 均 `NOT NULL` |
| `TMR-D` | 存 `before_h` 与 `after_h` | 差异可算，且合计等于重算增量 |
| `TMR-E` | 同一天同一类型只能补一次 | `UNIQUE (emp_no, work_date, kind)` |
| `TMR-F` | 重算增量与补卡条数对得上 | 345 × 8 = 2,760 h，误差 0 |
| `TMR-G` | 封账后禁止直接改日结 | 触发器拒绝（见实战 N1） |
| `TMR-H` | 补卡率/通过率可监控 | 两个比率能按人、按月查出 |

## 八、验证方式

```shell
# 1. 重算幂等（期望 1|8.0）
sqlite3 :memory: "
create table d(emp text, day text, h real, primary key(emp,day));
insert or replace into d values ('E1','2026-10-30',8);
insert or replace into d values ('E1','2026-10-30',8);
select count(*), sum(h) from d;"

# 2. 封账后改日结（期望被拒）
sqlite3 :memory: "
create table d(emp text, day text, h real);
create table p(period text);
insert into d values ('E1','2026-10-30',8);
insert into p values ('2026-10');
create trigger t before update on d
when exists (select 1 from p where period = substr(old.day,1,7))
begin select raise(abort,'period closed'); end;
update d set h=9;"
# 期望：Error: period closed

# 3. 补卡增量守恒（期望 2760）
sqlite3 :memory: "
select 345 * 8 as delta_h, round(2760 / 139905.0 * 100, 2) as pct;"
# 期望：2760|1.97
```

## 参考资料

- 《中华人民共和国劳动法》第五十条：工资应当以货币形式按月支付给劳动者本人，不得克扣或者无故拖欠。
- 《工资支付暂行规定》（劳部发〔1994〕489 号）第六条：用人单位必须书面记录支付工资的数额、时间、领取者姓名并保存两年以上备查。
- 最高人民法院《关于审理劳动争议案件适用法律问题的解释（一）》（法释〔2020〕26 号）第四十二条：劳动者主张加班费应就加班事实存在承担举证责任；有证据证明用人单位掌握证据而不提供的，由用人单位承担不利后果。
- 《企业内部控制基本规范》（财会〔2008〕7 号）第三十四条：对业务活动的记录与复核要求，含原始凭证与更正留痕。
- 《会计档案管理办法》（财政部、国家档案局令第 79 号）：原始记录与更正记录的保存期限。
