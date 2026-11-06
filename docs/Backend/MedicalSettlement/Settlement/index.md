# 结算清单与基金支付：12 个数怎么压成 1 个支付额

出院结算窗口前排着队，患者在等一个数：我要掏多少。窗口后面的系统在算另外三个数：医院收了多少、基金付了多少、这个数能不能被医保中心认可。这一页讲这三个数怎么从 12 个清单项算出来，以及为什么恒等式比公式更重要。

## 一、结算清单的 12 项

医保结算清单有 190 个数据元，真正参与金额计算的只有 12 项。本册取的是最小可用子集：

| # | 项目 | 本机口径 | 与其他项的关系 |
| --- | --- | --- | --- |
| 1 | 医疗总费用 | 明细合计 | = 2 + 5 |
| 2 | 医保内金额 | 甲类 + 乙类 − 乙类先自付 | 基数来源 |
| 3 | 起付线 | 1,200（三级） | 从基数里减 |
| 4 | 乙类先自付 | 乙类 × 10% | 从基数里减 |
| 5 | 自费金额 | 丙类全额 | 不进基数 |
| 6 | 统筹基金支付 | 基数 × 85% | 本次结算的主角 |
| 7 | 大病保险支付 | 封顶后接续 | 第二层 |
| 8 | 医疗救助 | 困难身份 | 第三层 |
| 9 | 公务员补助 | 本册不建模 | — |
| 10 | 个人账户支付 | 本册不建模 | — |
| 11 | 个人现金支付 | 自付 − 账户 | 患者掏的钱 |
| 12 | 医院承担 | 减免、欠费 | 不进基金 |

![结算清单：把明细压成 12 个数，再压成 1 个基金支付额](../assets/md-settle.svg)

## 二、四步公式

```text
① 医保内金额 = 总费用 − 自费金额
② 基数       = 医保内金额 − 起付线 − 乙类先自付
③ 统筹支付   = 基数 × 报销比例
④ 封顶       = MIN(统筹支付, 年度剩余额度)
```

本机 3,000 例的结果：

| 项 | 金额（元） | 占比 |
| --- | --- | --- |
| 明细合计（总费用） | 50,021,177.78 | 100.00% |
| 统筹基金支付 | 35,571,654.59 | 71.11% |
| 患者自付 | 14,449,523.19 | 28.89% |
| 基金次均 | 11,857.22 | — |
| 自付次均 | 4,816.51 | — |

自付占比 28.89% 这个数值得记住：它包含起付线、乙类先自付、丙类全自费、以及基数内按比例自付四块。**只报「报销比例 85%」是不完整的**——85% 是第四步的比例，不是患者实际感受的报销水平。

## 三、恒等式比公式重要

公式可能写错，恒等式不会：

```text
fund_cents + self_cents = total_cents
```

本机的 `settle` 表把它写成 `CHECK`：

```sql
CREATE TABLE settle (
  case_id          TEXT PRIMARY KEY REFERENCES case_hdr(case_id),
  pt_id            TEXT    NOT NULL,
  settle_date      TEXT    NOT NULL,
  policy_year      TEXT    NOT NULL,          -- 由出院日生成，跨年结算不变
  total_cents      INTEGER NOT NULL CHECK (total_cents >= 0),
  deductible_cents INTEGER NOT NULL CHECK (deductible_cents >= 0),
  b_self_cents     INTEGER NOT NULL CHECK (b_self_cents >= 0),
  c_cents          INTEGER NOT NULL CHECK (c_cents >= 0),
  base_cents       INTEGER NOT NULL CHECK (base_cents >= 0),
  fund_cents       INTEGER NOT NULL CHECK (fund_cents >= 0),
  self_cents       INTEGER NOT NULL CHECK (self_cents >= 0),
  cap_hit          INTEGER NOT NULL DEFAULT 0 CHECK (cap_hit IN (0,1)),
  CHECK (fund_cents + self_cents = total_cents),
  CHECK (base_cents = MAX(total_cents - deductible_cents - b_self_cents - c_cents, 0))
);
```

两条 `CHECK` 分别守住两件事：

1. **钱不会凭空多出来或少掉**（`fund + self = total`）；
2. **基数可以复算**（`base` 必须等于四个数的差，且不为负）。

::: danger 结算实现的四个坑
1. **逐项四舍五入再相加。** 三行各 `ROUND(x*0.85)` 之和，与先加再 `ROUND` 差 1~2 分。规则是「先算总额再舍入」，且只在最后一层舍入一次。
2. **基数为负时直接取负。** 起付线大于总费用时（小额门诊、低费用住院），基数为负会让 `基金 = 负数`，等于医院倒贴。必须 `MAX(..., 0)`。
3. **封顶截断后没回写 `self`。** 基金被截断，差额必须进 `self`，否则恒等式破。
4. **`policy_year` 用结算日生成。** 12 月 31 日出院、1 月 3 日结算的病例会被算进新年度，年度累计全错。
:::

## 四、报销比例不是常数

同一个「85%」，在不同人身上是不同的：

| 因素 | 影响 | 本册处理 |
| --- | --- | --- |
| 在职 / 退休 | 退休通常高 3~8 个百分点 | 统一 85%，参数化留口 |
| 年龄 | 部分地区 70 岁以上上浮 | 不建模，标注 |
| 医院等级 | 三级比例低于二级（引导分级诊疗） | 三级 85%，二级 88% |
| 连续参保年限 | 部分统筹区逐年上浮 | 不建模 |
| 病种 | 部分单病种另有定额 | 不建模 |

**这些差异必须进参数表，不能写进代码。** 本册的做法：

```sql
CREATE TABLE reimb_policy (
  policy_id    TEXT PRIMARY KEY,
  policy_year  TEXT NOT NULL,
  hosp_level   TEXT NOT NULL CHECK (hosp_level IN ('1','2','3')),
  emp_status   TEXT NOT NULL CHECK (emp_status IN ('ACTIVE','RETIRED')),
  ratio        REAL NOT NULL CHECK (ratio BETWEEN 0 AND 1),
  UNIQUE (policy_year, hosp_level, emp_status)
);
```

有了这张表，「今年三级在职是 85% 还是 84%」变成一个 `UPDATE`，而不是一次发版。

## 五、结算时点：出院即结与后付制

| 模式 | 做法 | 医院承担 | 患者感受 |
| --- | --- | --- | --- |
| 出院即结 | 出院当天算出基金与自付，患者只付自付 | 垫付基金部分，等医保拨付 | 好（当场知道花多少） |
| 后付制 | 先按明细收全款，事后报销 | 无垫付，但患者要先垫 | 差（要跑报销） |
| 混合 | 出院预结，月度清算补差 | 垫付 + 差额风险 | 中 |

本册按「出院即结」建模，因此医院账上会有一笔**应收医保款**（3,557.17 万元），它在[对账](../Reconciliation/index.md)里变现。这笔钱的时间差就是医院的现金流成本——一个月结算一次，等于 3,557 万被占用一个月。

::: tip 结算日期与出院日期必须分开存
本机 **33.90%（1,017 例）** 的病例跨月结算、**1.70%（51 例）** 跨年结算。如果只存一个日期，跨月归属与年度累计必然出错。这不是「多存一列」的问题，是「两个日期各自服务一批规则」的问题。
:::

## 六、判据族 `MIP-A ~ MIP-H`

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `MIP-A` | 恒等式 `fund+self=total` 成立 | `CHECK` 存在且违例 0 行 | `settle` DDL |
| `MIP-B` | 基数可复算且非负 | 第二条 `CHECK` | `settle` DDL |
| `MIP-C` | 只在最后一层舍入一次 | 逐例 `base*ratio` 与 `fund` 差 ≤ 1 分 | 结算函数 |
| `MIP-D` | `policy_year` 由出院日生成 | 跨年 51 例的 `policy_year` 全等于出院年 | 结算写入 |
| `MIP-E` | 比例来自参数表 | 代码里无字面量 `0.85` | `reimb_policy` |
| `MIP-F` | 封顶截断的差额进 `self` | 7 例 `cap_hit=1` 且恒等式仍成立 | 结算函数 |
| `MIP-G` | 基金与自付的次均可复算 | 11,857.22 / 4,816.51 | 报表 SQL |
| `MIP-H` | 结算清单 12 项可导出 | 导出 12 列，缺一列即失败 | 导出接口 |

## 七、验证方式

```shell
# 1. 恒等式违例（期望 0）
sqlite3 ms.db "SELECT COUNT(*) FROM settle WHERE fund_cents + self_cents <> total_cents;"
# 期望输出：0

# 2. 基数复算违例（期望 0）
sqlite3 ms.db "SELECT COUNT(*) FROM settle
  WHERE base_cents <> MAX(total_cents - deductible_cents - b_self_cents - c_cents, 0);"
# 期望输出：0

# 3. 基金与自付的次均（期望 11857.22 与 4816.51）
sqlite3 ms.db "SELECT ROUND(SUM(fund_cents)/100.0/COUNT(*), 2), ROUND(SUM(self_cents)/100.0/COUNT(*), 2) FROM settle;"

# 4. 跨年结算的 policy_year 是否都等于出院年（期望 0 行错）
sqlite3 ms.db "SELECT COUNT(*) FROM settle s JOIN case_hdr h USING(case_id)
  WHERE substr(s.settle_date,1,4) <> substr(h.discharge_at,1,4)
    AND s.policy_year <> substr(h.discharge_at,1,4);"
# 期望输出：0

# 5. 封顶病例的恒等式（期望 0）
sqlite3 ms.db "SELECT COUNT(*) FROM settle WHERE cap_hit=1 AND fund_cents + self_cents <> total_cents;"
# 期望输出：0
```

::: tip 第 3 条为什么不用 `AVG(fund_cents)`
`AVG` 在 SQLite 里返回浮点，两位小数还要再 `ROUND`；用 `SUM/COUNT` 可以先做整数除法再舍入一次，避免「平均值的平均值」误差。金额类的聚合，**先求和再除**是通用纪律。
:::

## 参考资料

- 国家医疗保障局《医疗保障基金结算清单填写规范》：190 项数据元定义与填报口径。
- 国家医疗保障局《基本医疗保险定点医疗机构医疗服务协议范本》：出院结算、月度清算、年度清算的时点要求。
- 国务院《关于建立统一的城乡居民基本医疗保险制度的意见》（国发〔2016〕3 号）：报销比例与分级诊疗的挂钩原则。
- 与本页相邻：[起付线、封顶线与年度累计](../Deductible/index.md)（第 3 步的输入）、[高低倍率与结余留用](../Outlier/index.md)（结算之后的清算）、[对账、跨月归属与冲红](../Reconciliation/index.md)（这个数怎么变现）。
