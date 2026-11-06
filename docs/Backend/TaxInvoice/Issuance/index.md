# 开具、交付与额度

<p style="text-align:center;"><img src="../assets/tx-logo.png" alt="发票与增值税合规" style="zoom:75%;" /></p>

一次「点开票」，背后是三个不同主体在三个系统里各做一件事：我方调开票服务（赋号）、平台交付（送到对方税务数字账户）、对方确认用途。**只有第一件事是同步的**，后两件都可能安静地失败。

::: tip 一句话理解
**开票接口返回成功，只证明「号码拿到了」，不证明「票送到了」，更不证明「对方能抵」。** 把这三件事写成三个状态，是这一章的全部内容。
:::

本页判据族 `TXI-A` ~ `TXI-H`，共 8 条，定义在第七节。

## 一、五步开票链路

| 步 | 动作 | 幂等键 | 失败时的表现 |
| --- | --- | --- | --- |
| ① 申请落库 | 写 `invoice_request`（草稿） | `request_no` | 显性（缺字段即拒） |
| ② 额度校验 | 本月已开 + 本次 ≤ 月额度 | — | 显性（超限报错） |
| ③ 调用开具 | 调开票服务，拿 20 位号码 | `source_no` | **半显性**（超时但可能已成功） |
| ④ 回写与交付 | 落 `invoice` + `delivery` | `(invoice_no, channel)` | 安静（回执丢了） |
| ⑤ 到期扫描 | 扫「已开未回」并重投 | — | 靠扫描发现 |

第③步是唯一会出现「**结果未知**」的地方：请求超时，服务端可能已经赋号。这时**不能重开**，只能查——用业务单号去查「这张单是不是已经开过票」。

![开票、交付、用票三条时间线](../assets/tx-issue-state.svg)

## 二、「已开未回」：一条必须存在的状态

数电票的交付是自动的（经税务数字账户），但**自动交付不等于自动确认**。公告 2024 年第 11 号写得很清楚：已开具的数电票通过电子发票服务平台**自动交付**，开票方也可以通过电子邮件、二维码、下载打印等方式交付；选择下载打印方式交付的，票面会自动标记并显示「下载次数」「打印次数」。

工程含义：

1. 交付状态必须**单独存在**，不能假定「开票成功 = 交付成功」。
2. 要把「下载次数 / 打印次数」这类**使用痕迹**当成一组计数存下来——它们是「对方确实拿到过」的唯一间接证据。
3. 「已开未回」超过阈值必须**进日报**，否则它会一直躺在库里，直到客户投诉「票呢」。

```sql
-- 已开未回：开具超过 24 小时仍没有交付回执
SELECT i.invoice_no, i.gross_amount, i.issued_at, d.delivery_status
FROM invoice i
LEFT JOIN delivery d ON d.invoice_id = i.id
WHERE i.invoice_status IN ('issued')
  AND i.issued_at < datetime('now', '-1 day')
  AND (d.id IS NULL OR d.delivery_status IN ('pending','bounced'));
```

## 三、幂等：业务单号是唯一能救你的键

::: danger 本机实测：无唯一键时，3 次重试落 3 张票
模拟 1 万张业务单，每张因网络抖动重试 3 次（同一次业务成功但客户端不知情）：

| 方案 | 落库行数 | 不同单号数 | 结果 |
| --- | --- | --- | --- |
| 无唯一键 | **30,000** | 10,000 | 每单 3 张票，税额三倍 |
| `UNIQUE(source_no)` + 冲突忽略 | **10,000** | 10,000 | 一单一张票 |

3 倍税额是小事（红冲能救），**3 个不同号码才是大事**——它们在税务系统里是三张独立的票，客户可能三张都抵了，你再去红冲就要走三次确认单。
:::

号码不能当幂等键：号码是**开票服务给的**，重试时服务可能给你一个新号码。能当幂等键的只有**我方业务系统的单号**：

```sql
CREATE TABLE invoice (
  ...
  source_no   TEXT NOT NULL,                -- 业务单号：订单号 / 账单号 / 合同号
  source_type TEXT NOT NULL CHECK (source_type IN ('order','bill','contract','manual')),
  UNIQUE (source_type, source_no)           -- 一单一票（分票场景见下）
);

-- 开票：冲突即视为「已开过」，不重开
INSERT INTO invoice (..., source_no, ...) VALUES (...)
ON CONFLICT (source_type, source_no) DO NOTHING;
```

::: warning 「一单一票」不是永远成立
一张订单拆成两张票（部分发货、分次开票）是常见业务。这时唯一键要放宽成 `(source_type, source_no, split_seq)`，而 `split_seq` 必须由**业务侧**决定（例如「第几次开票」），不能由开票服务决定——否则重试时 `split_seq` 会变，唯一键失效。
:::

## 四、额度：超限是硬失败，但可以提前看见

额度是**自然月、不含税、全渠道共用**的上限（定义见 [发票模型](../InvoiceModel/index.md) 第五节）。工程上要做三件事：

1. **开票前校验**，而不是开票后补救。开票服务拒绝会浪费一次调用，也会在客户面前暴露失败。
2. **额度预警**，在用到 80% 时提示，而不是等到 100% 才报错。月末集中开票是常态，额度撞墙通常发生在最后两天。
3. **红票冲减额度**要算进去，否则月末红冲后额度不会回来，业务以为「冲了就能重开」，实际开不出来。

```text
月额度 1,000,000（不含税）
已开蓝票      820,000  → 82%，黄色预警
红票冲减      −20,000  → 净用 800,000
本次申请       150,000  → 950,000 ≤ 1,000,000，放行
```

## 五、实人认证与「谁开的这张票」

公告要求：数电票的开具需要通过**实人认证**等方式进行身份验证。所以「开票人」不是一个展示字段，而是一条**责任链**：

| 字段 | 作用 | 缺失的后果 |
| --- | --- | --- |
| `issuer_id` | 谁执行了开具动作 | 稽查时无法定位责任人 |
| `auth_method` | 实人认证方式（人脸/扫码/证书） | 无法证明「是本人操作」 |
| `auth_at` | 认证时间 | 无法证明「当时在场」 |
| `terminal_ip` / `device_id` | 从哪台设备发起 | 异地异常开票无法识别 |

这四列不参与业务计算，但它们决定了**出事时能不能说清楚**。这跟电子签章体系里的「意愿证据」是同一类东西：平时没用，用的时候必须有。

## 六、重试、补偿与三方对账

开票链路的失败有三种，处理方式完全不同：

| 失败类型 | 例子 | 能不能重试 | 正确处理 |
| --- | --- | --- | --- |
| **确定性失败** | 缺税号、项目编码非法、额度不足 | 不能 | 退回业务侧修数据，不重试 |
| **结果未知** | 超时、连接中断 | 不能直接重试 | **先查后开**：按 `source_no` 查是否已开 |
| **可重试失败** | 限流、临时 5xx | 能 | 指数退避 + 抖动，最多 N 次 |

「先查后开」这一点必须写进代码注释，因为它是唯一能同时避免「重复开票」和「漏开票」的做法：

```python
def ensure_invoice(request) -> Invoice:
    existing = repo.find_by_source(request.source_type, request.source_no, request.split_seq)
    if existing:
        return existing                       # 已开过，直接返回，不重开
    try:
        return issuer.issue(request)          # 真正调用开票服务
    except TimeoutError:
        # 结果未知：不重试，交给对账任务按 source_no 反查
        repo.mark_unknown(request)
        raise
```

最后是一层兜底：**每日三方对账**——业务侧应开票单数、开票侧已开票数、税务侧号码数。三个数不等的差额必须能落到具体单号（见 [申报、对账与度量](../Filing/index.md)）。

## 七、判据：开具与交付

| 判据 | 约定 | 定错了会怎样 | 怎么验证 |
| --- | --- | --- | --- |
| `TXI-A` | `UNIQUE(source_type, source_no, split_seq)` 必须存在，冲突走「返回已有」而非「再开一张」 | 重试即重复开票（本机读数：3 次重试 → 3 张） | 同一 `source_no` 连续提交 3 次，`SELECT COUNT(*)` 必须为 1 |
| `TXI-B` | 超时类失败**禁止直接重试**，必须先按业务单号反查 | 重试会开出第二张票，且号码不同 | 代码中存在 `find_by_source` 前置检查；测试用例覆盖 Timeout |
| `TXI-C` | 交付状态必须独立落库（`delivery` 表），且能查「已开未回」 | 交付失败无人知，直到客户投诉 | 执行「已开未回」查询，结果集可解释（无记录或已解释） |
| `TXI-D` | 额度校验用**不含税、自然月、全渠道合计**，红票冲减计入 | 用含税算会提前撞墙；不分渠道会超开 | 额度查询结果与 `SUM(net_amount)` 手工汇总一致 |
| `TXI-E` | 额度使用率 ≥ 80% 必须产生预警 | 月末最后两天开不出票，业务停摆 | 预警规则存在；构造 80% 场景能触发 |
| `TXI-F` | 开具人、认证方式、认证时间、设备四列必须落库 | 稽查时说不清「谁开的」 | `invoice` 表四列非空率 100% |
| `TXI-G` | 「结果未知」的单必须进入待查队列，并在 N 小时内被对账任务清空 | 未知单会永久停留，账上少一张票 | 待查队列的「最老一条」年龄 < N 小时 |
| `TXI-H` | 每日三方对账（应开 / 已开 / 号码）差额必须能定位到单号 | 只能报「差 3 张」时，人工翻单成本极高 | 差额查询返回单号列表，且条数 = 差额数 |

## 八、验证方式

```shell
# 1) 幂等：同一业务单号提交 3 次，只应落 1 行
sqlite3 tax.db "INSERT INTO invoice(source_type,source_no,split_seq,net_amount,tax_amount,gross_amount,invoice_no,invoice_year,invoice_type,invoice_status)
VALUES('order','SO-1',1,10000,1300,11300,'26210000000000000001',2026,'normal','issued')
ON CONFLICT(source_type,source_no,split_seq) DO NOTHING;
INSERT INTO invoice(source_type,source_no,split_seq,net_amount,tax_amount,gross_amount,invoice_no,invoice_year,invoice_type,invoice_status)
VALUES('order','SO-1',1,10000,1300,11300,'26210000000000000002',2026,'normal','issued')
ON CONFLICT(source_type,source_no,split_seq) DO NOTHING;
SELECT COUNT(*) FROM invoice WHERE source_no='SO-1';"
# 期望：1

# 2) 已开未回：应能列出候选票号（空集也算通过，但必须能跑）
sqlite3 tax.db "SELECT invoice_no FROM invoice i LEFT JOIN delivery d ON d.invoice_id=i.id
WHERE i.invoice_status='issued' AND (d.id IS NULL OR d.delivery_status<>'sent');"

# 3) 额度：本月不含税净用额
sqlite3 tax.db "SELECT SUM(CASE WHEN is_red=0 THEN net_amount ELSE -net_amount END)
FROM invoice WHERE strftime('%Y-%m', issued_at)='2026-11';"
```

## 参考资料

- [发票模型与 20 位号码](../InvoiceModel/index.md)
- [用途确认与进项抵扣](../InputCredit/index.md)
- 国家税务总局公告 2024 年第 11 号（交付方式、实人认证、额度管理）：<https://www.gov.cn/zhengce/zhengceku/202411/content_6989164.htm>
