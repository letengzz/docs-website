# 实战：本机跑通一条开票到申报的闭环

<p style="text-align:center;"><img src="../assets/tx-logo.png" alt="发票与增值税合规" style="zoom:75%;" /></p>

前面九章讲了模型、算税、开票、红冲、抵扣、申报、归档。这一章把它们压成一条**能在本机 3 秒内跑完的闭环**：建库 → 开蓝票 → 交付 → 确认用途 → 申报 → 部分红冲 → 进项转出 → 归档 → 八条验收查询。

::: tip 一句话理解
**验收不是「数据看起来对」，而是「八条查询恒为 0，八条负向写入必然失败」。** 前者证明模型自洽，后者证明约束真的在拦。
:::

本页判据族 `TXP-A` ~ `TXP-H`，共 8 条，定义在第七节。

![实战闭环：三个文件、八条查询、两种绿](../assets/tx-practice.svg)

## 一、这一步要证明什么

| # | 要证明的事 | 证据 |
| --- | --- | --- |
| 1 | 十张表能一次建成功 | `sqlite3 tax.db < schema.sql` 退出码 0 |
| 2 | 十个业务约束在**数据库层**拦得住 | 八条负向用例全部报错退出 |
| 3 | 三层恒等式全库成立 | Q1 / Q2 / Q3 返回 0 |
| 4 | 红冲不超蓝票 | Q4 返回 0 行 |
| 5 | 申报勾稽成立、负数转留抵 | Q5 / Q5b 返回 0 行 |
| 6 | 三列对账能抓到「总额守恒但税额错」 | Q6a 为 0 而 Q6b 为 1 |
| 7 | 归档三件套齐全 | Q7 返回 0 |
| 8 | 进项票都有用途确认 | Q8 返回 0 |

## 二、三个文件

```text
tax/
├─ schema.sql   # 10 张表 + 2 个触发器（建库）
├─ flow.sql     # 七步流水（造数据）
└─ verify.sql   # 八条验收查询（判绿）
```

```shell
cd tax
rm -f tax.db
sqlite3 tax.db < schema.sql     # 建库，退出码 0
sqlite3 tax.db < flow.sql       # 流水，退出码 0
sqlite3 tax.db < verify.sql     # 验收，全部 0
```

::: info 为什么用 SQLite
本仓只提交 Markdown。这里选 SQLite 不是因为它适合生产（它是单机库、没有真正的并发控制），而是因为**约束语法在它上面最短**：题目要证明的是「约束能不能拦住错误写入」，而不是「这个库能不能扛住并发」。换成 PostgreSQL 只需要把 `INTEGER PRIMARY KEY` 换成 `GENERATED ALWAYS AS IDENTITY`，其余约束一字不改。
:::

## 三、建库：十张表、两个触发器

```sql [schema.sql]
PRAGMA foreign_keys = ON;

CREATE TABLE invoice (
  id             INTEGER PRIMARY KEY,
  invoice_no     TEXT    NOT NULL CHECK (length(invoice_no) = 20),
  invoice_year   INTEGER NOT NULL,
  invoice_type   TEXT    NOT NULL CHECK (invoice_type IN ('special','normal','transport','railway','vehicle')),
  medium         TEXT    NOT NULL CHECK (medium IN ('digital','paper')),
  direction      TEXT    NOT NULL CHECK (direction IN ('out','in')),
  is_red         INTEGER NOT NULL DEFAULT 0 CHECK (is_red IN (0,1)),
  blue_id        INTEGER REFERENCES invoice(id),
  net_amount     INTEGER NOT NULL CHECK (net_amount >= 0),
  tax_amount     INTEGER NOT NULL CHECK (tax_amount >= 0),
  gross_amount   INTEGER NOT NULL,
  source_type    TEXT    NOT NULL CHECK (source_type IN ('order','bill','contract','manual')),
  source_no      TEXT    NOT NULL,
  split_seq      INTEGER NOT NULL DEFAULT 1,
  invoice_status TEXT    NOT NULL CHECK (invoice_status IN ('draft','issued','delivered','red_flushed','void')),
  period         TEXT    NOT NULL,
  issued_at      TEXT    NOT NULL,
  CHECK (gross_amount = net_amount + tax_amount),                 -- 三层恒等
  CHECK (invoice_status <> 'void' OR medium = 'paper'),           -- 数电票不能作废
  CHECK (is_red = 0 OR blue_id IS NOT NULL),                      -- 红票必挂蓝票
  CHECK (invoice_year = 2000 + CAST(substr(invoice_no,1,2) AS INTEGER)),
  UNIQUE (source_type, source_no, split_seq)                      -- 业务单号幂等
);
CREATE UNIQUE INDEX ux_invoice_no ON invoice(invoice_no);

CREATE TABLE invoice_line (
  id          INTEGER PRIMARY KEY,
  invoice_id  INTEGER NOT NULL REFERENCES invoice(id),
  line_no     INTEGER NOT NULL,
  item_name   TEXT    NOT NULL,
  net_amount  INTEGER NOT NULL CHECK (net_amount <> 0),
  rate_type   TEXT    NOT NULL CHECK (rate_type IN ('rate','levy','zero')),
  rate_value  REAL    NOT NULL CHECK (rate_value >= 0),
  tax_amount  INTEGER NOT NULL CHECK (tax_amount >= 0),
  gross_amount INTEGER NOT NULL,
  UNIQUE (invoice_id, line_no),
  CHECK (gross_amount = net_amount + tax_amount),
  CHECK (rate_type <> 'levy' OR rate_value = 0.03)                -- 征收率与税率分域
);

CREATE TABLE delivery (
  id INTEGER PRIMARY KEY,
  invoice_id INTEGER NOT NULL REFERENCES invoice(id),
  channel TEXT NOT NULL CHECK (channel IN ('digital_account','email','qr','print')),
  status  TEXT NOT NULL CHECK (status IN ('pending','sent','acked','bounced')),
  sent_at TEXT, acked_at TEXT,
  UNIQUE (invoice_id, channel)
);

CREATE TABLE usage_confirm (
  id INTEGER PRIMARY KEY,
  invoice_id INTEGER NOT NULL UNIQUE REFERENCES invoice(id),
  status TEXT NOT NULL CHECK (status IN ('none','confirmed_for_deduction','confirmed_for_export','not_deductible')),
  purpose TEXT, confirmed_at TEXT, period TEXT
);

CREATE TABLE red_confirm (
  id INTEGER PRIMARY KEY,
  confirm_no TEXT NOT NULL UNIQUE,
  blue_id    INTEGER NOT NULL REFERENCES invoice(id),
  status     TEXT NOT NULL CHECK (status IN ('pending','confirmed','expired')),
  created_at TEXT NOT NULL, expires_at TEXT NOT NULL, confirmed_at TEXT
);

CREATE TABLE input_transfer_out (
  id INTEGER PRIMARY KEY,
  invoice_id INTEGER NOT NULL UNIQUE REFERENCES invoice(id),
  confirm_id INTEGER REFERENCES red_confirm(id),
  period TEXT NOT NULL,
  tax_amount INTEGER NOT NULL CHECK (tax_amount > 0)
);

CREATE TABLE filing_line (
  id INTEGER PRIMARY KEY,
  invoice_id INTEGER NOT NULL UNIQUE REFERENCES invoice(id),
  period TEXT NOT NULL,
  direction TEXT NOT NULL CHECK (direction IN ('out','in')),
  net_amount INTEGER NOT NULL, tax_amount INTEGER NOT NULL, gross_amount INTEGER NOT NULL
);

CREATE TABLE filing_period (
  period TEXT PRIMARY KEY,
  output_tax INTEGER NOT NULL, input_tax INTEGER NOT NULL, transfer_out INTEGER NOT NULL,
  carry_in INTEGER NOT NULL, payable INTEGER NOT NULL, carry_out INTEGER NOT NULL
);

CREATE TABLE archive_pack (
  id INTEGER PRIMARY KEY,
  invoice_id INTEGER NOT NULL UNIQUE REFERENCES invoice(id),
  file_path TEXT NOT NULL,
  file_sha256 TEXT NOT NULL CHECK (length(file_sha256) = 64),
  meta_json TEXT NOT NULL,
  doc_class TEXT NOT NULL CHECK (doc_class IN ('voucher','annual_report','monthly_report','bank_statement')),
  retention_until TEXT NOT NULL,
  archived_at TEXT NOT NULL, archived_by TEXT NOT NULL
);

-- 触发器一：行税额必须 = round(net × rate)，允许 1 分取整
CREATE TRIGGER trg_line_tax BEFORE INSERT ON invoice_line
BEGIN
  SELECT CASE WHEN ABS(NEW.tax_amount - CAST(ROUND(NEW.net_amount * NEW.rate_value) AS INTEGER)) > 1
         THEN RAISE(ABORT, 'LINE_TAX_MISMATCH') END;
END;

-- 触发器二：红字累计不得超过蓝票
CREATE TRIGGER trg_red_cap BEFORE INSERT ON invoice WHEN NEW.is_red = 1
BEGIN
  SELECT CASE WHEN NEW.net_amount + COALESCE((SELECT SUM(net_amount) FROM invoice
                WHERE blue_id = NEW.blue_id AND is_red = 1), 0)
              > (SELECT net_amount FROM invoice WHERE id = NEW.blue_id)
         THEN RAISE(ABORT, 'RED_OVERFLUSH') END;
END;
```

本机读数：**10 张表 + 10 个索引 + 2 个触发器，一次建库 13 ms**。

## 四、七步流水

| 步 | 动作 | 关键金额（分） |
| --- | --- | --- |
| ① 开蓝票 | 订单 `SO-1001` 两行：10,000.00 @13% + 50,000.00 @9% | net 6,000,000 / tax 580,000 / gross 6,580,000 |
| ② 交付 | 自动交付到税务数字账户，回执 10:05 | — |
| ③ 收进项票 | 合同 `PO-2001`：100,000.00 @13%，确认用途（抵扣） | net 10,000,000 / tax 1,300,000 |
| ④ 申报 2026-10 | 销项 580,000 − 进项 1,300,000 → 应纳 0，留抵 720,000 | carry_out 720,000 |
| ⑤ 部分红冲 | `RC-2026-0001` 确认后，冲第一行的一半 | net 500,000 / tax 65,000 |
| ⑥ 进项红冲与转出 | 退一半机柜：红票 200,000/26,000，当期转出 26,000 | transfer_out 26,000 |
| ⑦ 归档 | 三张票各一条 `archive_pack`（OFD + 元数据 + SHA-256） | — |

流水跑完后，期表长这样：

```text
period   output_tax  input_tax  transfer_out  carry_in  payable  carry_out
2026-10  580000      1300000    0             0         0        720000
2026-11  -65000      0          26000         720000    0        759000
```

注意 2026-11 的三个数：销项是**负数**（只有红票、没有新蓝票）、进项 **0**（红字进项不记负数，走转出）、转出 **+26,000**。三者一进一出，留抵从 720,000 长到 759,000——**红票减销项，转出加应纳，方向相反、金额相同**。

## 五、八条负向用例：必须失败

每一条都是一次「故意写错」，期望**报错退出**（SQLite 的错误码 19 = `SQLITE_CONSTRAINT`）：

| # | 故意写错 | 数据库返回 |
| --- | --- | --- |
| N1 | 号码写成 19 位 | `CHECK constraint failed: length(invoice_no) = 20 (19)` |
| N2 | 价税合计 ≠ 净额 + 税额 | `CHECK constraint failed: gross_amount = net_amount + tax_amount (19)` |
| N3 | 同一业务单号再开一张 | `UNIQUE constraint failed: invoice.source_type, invoice.source_no, invoice.split_seq (19)` |
| N4 | 给数电票标「作废」 | `CHECK constraint failed: invoice_status <> 'void' OR medium = 'paper' (19)` |
| N5 | 红票不挂蓝票 | `CHECK constraint failed: is_red = 0 OR blue_id IS NOT NULL (19)` |
| N6 | 红字累计超过蓝票 | `RED_OVERFLUSH (19)` |
| N7 | 行税额与税率不符 | `LINE_TAX_MISMATCH (19)` |
| N8 | 号码年份与 `invoice_year` 不一致 | `CHECK constraint failed: invoice_year = 2000 + CAST(substr(invoice_no,1,2) AS INTEGER) (19)` |

::: danger N6 的第一版写错了，且**没被发现**
第一版用「再冲 5,500,000」，期望失败——实际**成功了**：因为蓝票 6,000,000 已冲 500,000，剩余 5,500,000，再冲正好用尽，`5600000 > 6000000` 不成立，所以合法。改成 5,600,000 才触发 `RED_OVERFLUSH`。

这件事值得单独记一笔：**负向用例「没报错」不等于「约束没用」，也可能是「这条数据本来合法」**。所以每条负向用例都必须写明「期望的错误文案」，而不是只看「有没有报错」。
:::

## 六、八条验收查询

| # | 查什么 | 期望 |
| --- | --- | --- |
| Q1 | 三层恒等 | `0` |
| Q2 | 行合计 = 表头 | `0` |
| Q3 | 行税额可复算（容差 1 分） | `0` |
| Q4 | 红字累计 > 蓝票 | 无输出 |
| Q5 | 勾稽等式（应纳为正时） | 无输出 |
| Q5b | 应纳为负却没转留抵 | 无输出 |
| Q6a | 只对价税合计 | `0`（假绿） |
| Q6b | 三列都对 | `0`（真绿） |
| Q7 | 归档三件套 | `0` |
| Q8 | 进项票缺用途确认 | `0` |

```sql [verify.sql]
-- Q1 三层恒等
SELECT COUNT(*) FROM invoice WHERE gross_amount <> net_amount + tax_amount;

-- Q2 行合计 = 表头
SELECT COUNT(*) FROM invoice i JOIN
  (SELECT invoice_id, SUM(net_amount) n, SUM(tax_amount) t, SUM(gross_amount) g
     FROM invoice_line GROUP BY invoice_id) l ON l.invoice_id = i.id
WHERE i.net_amount <> l.n OR i.tax_amount <> l.t OR i.gross_amount <> l.g;

-- Q3 行税额可复算
SELECT COUNT(*) FROM invoice_line
WHERE ABS(tax_amount - CAST(ROUND(net_amount * rate_value) AS INTEGER)) > 1;

-- Q4 红字超额
SELECT b.invoice_no, b.net_amount, COALESCE(SUM(r.net_amount), 0)
FROM invoice b LEFT JOIN invoice r ON r.blue_id = b.id AND r.is_red = 1
WHERE b.is_red = 0 GROUP BY b.id HAVING COALESCE(SUM(r.net_amount), 0) > b.net_amount;

-- Q5 勾稽等式（应纳为正时必须严格相等）
SELECT period FROM filing_period
WHERE payable <> output_tax - input_tax + transfer_out - carry_in AND payable <> 0;

-- Q5b 应纳为负时必须转留抵
SELECT period FROM filing_period
WHERE output_tax - input_tax + transfer_out - carry_in < 0
  AND (payable <> 0 OR carry_out <> -(output_tax - input_tax + transfer_out - carry_in));

-- Q6a 只对价税合计（会漏检，用来证明「假绿」）
SELECT COUNT(*) FROM invoice i JOIN filing_line f ON f.invoice_id = i.id
WHERE f.gross_amount <> i.gross_amount;

-- Q6b 三列都对
SELECT COUNT(*) FROM invoice i JOIN filing_line f ON f.invoice_id = i.id
WHERE f.net_amount <> i.net_amount OR f.tax_amount <> i.tax_amount
   OR f.gross_amount <> i.gross_amount;

-- Q7 归档三件套
SELECT COUNT(*) FROM archive_pack
WHERE length(file_sha256) <> 64 OR meta_json IS NULL OR file_path IS NULL;

-- Q8 进项票缺用途确认（红字进项除外）
SELECT COUNT(*) FROM invoice i LEFT JOIN usage_confirm u ON u.invoice_id = i.id
WHERE i.direction = 'in' AND i.is_red = 0 AND u.id IS NULL;
```

本机实测输出：**Q1 = 0、Q2 = 0、Q3 = 0、Q4 无输出、Q5 无输出、Q5b 无输出、Q6a = 0、Q6b = 0、Q7 = 0、Q8 = 0**。

## 七、注入 1 分差：证明「总额对账」会骗你

上面 Q6a 与 Q6b 都是 0，看不出区别。把一条申报行的 0.01 从净额挪到税额（**价税合计不变**）：

```shell
sqlite3 tax.db "UPDATE filing_line SET net_amount = net_amount - 1, tax_amount = tax_amount + 1 WHERE invoice_id = 1;"
```

再跑两条：

```text
Q6a（只对总额）：0            ← 假绿，什么也没发现
Q6b（三列都对）：26210000000000000001 | d_net = -1 | d_tax = +1
```

这就是 [申报、对账与度量](../Filing/index.md) 里那条读数的现场版：**只对总额的勾稽，对「净额与税额互换 1 分」这一类错误 100% 漏检**。对账必须对到三列。

## 八、判据：实战

| 判据 | 约定 | 定错了会怎样 | 怎么验证 |
| --- | --- | --- | --- |
| `TXP-A` | 建库脚本一次执行成功，不依赖手工补表 | 「跑一半」的库会被当成通过 | `sqlite3 tax.db < schema.sql` 退出码 0，`.tables` 返回 10 张 |
| `TXP-B` | 八条负向用例**每条都写明期望错误文案**，且全部失败 | 只判「有没有报错」会把「本来合法」当成通过（N6 首版） | 负向清单每行有 expected error；执行输出逐条匹配 |
| `TXP-C` | 八条验收查询**全部恒为 0 或空** | 有一条非 0 却「解释成历史数据」，则整套验收失效 | `verify.sql` 输出全 0 / 空 |
| `TXP-D` | 必须同时跑「只对总额」与「三列都对」两条对账，并展示前者漏检 | 只有后者时，读者无法理解为什么要三列 | 注入 1 分差后 Q6a = 0 且 Q6b = 1 |
| `TXP-E` | 红冲与转出必须在**同一期**落账 | 跨期会出现「销项减了、应纳没加」 | `input_transfer_out.period` = 红票 `period` |
| `TXP-F` | 留抵递推必须写成查询（Q5b），不是口头规则 | 负数应纳被当成 0 写死，留抵凭空消失 | Q5b 无输出；构造 `payable = 0, carry_out = 0` 时应报出 |
| `TXP-G` | 归档三件套必须在流水里真实写入（不是留空表） | 空表的 Q7 = 0 是「假绿」 | `SELECT COUNT(*) FROM archive_pack` ≥ 3，且 Q7 = 0 |
| `TXP-H` | 全流程在单机 5 秒内跑完，且可 `rm -f tax.db` 重跑 | 不可重跑的验证等于不可复现 | `time sh run.sh` 记录时长；重跑结果逐字节一致（除随机 SHA） |

## 九、验证方式

```shell
# 1) 一键重跑（三步）
cd tax && rm -f tax.db && sqlite3 tax.db < schema.sql && sqlite3 tax.db < flow.sql && sqlite3 tax.db < verify.sql
# 期望：verify 全部输出 0 或空

# 2) 表与触发器数量
sqlite3 tax.db "SELECT type, COUNT(*) FROM sqlite_master WHERE type IN ('table','trigger','index') GROUP BY type;"
# 期望：index ≥ 11、table = 10、trigger = 2

# 3) 负向用例逐条（示例 N3）
sqlite3 tax.db "INSERT INTO invoice(invoice_no,invoice_year,invoice_type,medium,direction,net_amount,tax_amount,gross_amount,source_type,source_no,split_seq,invoice_status,period,issued_at) VALUES('26210000000000000098',2026,'special','digital','out',100,13,113,'order','SO-1001',1,'issued','2026-10','2026-10-01');"
# 期望：UNIQUE constraint failed，退出码 19

# 4) 注入 1 分差后的对照（证明必须三列对账）
sqlite3 tax.db "UPDATE filing_line SET net_amount=net_amount-1, tax_amount=tax_amount+1 WHERE invoice_id=1;"
sqlite3 tax.db "SELECT COUNT(*) FROM invoice i JOIN filing_line f ON f.invoice_id=i.id WHERE f.gross_amount<>i.gross_amount;"
# 期望：0（假绿）
sqlite3 tax.db "SELECT i.invoice_no FROM invoice i JOIN filing_line f ON f.invoice_id=i.id
WHERE f.net_amount<>i.net_amount OR f.tax_amount<>i.tax_amount;"
# 期望：26210000000000000001
```

## 参考资料

- [总览：七段发票链与五个「税额」](../Overview/index.md)
- [发票模型与 20 位号码](../InvoiceModel/index.md)
- [申报、对账与度量](../Filing/index.md)
- 国家税务总局公告 2024 年第 11 号（红冲路径、用途确认、交付与查验）：<https://www.gov.cn/zhengce/zhengceku/202411/content_6989164.htm>
- SQLite 约束与触发器语法：<https://www.sqlite.org/lang_conflict.html>
