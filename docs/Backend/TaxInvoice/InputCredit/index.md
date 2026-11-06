# 用途确认与进项抵扣

<p style="text-align:center;"><img src="../assets/tx-logo.png" alt="发票与增值税合规" style="zoom:75%;" /></p>

收到一张专票，系统里「发票已收」的标记亮了，会计把它入了成本——**但没有去税务数字账户确认用途**。于是这张票的税额既没抵扣、也没转出，就那样挂在库里。三个月后对账时发现「进项比票少」，谁也说不清少了哪几张。

::: tip 一句话理解
**「收到发票」和「取得抵扣权」是两件事，中间隔着一次受票方主动的声明（用途确认）。** 这张声明不写，进项就永远停在「可抵未抵」。
:::

本页判据族 `TXD-A` ~ `TXD-H`，共 8 条，定义在第六节。

## 一、用途确认：受票方的一次「声明」

公告 2024 年第 11 号 第十条：受票方取得数电票后，如需用于**申报抵扣增值税进项税额、成品油消费税或申请出口退税、代办退税、勾选成品油库存**的，应当通过**税务数字账户确认用途**；确认用途有误的，可以向主管税务机关申请更正。

这句话在数据模型上要求三件事：

| 要求 | 字段 | 为什么必须落库 |
| --- | --- | --- |
| 声明存在 | `usage_confirm.status` | 「没声明」与「声明为不抵扣」是两种完全不同的状态 |
| 声明时间 | `confirmed_at` | 抵扣所属期以它为准，不是发票日期 |
| 声明用途 | `purpose`（抵扣 / 出口退税 / 代办退税 / 不抵扣） | 不同用途进不同的申报栏次 |

```sql
CREATE TABLE usage_confirm (
  id          INTEGER PRIMARY KEY,
  invoice_id  INTEGER NOT NULL REFERENCES invoice(id),
  status      TEXT NOT NULL CHECK (status IN ('none','confirmed_for_deduction','confirmed_for_export','not_deductible')),
  purpose     TEXT,
  confirmed_at TEXT,
  period      TEXT,                      -- 抵扣所属期 YYYY-MM
  UNIQUE (invoice_id)
);
```

::: danger 「不抵扣」也必须是一条记录
最常见的错误是把「不抵扣」当成「没有记录」。结果是：一张本该不抵扣的票（比如用于集体福利），因为没记录，在月度对账时被算进「漏勾选」，财务去补勾——**补勾就变成了违规抵扣**。声明「不抵扣」是一次主动选择，必须留痕。
:::

![进项抵扣链与留抵结转](../assets/tx-deduction-chain.svg)

## 二、三张清单：可抵、不可抵、要转出

进项不是一个布尔值，而是三份清单的交集运算：

| 清单 | 内容 | 工程表达 |
| --- | --- | --- |
| **可抵清单** | 取得的增值税专用发票、海关缴款书、部分计算抵扣凭证 | `deductible = 1` 且 `purpose = 抵扣` |
| **不可抵清单** | 用于简易计税项目、免税项目、集体福利或个人消费的购进，以及非正常损失对应的进项等 | `deductible = 0` + `reason_code` |
| **转出清单** | 已抵扣后用途改变（用于免税、集体福利、非正常损失）或发生红冲 | `input_transfer_out` 表一行 |

三者之间有一条时间上的关系：**今天可抵的，明天可能变成要转出的**。所以 `deductible` 不能是一个「一次写死」的字段，而要有变更历史：

```text
2026-11-05  确认用途 = 抵扣        → 进项 +13,000
2026-12-20  用途改变（转集体福利用途）→ 转出 13,000（当期）
```

## 三、留抵：不是费用，是资产

《增值税法》第十四条：一般计税方法下，应纳 = 当期销项 − 当期进项；进项大于销项的部分，纳税人**可以选择结转下期继续抵扣，或者申请退还**。

这条规定对系统的影响是：**「本月应纳 = 0」不等于「本月没有税」**。留抵是挂在账上的资产，下个月会自动抵掉。

::: danger 本机实测：把留抵按月清零，一年白缴 468 万
某月销项 1,300,000、进项 1,690,000：

| 处理方式 | 本月应纳 | 留抵余额 | 12 个月累计多缴 |
| --- | --- | --- | --- |
| 正确：结转下期 | 0 | **390,000** | 0 |
| 错误：月末清零 | 0（看着一样） | 0 | **4,680,000** |

注意「本月应纳」两种写法**都是 0**——所以在利润表、在纳税申报主表的「本期应纳税额」栏，两种做法看起来完全一样。差异只体现在**下个月**：清零的做法下个月不能抵扣那 390,000，于是实缴多出来。这就是留抵错误「当期无感、次期爆发」的原因。
:::

留抵的工程要求：

1. 必须有 `carry_forward`（结转）表，字段 `(taxpayer_id, from_period, to_period, amount)`；
2. 申报表的「上期留抵」必须**从这张表读**，不许手填；
3. 选择「申请退还」时，留抵余额要减、退税收入要单独记账，不能冲减销项。

## 四、勾选遗漏：一个百分比，一笔真金白银

「漏勾」是受票方最常见的失败，因为它是**沉默的**：票在库里、金额对得上、成本也入了，只是税额没抵。

::: danger 本机实测：5,000 张进项，遗漏 2% 就是 9.3 万
5,000 张进项票（不含税 10.00 ~ 20,000.00，税率 13%/9%/6% 随机），进项税额合计 **4,665,397.04**。按不同遗漏率计算少抵税额：

| 遗漏率 | 少抵税额（元） | 相当于多缴 |
| --- | --- | --- |
| 0.5% | **23,326.99** | 一个月的水电 |
| 2% | **93,307.94** | 一个小组的人力 |
| 5% | **233,269.85** | 一次审计的罚款起点 |

遗漏率 2% 听上去很小，但它是**每 50 张票漏 1 张**——在人工勾选的流程里，这个数字非常现实。
:::

对付漏勾只有一种可验证的办法：**月度三口径差集**。拿「发票侧已开（我方为受票方）」「用途确认侧已勾」「申报侧已抵」三个集合做差，把差集落到票号上（见 [申报、对账与度量](../Filing/index.md)）。

## 五、两条链与一张对账表

```text
进项链：收票(invoice) → 确认用途(usage_confirm) → 计入申报(filing_line) → 抵扣/转出
销项链：开票(invoice) → 交付(delivery)          → 计入申报(filing_line) → 应纳
```

两条链在「申报」处汇合，所以申报表本质上是**两张对账表的并集**：

| 报表栏次 | 数据来源 | 必须满足 |
| --- | --- | --- |
| 销项税额 | `invoice`（蓝票，`is_red=0`）− 红票 | = 当期已开具票面税额之和 |
| 进项税额 | `usage_confirm`（已确认抵扣）+ 计算抵扣 | = 当期确认用途的票面税额之和 |
| 进项转出 | `input_transfer_out` | = 当期转出记录之和 |
| 上期留抵 | `carry_forward` | = 上期期末留抵 |
| 应纳税额 | 销项 − 进项 + 转出 − 上期留抵 | 必须 ≥ 0，负数转留抵 |

## 六、判据：进项抵扣

| 判据 | 约定 | 定错了会怎样 | 怎么验证 |
| --- | --- | --- | --- |
| `TXD-A` | 每张进项票必须有一条 `usage_confirm` 记录，「不抵扣」也是记录 | 不抵扣被误算成漏勾，补勾即违规抵扣 | 进项票数 = `usage_confirm` 行数（含 `not_deductible`） |
| `TXD-B` | 抵扣所属期以 `confirmed_at` 为准，不是发票日期 | 跨月抵扣会让两个月申报都错 | `filing_line.period` 与该期 `usage_confirm.confirmed_at` 同月 |
| `TXD-C` | `deductible` 的变更必须留历史，不得原地覆盖 | 用途改变后无法证明「何时变的、为何变」 | 存在 `deductible_history` 或审计表，变更可追 |
| `TXD-D` | 不可抵扣必须有 `reason_code`（简易计税 / 免税 / 集体福利 / 个人消费 / 非正常损失等） | 无法解释「为什么这张不抵」 | `deductible = 0` 的行 `reason_code` 非空率 100% |
| `TXD-E` | 留抵必须落 `carry_forward` 表并逐期递推，禁止月度清零 | 本月应纳同样是 0，但下月多缴（本机读数：12 个月 468 万） | `carry_forward` 存在；上期留抵 = 上期期末余额 |
| `TXD-F` | 申报表的「上期留抵」必须从 `carry_forward` 读，不许手工填 | 手填会与实际余额脱钩，且无法复算 | 申报行有 `source = 'carry_forward'` 标记或等价约束 |
| `TXD-G` | 「已开具未确认用途」的票必须在月度差集中出现（漏勾候选） | 2% 的遗漏就是 9.3 万（本机读数） | 差集查询能列出票号，条数与人工抽样一致 |
| `TXD-H` | 红字票到达后必须产生当期转出记录，禁止只冲应付 | 虚抵（见 [红冲与作废](../RedFlush/index.md)） | 红票数 = 转出记录数（已抵扣场景） |

## 七、验证方式

```shell
# 1) 进项票是否都有用途确认记录（期望 0）
sqlite3 tax.db "SELECT COUNT(*) FROM invoice i LEFT JOIN usage_confirm u ON u.invoice_id=i.id
WHERE i.direction='in' AND u.id IS NULL;"

# 2) 漏勾候选：已确认但未进申报（期望 0）
sqlite3 tax.db "SELECT i.invoice_no FROM usage_confirm u JOIN invoice i ON i.id=u.invoice_id
LEFT JOIN filing_line f ON f.invoice_id=i.id
WHERE u.status='confirmed_for_deduction' AND f.id IS NULL;"

# 3) 留抵递推：上期期末 = 本期期初（期望 0）
sqlite3 tax.db "SELECT a.period FROM carry_forward a JOIN carry_forward b
ON b.period = strftime('%Y-%m', date(a.period || '-01', '+1 month'))
WHERE a.closing <> b.opening;"

# 4) 转出与红票数量一致（期望相等）
sqlite3 tax.db "SELECT (SELECT COUNT(*) FROM input_transfer_out),
                      (SELECT COUNT(*) FROM invoice WHERE is_red=1 AND direction='in');"
```

## 参考资料

- [开具、交付与额度](../Issuance/index.md)
- [红冲与作废](../RedFlush/index.md)
- [申报、对账与度量](../Filing/index.md)
- 《中华人民共和国增值税法》第十四条（应纳 = 销项 − 进项；留抵结转或退还）：<https://www.chinatax.gov.cn/chinatax/n810219/n810780/c5237361/content.html>
- 国家税务总局公告 2024 年第 11 号 第十条（用途确认）：<https://www.gov.cn/zhengce/zhengceku/202411/content_6989164.htm>
