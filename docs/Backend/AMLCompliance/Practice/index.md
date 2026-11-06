# 实战：九张表、五个触发器、十八条断言

这一页把前面七页的约定落成一份**能本机跑起来**的最小实现：九张表、五个触发器、九条正向断言、九条负向断言。

场景：一家零售银行的三类客户——一个三层股权的企业客户（UBO 穿透 27%）、一个 PEP 客户（姓名是名单条目的变体）、一个低风险个人客户。数据量很小，因为这一页要验证的是**约束是否成立**，不是性能。

::: tip 一句话理解
反洗钱系统的「正确」不体现在功能列表里，体现在**那些插不进去的数据**上——负向用例被拦住，才算约束真的落到了库里。
:::

## 一、九张表的关系

![九张表：把判断变成可复核的记录](../assets/aml-practice.svg)

| 表 | 主键 | 作用 | 关键约束 |
| --- | --- | --- | --- |
| `rule_version` | `(rule_id, version)` | 规则版本与生效期 | 窗口类型与阈值非空 |
| `customer` | `cust_id` | 客户与风险等级 | 留存期不得早于 5 年 |
| `beneficial_owner` | `(cust_id, person_id, basis)` | UBO 与穿透路径 | `depth ≤ 5`、`basis` 四选一 |
| `watchlist_entry` | `entry_id` | 名单条目与版本 | `kind` 六选一 |
| `screening_hit` | `hit_id` | 命中与匹配分 | 真命中必须有复核人 |
| `txn` | `txn_id` | 交易明细 | 金额 > 0 |
| `alert` | `alert_id` | 预警与合并键 | 必须引用有效规则版本 |
| `case_file` | `case_id` | 案件与结论 | 排除必须有理由与复核人 |
| `report` | `report_id` | 报送与幂等键 | `(cust, biz_date, direction, kind)` 唯一 |

三条贯穿全表的规则：**所有判断带版本**、**所有报送带幂等键**、**所有排除带理由**。

## 二、核心 DDL

```sql
PRAGMA foreign_keys = ON;

CREATE TABLE customer (
  cust_id INTEGER PRIMARY KEY,
  ctype TEXT NOT NULL CHECK (ctype IN ('I','C')),
  name TEXT NOT NULL, name_raw TEXT NOT NULL, country TEXT NOT NULL,
  pep INTEGER NOT NULL DEFAULT 0 CHECK (pep IN (0,1)),
  risk_score INTEGER CHECK (risk_score BETWEEN 0 AND 100),
  rating TEXT CHECK (rating IN ('低','中','高')),
  review_due TEXT NOT NULL,
  retention_until TEXT NOT NULL,
  CHECK (retention_until >= date(review_due, '+5 year') OR retention_until >= '2031-01-01')
);

CREATE TABLE beneficial_owner (
  cust_id INTEGER NOT NULL REFERENCES customer(cust_id),
  person_id TEXT NOT NULL,
  effective_pct REAL NOT NULL CHECK (effective_pct > 0 AND effective_pct <= 100),
  path TEXT NOT NULL,
  depth INTEGER NOT NULL CHECK (depth BETWEEN 1 AND 5),
  basis TEXT NOT NULL CHECK (basis IN ('EQUITY','CONTROL','BENEFIT','SENIOR_MGR')),
  as_of TEXT NOT NULL,
  PRIMARY KEY (cust_id, person_id, basis)
);

CREATE TABLE screening_hit (
  hit_id INTEGER PRIMARY KEY,
  cust_id INTEGER NOT NULL REFERENCES customer(cust_id),
  entry_id INTEGER NOT NULL REFERENCES watchlist_entry(entry_id),
  list_version TEXT NOT NULL,
  score REAL NOT NULL CHECK (score BETWEEN 0 AND 1),
  matched_field TEXT NOT NULL CHECK (matched_field IN ('NAME','DOB','ID','ADDR','COUNTRY')),
  decision TEXT NOT NULL CHECK (decision IN ('TRUE_MATCH','FALSE_POSITIVE','PENDING')),
  reviewer TEXT, reviewed_at TEXT,
  CHECK (decision <> 'TRUE_MATCH' OR (reviewer IS NOT NULL AND reviewed_at IS NOT NULL))
);

CREATE TABLE alert (
  alert_id INTEGER PRIMARY KEY,
  cust_id INTEGER NOT NULL REFERENCES customer(cust_id),
  rule_id TEXT NOT NULL, rule_version INTEGER NOT NULL,
  fired_at TEXT NOT NULL, merge_key TEXT,
  merged_into INTEGER REFERENCES alert(alert_id),
  CHECK (merged_into IS NULL OR merged_into <> alert_id),
  FOREIGN KEY (rule_id, rule_version) REFERENCES rule_version(rule_id, version)
);

CREATE TABLE report (
  report_id TEXT PRIMARY KEY,
  cust_id INTEGER NOT NULL REFERENCES customer(cust_id),
  kind TEXT NOT NULL CHECK (kind IN ('LTR','STR','TF','SPECIAL')),
  biz_date TEXT NOT NULL,
  direction TEXT NOT NULL CHECK (direction IN ('IN','OUT','NA')),
  amount REAL NOT NULL CHECK (amount > 0),
  status TEXT NOT NULL CHECK (status IN ('DRAFT','SUBMITTED','ACCEPTED','RETURNED','CORRECTED')),
  external_ref TEXT,
  UNIQUE (cust_id, biz_date, direction, kind),
  CHECK (status NOT IN ('ACCEPTED','CORRECTED') OR external_ref IS NOT NULL)
);
```

`case_file` 那条约束值得单独看：

```sql
CREATE TABLE case_file (
  case_id INTEGER PRIMARY KEY,
  cust_id INTEGER NOT NULL REFERENCES customer(cust_id),
  conclusion TEXT NOT NULL CHECK (conclusion IN ('REPORT','EXCLUDE','WATCH','ESCALATE')),
  exclusion_reason TEXT, reviewer TEXT, closed_at TEXT,
  CHECK (conclusion <> 'EXCLUDE'
         OR (exclusion_reason IS NOT NULL
             AND length(exclusion_reason) >= 30
             AND reviewer IS NOT NULL))
);
```

它把「排除必须有理由、理由不能太短、必须有人复核」三件事写成了**一行约束**。写不成约束的规则，最终都会退化成流程要求，而流程要求在执行压力下第一个被放弃。

## 三、五个触发器

| 触发器 | 时机 | 拦住什么 |
| --- | --- | --- |
| `trg_alert_rule` | `alert` 插入前 | 引用不存在的规则版本，或规则尚未生效 |
| `trg_evidence_time` | `screening_hit` 插入前 | 复核时间早于名单生效时间（时间旅行） |
| `trg_report_status` | `report` 状态更新 | `ACCEPTED` 回退到 `DRAFT`（状态不可逆） |
| `trg_case_close` | `case_file` 结案 | 结案但没有复核人 |
| `trg_alert_merge` | `alert.merged_into` 更新 | 二次合并（A 并到 B，B 又并到 C） |

```sql
CREATE TRIGGER trg_alert_rule BEFORE INSERT ON alert
BEGIN
  SELECT RAISE(ABORT, 'rule version not effective')
  WHERE NOT EXISTS (
    SELECT 1 FROM rule_version r
    WHERE r.rule_id = NEW.rule_id AND r.version = NEW.rule_version
      AND r.effective_at <= NEW.fired_at);
END;
```

为什么这条要放在触发器而不是应用层？因为**预警可能由多个入口产生**（跑批、实时、补数脚本）。入口越多，越应该让数据库兜底。

`trg_alert_merge` 拦的是「二次合并」——它看起来无害，实际会让「这条预警最终归到哪个案件」需要递归才能算出来，而对账脚本通常不递归。

## 四、口径落在视图里

```sql
-- 单笔大额（四条标准里的三条，现金 / 个人转账 / 企业转账简化版）
CREATE VIEW v_large_single AS
SELECT cust_id, ts, amount FROM txn
WHERE (is_cash = 1 AND amount >= 50000) OR (is_cash = 0 AND amount >= 500000);

-- 当日单边累计（现金与转账分别累计，不相加）
CREATE VIEW v_large_cumulative AS
SELECT cust_id, substr(ts,1,10) AS biz_date, direction,
       SUM(CASE WHEN is_cash = 1 THEN amount ELSE 0 END) AS cash_sum,
       SUM(CASE WHEN is_cash = 0 THEN amount ELSE 0 END) AS tr_sum
FROM txn GROUP BY 1,2,3;

-- 7 日拆分（滚动窗口，非自然日）
CREATE VIEW v_struct_7d AS
SELECT DISTINCT a.cust_id FROM txn a JOIN txn b
  ON a.cust_id = b.cust_id AND b.ts >= a.ts
 AND julianday(b.ts) - julianday(a.ts) <= 7
WHERE a.is_cash = 1 AND a.direction = 'IN' AND a.amount < 50000
  AND b.is_cash = 1 AND b.direction = 'IN' AND b.amount < 50000
GROUP BY a.cust_id, a.txn_id
HAVING COUNT(b.txn_id) >= 3 AND SUM(b.amount) >= 50000;
```

把口径放进视图，是为了让**报表、预警、回溯三个地方用同一份 SQL**。三处各写一遍，早晚会有一个地方把「单边」写成「合计」。

## 五、十八条断言

### 正向（九条，必须成立）

| 编号 | 断言 | 期望 |
| --- | --- | --- |
| `C1` | 建出九张业务表 | 9 |
| `C2` | 单笔大额命中 2 笔（6 万现金、60 万转账） | 2 |
| `C3` | 累计口径命中 1 组（现金累计） | 1 |
| `C4` | UBO 穿透得到 27% | 27.0 |
| `C5` | 7 日拆分命中企业客户 | 1 |
| `C6` | 大小写 + 多空格变体经规范化后一致 | 1.0 |
| `C7` | 同日两项大额标准分别报送，共 2 条 | 2 |
| `C8` | 5 个工作日比 5 个自然日多 2 天 | 2 |
| `C9` | 唯一键挡住重复报送 | 抛 `IntegrityError` |

### 负向（九条，必须被拦住）

| 编号 | 试图写入 | 被谁拦住 |
| --- | --- | --- |
| `N1` | 预警引用不存在的规则版本 | 触发器 + 外键 |
| `N2` | 排除但无理由 | `CHECK` |
| `N3` | 排除理由只有「客户正常」四个字 | `CHECK`（长度 < 30） |
| `N4` | 报告状态 `ACCEPTED` 但无回执号 | `CHECK` |
| `N5` | 交易金额为 0 | `CHECK` |
| `N6` | 真命中但没有复核人 | `CHECK` |
| `N7` | 重复报送（同客户同日同方向同类型） | `UNIQUE` |
| `N8` | 预警合并指向自己 | `CHECK` |
| `N9` | 已受理报告回退到草稿 | 触发器 |

## 六、实跑输出

```shell
python3 aml_practice.py
```

```text
C1 PASS 九张表
C2 PASS 单笔大额 2 笔（6 万现金 / 60 万转账）
C3 PASS 累计口径 1 组（1043 现金）
C4 PASS UBO 穿透 27%
C5 PASS 7 日拆分命中 1042
C6 PASS 规范化后变体一致（1.0）
C7 PASS 同日两项标准分别报送 2 条
C8 PASS 5 工作日比 5 自然日多 2 天
C9 PASS 唯一键挡住重复报送
N1 PASS 未知规则版本
N2 PASS 排除无理由
N3 PASS 排除理由过短
N4 PASS 受理无回执号
N5 PASS 金额为 0
N6 PASS 真命中无复核人
N7 PASS 重复报送（唯一键）
N8 PASS 合并指向自己
N9 PASS 状态回退

合计 18 条：PASS 18 / FAIL 0
RESULT OK
```

退出码 `0`。**注意 `N` 系列的 PASS 含义是「被拦住了」**——如果哪天某条 `N` 变成 FAIL，说明约束被删掉或被 `PRAGMA foreign_keys = OFF` 关掉了。

### C6 只证明了「规范化」，没证明「音译」

`C6` 的 1.0 是因为 `ZHANG  Wei Lin` 与 `Zhang Wei Lin` 规范化后完全是同一个串。它证明的是**规范化这一步有效**，不是模糊匹配有效。音译变体（`Zhang` → `Cheung`）在这一页没有覆盖，因为它需要别名表——见[名单与筛查](../Screening/index.md)的六类变体表。

这件事必须说清楚，否则读者会以为「有了模糊匹配就不怕变体」。

## 七、六步上手

```shell
# 1. 建库（内存库，不需要落盘）
python3 -c "import sqlite3; print(sqlite3.sqlite_version)"

# 2. 执行上面的 DDL（保存为 schema.sql）
sqlite3 aml.db < schema.sql

# 3. 打开外键（SQLite 默认关闭，这一条最容易漏）
sqlite3 aml.db "PRAGMA foreign_keys = ON; PRAGMA foreign_keys;"

# 4. 跑九条正向断言
sqlite3 aml.db < asserts_positive.sql

# 5. 跑九条负向断言（每条都应报错）
sqlite3 aml.db < asserts_negative.sql 2>&1 | grep -c "constraint failed"

# 6. 口径对照：单笔 vs 累计
sqlite3 aml.db "SELECT (SELECT COUNT(*) FROM v_large_single) AS single, (SELECT COUNT(*) FROM v_large_cumulative WHERE cash_sum>=50000) AS cum;"
```

第 5 步的期望输出是 **9**。若小于 9，说明有约束没生效——常见原因是第 3 步被跳过（SQLite 每个连接都要重新打开外键）。

## 八、八条判据

| 编号 | 约定 | 定错会怎样 | 怎么验证 |
| --- | --- | --- | --- |
| `AMX-A` | 九张表的主键与唯一键覆盖所有「同一件事」 | 重复预警、重复报送无法阻止 | 检查 `alert` 与 `report` 的唯一键 |
| `AMX-B` | 关键不变量用触发器兜底，不只靠应用层 | 多入口写入时约束被绕过 | 直接连库插入一条违规数据，应报错 |
| `AMX-C` | 正向断言覆盖每一段的产物 | 表建了但口径不对，跑起来才发现 | 跑 `C1~C9`，全部 PASS |
| `AMX-D` | 负向断言必须被拦住，且覆盖九类违规 | 约束写在文档里，库里没有 | 跑 `N1~N9`，全部 BLOCKED |
| `AMX-E` | 结果可复现（固定数据、固定种子） | 换台机器结论不同，无法对比 | 两次运行输出逐字相同 |
| `AMX-F` | 口径写在视图里，不写在应用层 | 报表与预警各算一遍，结果不一致 | 三个入口引用同一个视图 |
| `AMX-G` | 报送幂等键是 `(客户, 业务日, 方向, 类型)` | 重跑一次多一倍报告 | 连续插入两次，第二次报错 |
| `AMX-H` | 排除理由有最短长度与复核人 | 检查时证明不了「分析过」 | `N2` / `N3` 必须被拦住 |

## 九、验证方式

```shell
python3 aml_practice.py; echo "EXIT=$?"
```

期望最后两行为：

```text
合计 18 条：PASS 18 / FAIL 0
EXIT=0
```

再单独验证一条最容易退化的约束（外键在 SQLite 里默认关闭）：

```shell
sqlite3 aml.db "PRAGMA foreign_keys = OFF; INSERT INTO alert VALUES(99,9999,'R1_LARGE',1,'2026-09-30 10:00',NULL,NULL); SELECT 'inserted';"
```

这条会**成功**插入——它证明的是：**数据库层的约束依赖连接配置，配置一变就失效**。所以生产环境的外键开关必须是启动脚本的一部分，并且有断言检查它确实是 `1`。

## 十、参考资料

- 〔2016〕第 3 号令第五条至第八条、第十四条至第十六条、第二十八条：<https://www.pbc.gov.cn/goutongjiaoliu/113456/113469/2025092212544290835/index.html>
- SQLite 触发器与外键文档：<https://www.sqlite.org/lang_createtrigger.html>、<https://www.sqlite.org/foreignkeys.html>
- 本册其余页面：[总览](../Overview/index.md)、[尽职调查](../DueDiligence/index.md)、[筛查](../Screening/index.md)、[监测](../Monitoring/index.md)、[分诊](../AlertTriage/index.md)、[调查](../CaseInvestigation/index.md)、[报送](../Reporting/index.md)、[治理](../Governance/index.md)
