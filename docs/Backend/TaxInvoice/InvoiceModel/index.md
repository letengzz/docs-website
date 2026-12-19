# 发票模型与 20 位号码

<p style="text-align:center;"><img src="../assets/tx-logo.png" alt="发票与增值税合规" style="zoom:75%;" /></p>

发票表最常见的两个字段错误，都不报错：一是**号码存成整数**（`BIGINT` 装不下 20 位），二是**合计只存价税合计**（税额靠反算）。前者在换数据库或导出 CSV 时才暴露，后者在第一次红冲时暴露。

::: tip 一句话理解
**发票是一张「头 + 行 + 三段合计」的窄表**，号码是**字符串**，金额是**三列**，状态是**三个独立字段**。这四条定下来，后面六章才有地方站。
:::

本页判据族 `TXM-A` ~ `TXM-H`，共 8 条，定义在第六节。

## 一、票种矩阵：先分清「票的种类」与「票的介质」

日常说的「专票 / 普票」是**票种**（决定能不能抵扣），「数电票 / 纸票」是**介质**（决定怎么交付与归档）。二者是两条独立的轴，不能合成一个枚举：

| 票种 | 能否抵扣进项 | 典型用途 | 数电票里的票面名称 |
| --- | --- | --- | --- |
| 增值税专用发票 | **能** | 企业间货物、服务交易 | 电子发票（增值税专用发票） |
| 增值税普通发票 | **不能** | 面向个人、免税项目、不得抵扣的采购 | 电子发票（普通发票） |
| 航空运输电子客票行程单 | 能（按 9% 计算抵扣） | 差旅 | 电子发票（航空运输电子客票行程单） |
| 铁路电子客票 | 能（按 9% 计算抵扣） | 差旅 | 电子发票（铁路电子客票） |
| 机动车 / 二手车销售统一发票 | 能 | 车辆交易 | 电子发票（机动车销售统一发票）等 |

::: info 数电票的基本形态（公告 2024 年第 11 号）
数电票是《发票管理办法》中「电子发票」的一种：**号码全国统一赋予、开票额度智能授予、信息经税务数字账户在征纳双方之间自动流转**，与纸质发票**具有同等法律效力**，且为**单一联次**、以数字化形态存在。票面基本内容包括发票名称、发票号码、开票日期、购买方信息、销售方信息、项目名称、规格型号、单位、数量、单价、金额、税率/征收率、税额、合计、价税合计、备注、开票人。
:::

工程的差别在于：纸质票时代「作废」是一个动作（把纸撕掉），数电票时代没有纸可撕，**只能红冲**。这一点决定了 [红冲与作废](../RedFlush/index.md) 那一章为什么把「作废」写成一个只对存量纸票生效的分支。

## 二、20 位号码：五位有意义，十五位是顺序码

数电票号码共 20 位，含义是官方定死的：

| 位 | 长度 | 含义 | 工程含义 |
| --- | --- | --- | --- |
| 1–2 | 2 | 公历年度后两位 | **跨年重置**，不能当全局自增 |
| 3–4 | 2 | 开票方所在省级税务局区域代码 | 同一集团多省开票时，号码段天然分片 |
| 5 | 1 | 开具渠道等信息 | 渠道变更会让同一区域的号码「跳段」 |
| 6–20 | 15 | 顺序编码 | 唯一性只在「年度 + 区域 + 渠道」内成立 |

![20 位发票号码的分段与工程含义](../assets/tx-number-anatomy.svg)

由此得到三条硬结论：

1. **号码必须按字符串存**。20 位十进制最大接近 10²⁰，超过 64 位有符号整数的上限（约 9.22×10¹⁸）。用 `INTEGER` 存不会报错，会静默变成浮点。
2. **不能靠号码排序推断开票先后**。同一时刻不同渠道各自取号，号码大小与时间无关；排序要用 `issued_at`。
3. **不能把「号码唯一」当成「业务唯一」**。号码是开票服务给的，业务唯一性必须另有键（见 [开具、交付与额度](../Issuance/index.md)）。

::: danger 本机实测：存成整数会静默丢精度
```python
# SQLite 里 num_int 声明为 INTEGER，插入 20 位号码字符串
# 读回：2.6210000000012345e+19   → typeof 变成 real
# 与原文相等？False
# 存 TEXT：与原文相等？True
```
更隐蔽的是**前导零**：`00123456789012345678` 存进 `INTEGER` 读回 `123456789012345678`——前两位的年份信息（`00`）直接消失，而这张票在纸面上写着 20 位。**号码列的类型选错，等于把「这张票是哪一年的」这句话删掉。**
:::

```sql
-- 正确写法：文本 + 长度约束 + 前两位是年份的合理性检查
CREATE TABLE invoice (
  id            INTEGER PRIMARY KEY,
  invoice_no    TEXT    NOT NULL CHECK (length(invoice_no) = 20),
  invoice_year  INTEGER NOT NULL,          -- 显式冗余，便于按年分区
  invoice_type  TEXT    NOT NULL CHECK (invoice_type IN ('special','normal','transport','railway','vehicle')),
  invoice_status TEXT   NOT NULL CHECK (invoice_status IN ('draft','issued','delivered','red_flushed','void')),
  net_amount    INTEGER NOT NULL,          -- 单位：分
  tax_amount    INTEGER NOT NULL,
  gross_amount  INTEGER NOT NULL,
  CHECK (gross_amount = net_amount + tax_amount),
  CHECK (invoice_year = 2000 + CAST(substr(invoice_no,1,2) AS INTEGER))
);
CREATE UNIQUE INDEX ux_invoice_no ON invoice(invoice_no);
```

## 三、三段合计：行 → 合计 → 价税合计

票面有三处金额，且必须层层成立：

```text
行（line）      : net_i, rate_i, tax_i = round(net_i × rate_i)
合计（summary） : net = Σ net_i   tax = Σ tax_i
价税合计（gross）: gross = net + tax
```

三条等式，缺一条就会出现「票面自己跟自己不对」：

| 等式 | 不成立时发生了什么 | 谁会先发现 |
| --- | --- | --- |
| `tax_i = round(net_i × rate_i)` | 行税额是「抄来的」，红冲时对不上 | 受票方勾选校验 |
| `net = Σ net_i` | 折扣摊分被四舍五入吃掉 | 客户对账 |
| `gross = net + tax` | 价税合计是另算的，与资金流差 1 分 | 应收账款 |

![三层合计与三条等式](../assets/tx-three-sum.svg)

金额单位统一用**分**（整数），是本册的一个强约定：用浮点存金额，`0.1 + 0.2` 那一类误差会在跨 10 万行汇总时变成真实的 1 分差，而 1 分在申报表上就是一行差异。

## 四、状态：三个字段，不是一个枚举

```text
invoice.invoice_status : draft → issued → delivered → red_flushed
                                    ↘ void（仅存量纸票）
delivery.delivery_status: pending → sent → acked / bounced
usage_confirm.status    : none → confirmed_for_deduction / confirmed_for_export / not_deductible
```

三者的关系不是「一条流水线」，而是**三条并行的时间线**：发票可能已交付但受票方永远不确认用途（个人消费者），也可能未交付却被对方从税务数字账户里拉到并确认了用途（自动归集）。

::: danger 把三个状态合成一个 `status` 会丢什么
合成之后，`status = 'delivered'` 这一个值同时承担了三件事：票开了、送到了、对方会抵。于是三个问题永远答不上来——① 这张票送达了没有？② 对方确认用途了吗？③ 如果对方不抵，我们能不能开出「不抵扣」的证明？合并状态表的代价不是多写两个字段，而是**这三种问题在事故复盘时一个都答不出**。
:::

## 五、额度：一个自然月、不含税、全渠道共用

税务机关按纳税人的风险程度、信用级别、实际经营情况授予**发票总额度**，含义是**一个自然月内开具总金额（不含增值税）的上限**，并动态调整。工程上有三个容易写错的点：

1. **口径是不含税**。用价税合计去比额度，会把额度算小约 13%（按 13% 税率），月末提前「开不出票」。
2. **周期是自然月**，不是滚动 30 天，也不是开票日起算。
3. **同一纳税人的不同开票渠道共用同一个额度**（数电票与纸质专票、普票共用），所以额度必须按「纳税人 + 自然月」汇总，不能按渠道各算一份。

```sql
-- 额度校验：本月已开（不含税，只算蓝票，红票冲减）
SELECT :net_amount
     + COALESCE((SELECT SUM(net_amount) FROM invoice
                  WHERE seller_id = :seller_id
                    AND invoice_year = :year
                    AND strftime('%Y-%m', issued_at) = :month
                    AND invoice_status <> 'void'), 0)
     - COALESCE((SELECT SUM(net_amount) FROM invoice
                  WHERE seller_id = :seller_id
                    AND invoice_year = :year
                    AND strftime('%Y-%m', issued_at) = :month
                    AND is_red = 1), 0) AS used_after
FROM (SELECT 1);
-- 判据：used_after <= quota.monthly_limit
```

## 六、判据：发票模型

| 判据 | 约定 | 定错了会怎样 | 怎么验证 |
| --- | --- | --- | --- |
| `TXM-A` | `invoice_no` 必须是 **TEXT**，长度恰为 20，且建唯一索引 | 存整数会静默变浮点、丢前导零（本机读回 `2.621e+19`） | `PRAGMA table_info(invoice)` 中 `invoice_no` 的 type 含 `TEXT`；插入 `'00123…'` 后读回相等 |
| `TXM-B` | 表头必须有 `net_amount` / `tax_amount` / `gross_amount` 三列，且有 `gross = net + tax` 约束 | 只有价税合计时，税额靠反算，红冲必差 1 分 | 尝试插入 `gross ≠ net + tax` 的行，必须被约束拒绝 |
| `TXM-C` | 票种与介质**分两列**：`invoice_type`（票种）与 `medium`（数电/纸质） | 合并后无法回答「这张纸票能不能作废」 | 两列同时存在，且各自有 CHECK 值域 |
| `TXM-D` | 税率与征收率分属两个枚举（`rate` / `levy`），不得共用一个字段 | 「3% 征收率」会被「从高适用」逻辑当成低税率 | `line.rate_type` 值域只含 `rate`、`levy`、`zero`；`levy` 行的 `rate_value` 只能为 `0.03` |
| `TXM-E` | `invoice_year` 必须与号码前两位一致（显式冗余 + 约束） | 跨年数据混在一起，年度统计与稽查追溯都错 | 插入号码与 `invoice_year` 不匹配的行必须被拒 |
| `TXM-F` | 发票的三个状态字段（开票/交付/用途）**分别落库**，不合并 | 合并后「已开未回」「未抵」两类问题无法回答 | 三张表或三个字段存在；`status` 单一枚举视为不满足 |
| `TXM-G` | 每行必须有 `rate_type` + `rate_value` + `tax_amount`，且 `tax_amount = round(net × rate)` | 行税额与行税率脱钩，重算不平 | 对全部行跑 `ABS(tax_amount - ROUND(net_amount*rate_value)) <= 1`，违规数 0 |
| `TXM-H` | 额度按「纳税人 + 自然月 + 不含税」汇总，蓝票累加、红票冲减 | 按含税算会提前撞额度；按渠道各算会超开 | 额度查询返回的 `used_after` 与 `SELECT SUM(net_amount)` 手算一致 |

## 七、验证方式

```shell
# 1) 建表后检查号码列类型（应为 TEXT）
sqlite3 :memory: "CREATE TABLE invoice(invoice_no TEXT); PRAGMA table_info(invoice);" | awk -F'|' '{print $3}'
# 期望：TEXT

# 2) 前导零是否保留
sqlite3 :memory: "CREATE TABLE t(n TEXT); INSERT INTO t VALUES('00123456789012345678'); SELECT n, length(n) FROM t;"
# 期望：00123456789012345678|20

# 3) 三层恒等式（在有数据的库上跑，期望 0 行）
sqlite3 tax.db "SELECT invoice_no FROM invoice WHERE gross_amount <> net_amount + tax_amount;"
# 期望：无输出
```

## 与「航空客运与常旅客里程结算」专题的分工（第 286 天补充）

| 本页讲什么 | 航空专题讲什么 | 为什么不能互相替代 |
| --- | --- | --- |
| 发票票面要素（本页讲 增值税发票的开具与抵扣） | 航空运输电子客票行程单的票价/燃油/税分列 | 那边管发票能不能抵，本册管票款四数怎么分列不混算 |

航空专题入口：[航空客运与常旅客里程结算](../../AirlineOperations/index.md)。

**一页一坑**：实付 = 票价 + 税 + 燃油，燃油占实付 9.96%、税 7.43%；把燃油塞进 base_fare 会让退票费按抬高后的基数算，两种退票口径实测差 127.9%。

## 与「加油站油品进销存与税控结算工程」的分工（第 291 天补充）

| 那边讲什么 | 本册讲什么 | 为什么不互相替代 |
| --- | --- | --- |
| 票面要素、开具与额度、行级明细 | 申报数怎么从泵码折标得来、离线漏传怎么补 | 那边管一张票长什么样，本册管「一张票背后的升数是怎么算出来的」 |

**该页特有的一个坑**：票面按**实升**开（顾客加了多少升），申报按**标升**计（折到 20℃），两者差 0.75%（本机 31.03℃ 时）——票与申报不是同一个数，中间要留 `vcf` 快照；补传的税控数据必须带**原业务日期**，否则开票期与申报期错位（本机离线罐日 16/2,160 = 0.74%，永久缺 2 个漏计 7,865.3 L，约 6,986 元销项）。见 [税控、价税分离与申报](../../FuelStationOps/TaxControl/index.md)。

## 与「电信计费与话单批价工程」专题的分工（第 292 天补充）

| 维度 | 本页 | 电信计费专题 |
| --- | --- | --- |
| 管什么 | 价税分离、开票、红冲与抵扣 | 出账时逐条拆税与汇总拆税差 2,460.55 元 |
| 边界 | 票面合规 | 舍入口径与应收（见 [账务出账](../../TelecomBilling/Billing/index.md)） |

**一页一坑**：逐条拆税 `260,730.16` 元与汇总拆税 `263,190.71` 元差 `2,460.55` 元。票面按汇总开、账里按逐条算，两边都能自证；先定口径再对账，见 [账务出账](../../TelecomBilling/Billing/index.md)。

## 参考资料

- [价税分离与税额计算](../PriceTaxSplit/index.md)
- [开具、交付与额度](../Issuance/index.md)
- 国家税务总局公告 2024 年第 11 号（含 20 位号码规则与票面要素）：<https://www.gov.cn/zhengce/zhengceku/202411/content_6989164.htm>
- 全国增值税发票查验平台：<https://inv-veri.chinatax.gov.cn>
