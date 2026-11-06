# 归档、查验与举证

<p style="text-align:center;"><img src="../assets/tx-logo.png" alt="发票与增值税合规" style="zoom:75%;" /></p>

三年后税务来查一笔进项，你打开归档目录：PDF 在、号码对、金额对——但**没有一张能证明「这份 PDF 就是当时那一版」**的记录。文件是真的，证据链是断的。

::: tip 一句话理解
**归档不是「把文件存起来」，而是「让三年后的陌生人能独立复现你当年的判断」。** 复现需要三件东西：原件、元数据、校验值。
:::

本页判据族 `TXA-A` ~ `TXA-H`，共 8 条，定义在第六节。

## 一、归档的三件套

一张数电票的归档物，必须同时包含三层：

| 层 | 内容 | 作用 | 缺失后果 |
| --- | --- | --- | --- |
| **原件层** | 版式文件（OFD / PDF） | 票面的法定呈现 | 只有数据库字段时，无法证明「票面长这样」 |
| **元数据层** | 号码、开票日期、双方信息、金额三列、税率、税额、状态 | 可检索、可统计、可对账 | 只有 PDF 时，2,000 张票无法按月汇总 |
| **校验层** | 原件 SHA-256 + 归档时间 + 归档人 | 证明「文件没被换过」 | 无法排除「事后替换 PDF」 |

```sql
CREATE TABLE archive_pack (
  id           INTEGER PRIMARY KEY,
  invoice_id   INTEGER NOT NULL REFERENCES invoice(id),
  file_path    TEXT    NOT NULL,          -- 相对路径，不放绝对路径
  file_sha256  TEXT    NOT NULL CHECK (length(file_sha256) = 64),
  meta_json    TEXT    NOT NULL,          -- 票面元数据快照
  archived_at  TEXT    NOT NULL,
  archived_by  TEXT    NOT NULL,
  UNIQUE (invoice_id)
);
```

::: danger 只存 PDF、不存校验值 = 没有归档
「文件在不在」与「文件对不对」是两个问题。没有校验值时，你只能证明「这里有一个叫 2621…pdf 的文件」，不能证明「它是当年那张票」——而这两句话在稽查面前的分量完全不同。校验值必须是**归档时算的**，不能是导出时补算的。
:::

## 二、留存年限：按档案类别分档，不按「发票」分档

电子会计凭证的归档要求，与纸质凭证一致地受会计档案规则约束。年限不是一个数，而是按类别分档：

| 档案类别 | 最低保管期限 | 说明 |
| --- | --- | --- |
| 会计凭证（含原始凭证、记账凭证） | **30 年** | 发票作为原始凭证，落在这一档 |
| 会计账簿 | **30 年** | 总账、明细账、日记账等 |
| 财务会计报告（年度） | **永久** | 年度决算、审计报告 |
| 财务会计报告（月、季） | **10 年** | 月度、季度报表 |
| 银行对账单、余额调节表 | **10 年** | 与资金相关 |

工程要求：`archive_pack` 必须带 `retention_until`，且**按类别算**，不能全库一个 10 年：

```sql
-- 按类别计算到期日（以归档日为起点）
UPDATE archive_pack SET retention_until = date(archived_at, '+30 years')
WHERE doc_class = 'voucher';        -- 凭证类 30 年
UPDATE archive_pack SET retention_until = '9999-12-31'
WHERE doc_class = 'annual_report';  -- 年报永久
```

::: warning 纸质打印件不能替代电子原件
以电子会计凭证的**纸质打印件**作为报销入账归档依据的，必须**同时保存**该纸质件的**电子会计凭证**。所以「打印出来装订成册」不是归档完成的标志，电子原件与元数据才是。这条对系统的直接影响是：归档表的主键必须是**发票**，不是「扫描件」。
:::

## 三、查验：三种结果，三种处置

数电票可以通过电子发票服务平台或**全国增值税发票查验平台**免费查验。查验返回的结果不是「真 / 假」两态，而是三态：

| 查验结果 | 含义 | 处置 |
| --- | --- | --- |
| **一致** | 号码、日期、金额、税额、双方信息全部匹配 | 正常入账 |
| **不一致** | 票存在，但某一项与你手里的数据不同 | **以平台数据为准**，差异进台账，追查是录入错还是票被改 |
| **查无此票** | 平台没有这张票 | 立即冻结入账，走人工核实（可能是假票、也可能是数据延迟） |

「不一致」是最容易被忽略的一态：多数系统只判「有没有这张票」，不做逐字段比对。而**票面被改过**（尤其是金额）恰恰表现为「有这张票，但金额不同」。

```python
def verify(invoice, platform) -> str:
    res = platform.query(invoice.invoice_no, invoice.issue_date)
    if res is None:
        return "not_found"                     # 冻结，人工核实
    fields = ("net_amount", "tax_amount", "gross_amount", "buyer_id", "seller_id")
    if any(getattr(res, f) != getattr(invoice, f) for f in fields):
        return "mismatch"                      # 以平台为准，进差异台账
    return "match"
```

## 四、证据包：七件物料

被问「这笔业务为什么这么处理」的时候，能拿出来的东西必须成套。七件，缺一件就要补：

| # | 物料 | 回答什么问题 |
| --- | --- | --- |
| 1 | 蓝字发票版式文件 | 票面是什么样 |
| 2 | 票面元数据快照 | 数据是什么 |
| 3 | 用途确认记录（或「不抵扣」声明） | 为什么抵/不抵 |
| 4 | 红字发票 + 《确认单》（如有红冲） | 为什么冲、谁同意冲 |
| 5 | 业务单据（订单/合同/收货单） | 为什么开这张票 |
| 6 | 资金流水（收款/付款凭证） | 钱有没有真的走 |
| 7 | 申报表对应行（期 + 栏次） | 报了没有、报在哪 |

![证据包七件与它们的指向](../assets/tx-evidence-pack.svg)

这套物料的组织方式与合同存证体系里的「取证包」是同一思路：**不是把文件堆在一起，而是让每件物料回答一个具体问题**。问题答不上来，物料再多也没用。

## 五、稽查举证的三种问法

同一批数据，会被用三种方式问。提前知道问法，才知道该建什么索引、存什么字段：

| 问法 | 典型提问 | 需要的证据 | 建什么 |
| --- | --- | --- | --- |
| **按票追业务** | 「这张 2621… 的票，对应哪笔业务？」 | 票 → 业务单号 → 合同/订单 | `invoice.source_no` + 索引 |
| **按业务追票** | 「这笔 113,000 的收入，票开了几张、冲了几张？」 | 业务单号 → 全部票（含红票） | `(source_type, source_no)` 唯一键 + 红票反查 |
| **按期追数** | 「2026 年 10 月的销项 1,300,000 是怎么来的？」 | 期 → 票清单 → 汇总 | `filing_period` + 覆盖索引 `(period, direction, is_red)` |

三种问法对应三个索引方向，缺一个就会在某次检查里变成「全表扫描 + 手工 Excel」。这也是为什么归档表必须存**元数据**而不只是文件：纯文件的归档，三种问法一个都答不了。

## 六、判据：归档与举证

| 判据 | 约定 | 定错了会怎样 | 怎么验证 |
| --- | --- | --- | --- |
| `TXA-A` | 归档必须三件套齐全：版式文件 + 元数据快照 + SHA-256 | 只有文件时无法证明「这份文件是那张票」 | `archive_pack` 三列非空率 100% |
| `TXA-B` | 校验值必须在**归档时**计算并落库，不得事后补算 | 事后补算等于给「可能被换过的文件」盖章 | `archived_at` 与 `hash_at` 同一次事务写入 |
| `TXA-C` | 校验值必须可复算：`sha256(文件) = 库中值` | 存储层静默损坏无法发现 | 巡检脚本对全量文件复算，违规数 0 |
| `TXA-D` | `retention_until` 按档案类别计算（凭证 30 年 / 年报永久 / 月季报 10 年） | 全库一个年限，早删或晚删 | 分档更新语句存在，抽样三类各一条校验 |
| `TXA-E` | 归档主键是**发票**，不是「打印件/扫描件」 | 打印件归档无法替代电子原件 | `archive_pack.invoice_id` 唯一且非空 |
| `TXA-F` | 查验结果必须落三态（一致 / 不一致 / 查无此票），不一致要进差异台账 | 只判「有没有这张票」，票面被改过查不出 | `verify_log.result` 值域三项；`mismatch` 有处置记录 |
| `TXA-G` | 证据包七件必须能用**一个查询**装配出来 | 每次检查都靠人凑物料 | 一条 SQL 能返回七件的路径/引用 |
| `TXA-H` | 三种问法（按票/按业务/按期）各有一条索引支撑 | 任一方向退化为全表扫描 | `EXPLAIN QUERY PLAN` 显示走索引而非 `SCAN` |

## 七、验证方式

```shell
# 1) 归档三件套完整性（期望 0）
sqlite3 tax.db "SELECT COUNT(*) FROM archive_pack
WHERE file_path IS NULL OR meta_json IS NULL OR length(file_sha256) <> 64;"

# 2) 校验值复算（期望全部 OK；本机示例用 shasum）
for f in $(ls archive/2026/10/*.pdf | head -3); do
  echo "$(shasum -a 256 "$f" | cut -d' ' -f1)  $f"
done
# 与 archive_pack.file_sha256 逐条比对

# 3) 留存分档（期望三类各有不同到期年）
sqlite3 tax.db "SELECT doc_class, MIN(retention_until), MAX(retention_until)
FROM archive_pack GROUP BY doc_class;"

# 4) 三种问法的索引是否生效
sqlite3 tax.db "EXPLAIN QUERY PLAN SELECT * FROM invoice WHERE source_no='SO-1';"
sqlite3 tax.db "EXPLAIN QUERY PLAN SELECT * FROM invoice WHERE period='2026-10' AND direction='out' AND is_red=0;"
# 期望：输出含 USING INDEX，不含 SCAN invoice
```

## 参考资料

- [申报、对账与度量](../Filing/index.md)
- 全国增值税发票查验平台：<https://inv-veri.chinatax.gov.cn>
- 国家税务总局公告 2024 年第 11 号 第十一条（查询、下载、入账标识、查验）：<https://www.gov.cn/zhengce/zhengceku/202411/content_6989164.htm>
- 财政部、国家档案局《会计档案管理办法》（财政部 国家档案局令第 79 号）：<https://www.mof.gov.cn/>
