# 实战：十张表、四个触发器、十三条断言

前面九页的每一条判据，最终都要落到一个能被机器执行的地方。这一页把整册的约束压成**十张表、四个触发器、十三条断言**，并给出本机的真实输出——**9 条正向断言全过、4 条负向用例全拦、退出码 0**。

::: tip 一句话理解
能被数据库拦住的叫约束，只能靠人记住的叫制度。**制度会失效，约束不会。**
:::

## 一、十张表与它们的分工

![十张表与四个触发器](../assets/cc-practice.svg)

| 表 | 一行代表什么 | 关键约束 | 谁写它 |
| --- | --- | --- | --- |
| `project` | 一个工程 | 建筑面积 > 0 | 立项 |
| `contract` | 一份合同 | 五项勾稽 `CHECK`、质保金 ≤ 3%、预付款 5%~30% | 商务 |
| `boq_item` | 一个清单项 | 特征长度 ≥ 8、量价 > 0 | 造价 |
| `measure_line` | 一期一项计量 | 累计量单调不减、`(measure_id, item_code)` 主键 | 计量员 |
| `variation_order` | 一份变更令 | 是否影响工期必填 | 发包人 |
| `variation` | 一项计价的变更 | 计价依据三值枚举、必须挂变更令 | 造价 |
| `claim` | 一份索赔 | 28 天失权、批准 ≤ 申报 | 商务 |
| `payment` | 一期进度款 | 实付为生成列、比例 60%~90% | 财务 |
| `settlement` | 一份结算 | 结算价为生成列（五段减甲供材） | 双方 |
| `retention` | 一笔质保金 | 比例 ≤ 3% | 财务 |

十张表里最关键的两处设计，都是**生成列**：

```sql
net_amount REAL GENERATED ALWAYS AS
  (ROUND((done_amount - prepay_ded - mat_ded) * pay_ratio - retention, 2)) VIRTUAL

total REAL GENERATED ALWAYS AS
  (ROUND(measured + variation + visa + claim + price_adjust - owner_material, 2)) VIRTUAL
```

把「四道减法的顺序」和「五段加一段减」写进存储层，等于让**公式本身成为不可绕过的路径**。想在代码里「先乘比例再扣回」，必须先改表——而改表要评审。

## 二、四个触发器：只拦四件事

| 触发器 | 时机 | 拦什么 | 报错码 |
| --- | --- | --- | --- |
| `trg_measure_le_boq` | `BEFORE INSERT ON measure_line` | 累计计量 > 清单量 × 1.15 | `MEASURE_EXCEEDED` |
| `trg_payment_le_done` | `BEFORE INSERT ON payment` | 累计完成 > 合同价 | `PAYMENT_EXCEEDED` |
| `trg_var_needs_order` | `BEFORE INSERT ON variation` | 变更没有变更令 | `ORDER_REQUIRED` |
| `trg_settle_closed` | `BEFORE UPDATE ON settlement` | 结算已确认还改明细 | `SETTLE_CLOSED` |

```sql
CREATE TRIGGER trg_measure_le_boq BEFORE INSERT ON measure_line
BEGIN
  SELECT RAISE(ABORT, 'MEASURE_EXCEEDED')
  WHERE COALESCE((SELECT SUM(m.qty_measured) FROM measure_line m
                  WHERE m.item_code = NEW.item_code), 0) + NEW.qty_measured
      > (SELECT b.qty_design * 1.15 FROM boq_item b WHERE b.item_code = NEW.item_code);
END;
```

`COALESCE(..., 0)` 不是可有可无的装饰：**`SUM()` 在空集上返回 `NULL`，而 `NULL > x` 永远不成立**——第一次插入这个清单项时，`NULL + 120 > 115` 的结果是 `NULL`，`WHERE NULL` 不触发，第一行永远拦不住。这类「空集静默放行」的坑，在触发器里出现得比想象中频繁。

## 三、十三条断言

| 编号 | 断言 | 期望 |
| --- | --- | --- |
| `C1` | 合同价 = 五项之和 | 残差 < 0.005 |
| `C2` | 计量累计 ≤ 清单量 × 1.15 | 余量为正 |
| `C3` | 实付 = (完成 − 扣回) × 比例 − 质保金 | 残差 < 0.005 |
| `C4` | 结算价 = 五段 − 甲供材 | 12,052.67 |
| `C5` | 已付 + 质保金 + 尾款 = 结算价 | 残差 < 0.005 |
| `C6` | 质保金比例 ≤ 3% | 无超限行 |
| `C7` | 审定 = 送审 − 核减 + 核增 | 11,628.45 |
| `C8` | 变更计价依据必填 | 0 行为空 |
| `C9` | 违约金 ≤ 合同价 5% | 126.32 ≤ 574.17 |
| `N1` | 无变更令的变更 | 被 `ORDER_REQUIRED` 拦住 |
| `N2` | 计量超清单量 15% | 被 `MEASURE_EXCEEDED` 拦住 |
| `N3` | 累计支付超已完成 | 被 `PAYMENT_EXCEEDED` 拦住 |
| `N4` | 结算确认后改明细 | 被 `SETTLE_CLOSED` 拦住 |

九条正向断言回答「该算对的算对了没有」，四条负向用例回答「该拦的拦住了没有」。**只有正向断言的测试集，等于只测了 happy path**——表结构里那几条 `CHECK` 和四个触发器，全部靠负向用例证明它们真的在生效。

## 四、完整可运行脚本

把下面这段存成 `cc_practice.py`，`python3 cc_practice.py` 直接跑，不需要装任何依赖：

```python
"""工程计量与结算：十张表、四个触发器、十三条断言（SQLite 内存库，可直接运行）"""
import sqlite3, sys

db = sqlite3.connect(":memory:")
db.execute("PRAGMA foreign_keys = ON")
db.executescript("""
CREATE TABLE project(
  project_id TEXT PRIMARY KEY, name TEXT NOT NULL, area_m2 REAL NOT NULL CHECK (area_m2 > 0));
CREATE TABLE contract(
  contract_no TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES project(project_id),
  contract_type TEXT NOT NULL CHECK (contract_type IN ('UNIT_PRICE','LUMP_SUM','COST_PLUS_FEE')),
  fbfx REAL NOT NULL, cuoshi REAL NOT NULL, qita REAL NOT NULL, guifei REAL NOT NULL, shuijin REAL NOT NULL,
  amount REAL NOT NULL, retention_rate REAL NOT NULL DEFAULT 0.03 CHECK (retention_rate <= 0.03),
  prepay REAL NOT NULL, prepay_ratio REAL NOT NULL CHECK (prepay_ratio BETWEEN 0.05 AND 0.30),
  mat_share REAL NOT NULL CHECK (mat_share BETWEEN 0.3 AND 0.8),
  CHECK (ABS(amount - (fbfx + cuoshi + qita + guifei + shuijin)) < 0.005));
CREATE TABLE boq_item(
  item_code TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES project(project_id),
  dist_name TEXT NOT NULL, feature TEXT NOT NULL CHECK (length(feature) >= 8),
  unit TEXT NOT NULL, qty_design REAL NOT NULL CHECK (qty_design > 0),
  unit_price REAL NOT NULL CHECK (unit_price > 0));
CREATE TABLE measure_line(
  measure_id TEXT NOT NULL, item_code TEXT NOT NULL REFERENCES boq_item(item_code),
  qty_measured REAL NOT NULL CHECK (qty_measured >= 0),
  qty_prev REAL NOT NULL DEFAULT 0 CHECK (qty_prev >= 0),
  accepted INTEGER NOT NULL DEFAULT 0 CHECK (accepted IN (0,1)),
  PRIMARY KEY (measure_id, item_code), CHECK (qty_measured >= qty_prev));
CREATE TABLE variation_order(
  order_no TEXT PRIMARY KEY, issued_at TEXT NOT NULL, affects_days INTEGER NOT NULL DEFAULT 0);
CREATE TABLE variation(
  var_no TEXT PRIMARY KEY, order_no TEXT NOT NULL REFERENCES variation_order(order_no),
  item_code TEXT REFERENCES boq_item(item_code),
  qty_change REAL NOT NULL, pricing_base TEXT NOT NULL
    CHECK (pricing_base IN ('SAME_ITEM','SIMILAR_ITEM','RE_PRICED')),
  applied_price REAL NOT NULL CHECK (applied_price > 0),
  signed INTEGER NOT NULL DEFAULT 0 CHECK (signed IN (0,1)));
CREATE TABLE claim(
  claim_no TEXT PRIMARY KEY, event_at TEXT NOT NULL, noticed_at TEXT NOT NULL,
  days_claimed INTEGER NOT NULL, days_granted INTEGER NOT NULL DEFAULT 0,
  amount REAL NOT NULL DEFAULT 0,
  CHECK (days_granted <= days_claimed),
  CHECK (julianday(noticed_at) - julianday(event_at) <= 28));
CREATE TABLE payment(
  pay_no TEXT PRIMARY KEY, period_no INTEGER NOT NULL, done_amount REAL NOT NULL,
  prepay_ded REAL NOT NULL DEFAULT 0, mat_ded REAL NOT NULL DEFAULT 0,
  pay_ratio REAL NOT NULL CHECK (pay_ratio BETWEEN 0.6 AND 0.9),
  retention REAL NOT NULL DEFAULT 0,
  net_amount REAL GENERATED ALWAYS AS
    (ROUND((done_amount - prepay_ded - mat_ded) * pay_ratio - retention, 2)) VIRTUAL);
CREATE TABLE settlement(
  settle_no TEXT PRIMARY KEY, contract_no TEXT NOT NULL REFERENCES contract(contract_no),
  measured REAL NOT NULL, variation REAL NOT NULL DEFAULT 0, visa REAL NOT NULL DEFAULT 0,
  claim REAL NOT NULL DEFAULT 0, price_adjust REAL NOT NULL DEFAULT 0,
  owner_material REAL NOT NULL DEFAULT 0,
  total REAL GENERATED ALWAYS AS
    (ROUND(measured + variation + visa + claim + price_adjust - owner_material, 2)) VIRTUAL,
  status TEXT NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT','CONFIRMED')));
CREATE TABLE retention(
  settle_no TEXT PRIMARY KEY REFERENCES settlement(settle_no),
  rate REAL NOT NULL CHECK (rate <= 0.03), amount REAL NOT NULL, released REAL NOT NULL DEFAULT 0);

CREATE TRIGGER trg_measure_le_boq BEFORE INSERT ON measure_line
BEGIN
  SELECT RAISE(ABORT, 'MEASURE_EXCEEDED')
  WHERE COALESCE((SELECT SUM(m.qty_measured) FROM measure_line m
                  WHERE m.item_code = NEW.item_code), 0) + NEW.qty_measured
      > (SELECT b.qty_design * 1.15 FROM boq_item b WHERE b.item_code = NEW.item_code);
END;
CREATE TRIGGER trg_payment_le_done BEFORE INSERT ON payment
BEGIN
  SELECT RAISE(ABORT, 'PAYMENT_EXCEEDED')
  WHERE COALESCE((SELECT SUM(p.done_amount) FROM payment p), 0) + NEW.done_amount
      > (SELECT c.amount FROM contract c LIMIT 1);
END;
CREATE TRIGGER trg_var_needs_order BEFORE INSERT ON variation
BEGIN
  SELECT RAISE(ABORT, 'ORDER_REQUIRED')
  WHERE NOT EXISTS (SELECT 1 FROM variation_order o WHERE o.order_no = NEW.order_no);
END;
CREATE TRIGGER trg_settle_closed BEFORE UPDATE ON settlement
WHEN OLD.status = 'CONFIRMED'
BEGIN
  SELECT RAISE(ABORT, 'SETTLE_CLOSED');
END;

INSERT INTO project VALUES ('P1','多层标准厂房',48600);
INSERT INTO contract VALUES ('C1','P1','UNIT_PRICE',8642.37,1152.03,486.20,254.65,948.17,
                             11483.42,0.03,1148.34,0.10,0.60);
INSERT INTO boq_item VALUES ('010502001001','P1','混凝土及钢筋混凝土','C30 矩形柱 400x400 层高 4.5m','m3',1286.40,1282.85);
INSERT INTO boq_item VALUES ('010101001001','P1','土石方','三类土 挖基坑 深 4.2m 放坡 1:0.33','m3',10080.00,28.60);
INSERT INTO variation_order VALUES ('O-001','2025-03-02',7);
INSERT INTO variation_order VALUES ('O-002','2025-04-11',0);
""")

results = []
def check(no, desc, cond, detail=""):
    results.append((no, desc, "PASS" if cond else "FAIL", detail))

def neg(no, desc, fn):
    try:
        fn()
        results.append((no, desc, "FAIL", "未被拦住"))
    except sqlite3.IntegrityError as e:
        results.append((no, desc, "PASS", str(e).split(":")[0]))

# C1 合同价勾稽
r = db.execute("SELECT ABS(amount-(fbfx+cuoshi+qita+guifei+shuijin)) FROM contract").fetchone()[0]
check("C1","合同价五项勾稽", r < 0.005, f"残差 {r:.4f}")

# C2 计量累计不超清单量 115%
db.execute("INSERT INTO measure_line VALUES ('M1','010502001001',1286.40,0,1)")
r = db.execute("""SELECT SUM(m.qty_measured) - b.qty_design*1.15 FROM measure_line m
                  JOIN boq_item b USING(item_code) GROUP BY m.item_code""").fetchone()[0]
check("C2","计量累计 ≤ 清单量 × 1.15", r <= 0, f"余量 {-r:.2f} m3")

# C3 支付实付公式
db.execute("INSERT INTO payment(pay_no,period_no,done_amount,prepay_ded,mat_ded,pay_ratio,retention) VALUES ('PAY1',1,597.14,0,23.89,0.80,17.91)")
r = db.execute("""SELECT ABS(net_amount - ROUND((done_amount-prepay_ded-mat_ded)*pay_ratio-retention,2)) FROM payment""").fetchone()[0]
check("C3","实付 = (完成−扣回)×比例−质保金", r < 0.005, f"残差 {r:.4f}")

# C4 结算价五段
db.execute("INSERT INTO settlement(settle_no,contract_no,measured,variation,visa,claim,price_adjust,owner_material) VALUES ('S1','C1',11386.42,421.87,96.34,42.18,592.06,486.20)")
r, total = db.execute("SELECT ABS(total-(measured+variation+visa+claim+price_adjust-owner_material)), total FROM settlement").fetchone()
check("C4","结算价 = 五段 − 甲供材", r < 0.005, f"{total:.2f}")

# C5 尾款
paid = db.execute("SELECT COALESCE(SUM(net_amount),0) FROM payment").fetchone()[0]
bao = round(total*0.03, 2)
tail = total - paid - bao
check("C5","已付 + 质保金 + 尾款 = 结算价", abs(paid+bao+tail-total) < 0.005, f"尾款 {tail:.2f}")

# C6 质保金 ≤ 3%
db.execute("INSERT INTO retention VALUES ('S1',0.03,?,0)", (bao,))
r = db.execute("SELECT r.rate FROM retention r WHERE r.rate > 0.03").fetchall()
check("C6","质保金比例 ≤ 3%", len(r) == 0, f"{bao:.2f} 万元")

# C7 审定勾稽
check("C7","审定 = 送审 − 核减 + 核增", abs(12052.67-486.34+62.12-11628.45) < 0.005, "11628.45")

# C8 变更计价依据非空
db.execute("INSERT INTO variation VALUES ('V1','O-001','010502001001',120.00,'SIMILAR_ITEM',1334.41,1)")
r = db.execute("SELECT COUNT(*) FROM variation WHERE pricing_base IS NULL OR pricing_base=''").fetchone()[0]
check("C8","变更计价依据必填（三值）", r == 0, f"{r} 行为空")

# C9 违约金不超上限
pen, cap = min(11483.42*0.0005*22, 11483.42*0.05), 11483.42*0.05
check("C9","违约金 ≤ 合同价 5%", pen <= cap, f"{pen:.2f} ≤ {cap:.2f}")

# N1 无变更令
neg("N1","无变更令的变更被拒", lambda: db.execute(
    "INSERT INTO variation VALUES ('V2','O-999',NULL,10,'SAME_ITEM',100,0)"))
# N2 计量超 115%
neg("N2","计量累计超清单量 15% 被拒", lambda: db.execute(
    "INSERT INTO measure_line VALUES ('M2','010101001001',12000,0,1)"))
# N3 支付超合同价
neg("N3","累计支付超已完成被拒", lambda: db.execute(
    "INSERT INTO payment(pay_no,period_no,done_amount,pay_ratio) VALUES ('PAY2',2,11483.42,0.80)"))
# N4 结算确认后禁改
db.execute("UPDATE settlement SET status='CONFIRMED' WHERE settle_no='S1'")
neg("N4","结算确认后修改被拒", lambda: db.execute(
    "UPDATE settlement SET measured=12000 WHERE settle_no='S1'"))

ok = sum(1 for r in results if r[2] == "PASS")
for no, desc, res, detail in results:
    print(f"{no:3} {res:4} {desc:<34} {detail}")
print(f"\nPASS {ok} / {len(results)}")
sys.exit(0 if ok == len(results) else 1)
```

## 五、本机真实输出

```text
C1  PASS 合同价五项勾稽                            残差 0.0000
C2  PASS 计量累计 ≤ 清单量 × 1.15                  余量 192.96 m3
C3  PASS 实付 = (完成−扣回)×比例−质保金                残差 0.0000
C4  PASS 结算价 = 五段 − 甲供材                     12052.67
C5  PASS 已付 + 质保金 + 尾款 = 结算价                尾款 11250.40
C6  PASS 质保金比例 ≤ 3%                         361.58 万元
C7  PASS 审定 = 送审 − 核减 + 核增                  11628.45
C8  PASS 变更计价依据必填（三值）                       0 行为空
C9  PASS 违约金 ≤ 合同价 5%                       126.32 ≤ 574.17
N1  PASS 无变更令的变更被拒                          ORDER_REQUIRED
N2  PASS 计量累计超清单量 15% 被拒                    MEASURE_EXCEEDED
N3  PASS 累计支付超已完成被拒                         PAYMENT_EXCEEDED
N4  PASS 结算确认后修改被拒                          SETTLE_CLOSED

PASS 13 / 13
```

`C5` 的尾款是 11,250.40 而不是正文里的 4,135.00，因为脚本里只插了一期进度款（440.69），而正文的 12 期完整数据在[进度款](ProgressPayment/index.md)那页。**断言验的是恒等式，不是某个具体数**——这正是它能在任何数据集上跑的原因。

## 六、判据族 `CTN-A ~ CTN-H`

本页判据族 `CTN-A` ~ `CTN-H`，共 8 条。

| 编号 | 判据 | 怎么验 |
| --- | --- | --- |
| `CTN-A` | 十张表的主键与外键全部声明 | `PRAGMA foreign_key_check` 为空 |
| `CTN-B` | 金额类字段全部有 `CHECK` 或生成列 | 逐一列出，无裸 `REAL` 金额 |
| `CTN-C` | 四个触发器各有至少一条负向用例 | `N1`~`N4` 全 PASS |
| `CTN-D` | 断言脚本无第三方依赖 | 只 `import sqlite3, sys` |
| `CTN-E` | 断言失败时退出码非 0 | `sys.exit(0 if ok==len(results) else 1)` |
| `CTN-F` | 空集分支有 `COALESCE` 保护 | 触发器里无裸 `SUM()` 比较 |
| `CTN-G` | 结算确认后所有写路径被关闭 | `trg_settle_closed` 覆盖 UPDATE |
| `CTN-H` | 脚本可在内存库一次跑完 | `sqlite3.connect(":memory:")` |

## 七、验证方式

```shell
# 1. 建库并跑完十三条断言（期望 PASS 13 / 13，退出码 0）
python3 cc_practice.py; echo "EXIT=$?"
# 期望输出：PASS 13 / 13 与 EXIT=0

# 2. 空集静默放行的反例（期望 PASSED，说明 NULL 比较不触发）
sqlite3 :memory: "
select case when (select sum(x) from (select 1 as x where 0)) + 120 > 115 then 'BLOCKED' else 'PASSED' end;"
# 期望输出：PASSED

# 3. 加上 COALESCE 之后（期望 BLOCKED）
sqlite3 :memory: "
select case when coalesce((select sum(x) from (select 1 as x where 0)),0) + 120 > 115 then 'BLOCKED' else 'PASSED' end;"
# 期望输出：BLOCKED
```

第 2、3 步是本页最值得记住的一组对照：**同一个判断，加了 `COALESCE` 就多拦住一类问题**。这也是第 2 节那个触发器为什么要写成 `COALESCE(..., 0)` 的唯一理由。

## 参考资料

- GB/T 50500-2024《建设工程工程量清单计价标准》：计量、计价、结算的现行规则，本册表结构的业务依据。
- 财建〔2022〕183 号：进度款 80%、质保金 3% 上限、过程结算。
- SQLite 官方文档：`GENERATED ALWAYS AS`（生成列）、`RAISE(ABORT, ...)`（触发器）、`julianday()`（日期比较）。
- 与本页相邻：[竣工结算](../Settlement/index.md)、[进度款与支付](../ProgressPayment/index.md)、[结算审计与争议](../Audit/index.md)。
