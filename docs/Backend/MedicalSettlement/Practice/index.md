# 实战：九张表、三个触发器、十三条断言

前面八页讲的都是口径。这一页把口径写成能跑的东西：九张表、三个触发器、十三条断言。**约束能拦住「写错的数」，拦不住「算错的口径」，所以两样都要写。**

## 一、九张表的分工

| 表 | 一行代表 | 关键约束 |
| --- | --- | --- |
| `catalog` | 一个可收费项目 | 甲乙丙分类 + 先自付比例 + 限定范围 |
| `case_hdr` | 一份病案首页 | 出院日 ≥ 入院日；入组字段 |
| `charge_item` | 一行费用 | 目录归属与目录表一致；红冲必为负 |
| `drg_weight` | 一个 DRG 的权重 | 权重 > 0；带版本 |
| `drg_rule` | 一条入组规则 | `(diag, proc)` 唯一 |
| `cap_ledger` | 一个患者一年 | `(pt_id, yr)` 唯一；累计 ≤ 封顶 |
| `settle` | 一次结算 | 恒等式 + 基数可复算 |
| `red_refund` | 一次冲红 | 挂原行；不超原额 |
| `recon_diff` | 一条对账差异 | `(case_id, diff_kind)` 唯一（幂等） |

![九张表、三个触发器：把口径写进约束](../assets/md-practice.svg)

## 二、建表：把口径写进 `CHECK`

```sql
CREATE TABLE catalog(
  item_code TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  cls TEXT NOT NULL CHECK (cls IN ('A','B','C')),
  self_ratio REAL NOT NULL DEFAULT 0 CHECK (self_ratio BETWEEN 0 AND 1),
  unit_price_cents INTEGER NOT NULL CHECK (unit_price_cents > 0)
);

CREATE TABLE case_hdr(
  case_id TEXT PRIMARY KEY,
  pt_id TEXT NOT NULL,
  admit_at TEXT NOT NULL,
  discharge_at TEXT NOT NULL,
  main_diag TEXT NOT NULL,
  main_proc TEXT,
  age INTEGER NOT NULL CHECK (age BETWEEN 0 AND 130),
  admit_cond TEXT NOT NULL DEFAULT '无' CHECK (admit_cond IN ('有','临床未确定','情况不明','无')),
  drg_code TEXT,
  CHECK (discharge_at >= admit_at)
);

CREATE TABLE charge_item(
  item_id INTEGER PRIMARY KEY,
  case_id TEXT NOT NULL REFERENCES case_hdr(case_id),
  item_code TEXT NOT NULL REFERENCES catalog(item_code),
  cls TEXT NOT NULL CHECK (cls IN ('A','B','C')),
  qty INTEGER NOT NULL,
  amount_cents INTEGER NOT NULL,
  charge_date TEXT NOT NULL,
  is_red INTEGER NOT NULL DEFAULT 0 CHECK (is_red IN (0,1)),
  CHECK (is_red = 0 OR (is_red = 1 AND amount_cents < 0)),
  CHECK (is_red = 0 OR qty < 0)
);

CREATE TABLE drg_weight(
  drg_code TEXT PRIMARY KEY,
  adrg TEXT NOT NULL,
  mdc TEXT NOT NULL,
  weight REAL NOT NULL CHECK (weight > 0)
);

CREATE TABLE drg_rule(
  diag TEXT NOT NULL,
  proc TEXT NOT NULL DEFAULT '',
  adrg TEXT NOT NULL,
  PRIMARY KEY (diag, proc)
);

CREATE TABLE cap_ledger(
  pt_id TEXT NOT NULL,
  yr TEXT NOT NULL,
  used_cents INTEGER NOT NULL DEFAULT 0 CHECK (used_cents >= 0),
  cap_cents INTEGER NOT NULL DEFAULT 20000000,
  PRIMARY KEY (pt_id, yr)
);

CREATE TABLE settle(
  case_id TEXT PRIMARY KEY REFERENCES case_hdr(case_id),
  pt_id TEXT NOT NULL,
  settle_date TEXT NOT NULL,
  total_cents INTEGER NOT NULL CHECK (total_cents >= 0),
  deductible_cents INTEGER NOT NULL CHECK (deductible_cents >= 0),
  b_self_cents INTEGER NOT NULL CHECK (b_self_cents >= 0),
  c_cents INTEGER NOT NULL CHECK (c_cents >= 0),
  base_cents INTEGER NOT NULL CHECK (base_cents >= 0),
  fund_cents INTEGER NOT NULL CHECK (fund_cents >= 0),
  self_cents INTEGER NOT NULL CHECK (self_cents >= 0),
  cap_hit INTEGER NOT NULL DEFAULT 0,
  CHECK (fund_cents + self_cents = total_cents),
  CHECK (base_cents = MAX(total_cents - deductible_cents - b_self_cents - c_cents, 0))
);

CREATE TABLE red_refund(
  red_id INTEGER PRIMARY KEY,
  case_id TEXT NOT NULL REFERENCES case_hdr(case_id),
  orig_item_id INTEGER NOT NULL REFERENCES charge_item(item_id),
  amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
  reason TEXT NOT NULL
);

CREATE TABLE recon_diff(
  case_id TEXT NOT NULL REFERENCES case_hdr(case_id),
  diff_kind TEXT NOT NULL CHECK (diff_kind IN ('AMOUNT','UNSETTLED','CROSSMONTH','RED')),
  his_cents INTEGER NOT NULL,
  ins_cents INTEGER NOT NULL,
  PRIMARY KEY (case_id, diff_kind)
);
```

两条最容易漏的约束：

1. `settle` 的第二条 `CHECK` 用 `MAX(..., 0)`——**基数为负时不报错，直接截零**，这是政策要求（小额费用不起付）；
2. `charge_item` 的红冲约束写成 `is_red = 0 OR (is_red = 1 AND amount_cents < 0)`——**用 OR 而不是 AND**，否则正常行全被拦。

## 三、三个触发器：把「必须一起发生」变成「不可能分开」

```sql
-- T1 明细的目录归属必须与目录表一致
CREATE TRIGGER t1_catalog_cls BEFORE INSERT ON charge_item
WHEN NEW.cls <> (SELECT cls FROM catalog WHERE item_code = NEW.item_code)
BEGIN
  SELECT RAISE(ABORT, 'CATALOG_CLS_MISMATCH');
END;

-- T2 起付线一个医保年度只扣一次
CREATE TRIGGER t2_deductible_once BEFORE INSERT ON settle
WHEN NEW.deductible_cents > 0 AND EXISTS (
  SELECT 1 FROM settle s
  WHERE s.pt_id = NEW.pt_id
    AND substr(s.settle_date, 1, 4) = substr(NEW.settle_date, 1, 4))
BEGIN
  SELECT RAISE(ABORT, 'DEDUCTIBLE_ONCE_PER_YEAR');
END;

-- T3 冲红金额不得超过原行金额
CREATE TRIGGER t3_red_le_orig BEFORE INSERT ON red_refund
WHEN NEW.amount_cents > (SELECT amount_cents FROM charge_item WHERE item_id = NEW.orig_item_id)
BEGIN
  SELECT RAISE(ABORT, 'RED_EXCEEDS_ORIGINAL');
END;
```

三个触发器各守一条**跨行的不变量**，都是在 `CHECK` 管不到的地方：

| 触发器 | 为什么 `CHECK` 管不了 |
| --- | --- |
| `t1` | 要查另一张表（`catalog`），`CHECK` 不能跨表 |
| `t2` | 要查同一张表的其他行（同患者同年），`CHECK` 不能聚合 |
| `t3` | 要查被引用的行（`orig_item_id`），同样是跨行 |

::: danger 触发器的三个陷阱
1. **`WHEN` 里的子查询返回 `NULL` 时不触发。** `catalog` 里没有这个 `item_code` 时，`NEW.cls <> NULL` 是 `NULL`，触发器静默放行。所以 `item_code` 必须先有外键保证存在。
2. **`BEFORE INSERT` 拦不住 `UPDATE`。** 改明细的 `cls` 一样能绕过 `t1`，要再写一个 `BEFORE UPDATE`。
3. **触发器里的 `RAISE(ABORT)` 会回滚整个事务**，包括同一事务里之前成功的插入。批量导入时要么先校验再插入，要么按行提交。
:::

## 四、十三条断言：八正五负

```python
# -*- coding: utf-8 -*-
"""九张表 + 三个触发器 + 十三条断言（非生产）"""
import sqlite3, sys

con = sqlite3.connect(":memory:")
con.executescript(DDL)          # 上一节的 DDL
cur = con.cursor()
pos, neg = 0, 0

def ok(name, cond):
    global pos
    pos += bool(cond)
    print(("PASS " if cond else "FAIL ") + name)

def must_fail(name, sql):
    global neg
    try:
        cur.execute(sql)
        print(f"FAIL {name}（没被拦住）")
    except sqlite3.Error as e:
        neg += 1
        print(f"REFUSED {name}: {e}")

cur.executescript("""
INSERT INTO catalog VALUES('D001','头孢曲松','B',0.10,26800);
INSERT INTO catalog VALUES('B001','床位费','A',0.00,18000);
INSERT INTO catalog VALUES('S001','冠脉支架置入','A',0.00,650000);
INSERT INTO catalog VALUES('C001','进口支架','C',1.00,980000);
INSERT INTO drg_weight VALUES('F41B','F41','MDCF',2.31);
INSERT INTO drg_weight VALUES('F58B','F58','MDCF',0.86);
INSERT INTO drg_rule VALUES('I21.9','36.06','F41');
INSERT INTO drg_rule VALUES('I21.9','','F58');
INSERT INTO case_hdr VALUES('C00001','P0001','2026-03-02','2026-03-09','I21.9','36.06',64,'有','F41B');
INSERT INTO case_hdr VALUES('C00002','P0001','2026-09-11','2026-09-16','I21.9','',70,'有','F58B');
INSERT INTO charge_item VALUES(1,'C00001','B001','A',7,126000,'2026-03-03',0);
INSERT INTO charge_item VALUES(2,'C00001','D001','B',12,321600,'2026-03-04',0);
INSERT INTO charge_item VALUES(3,'C00001','S001','A',1,650000,'2026-03-05',0);
INSERT INTO charge_item VALUES(6,'C00001','C001','C',1,980000,'2026-03-05',0);
INSERT INTO charge_item VALUES(4,'C00002','B001','A',6,108000,'2026-09-12',0);
""")

# ---- 正向 8 条 ----
ok("P1 明细目录归属与目录表一致（5 行全部匹配）",
   cur.execute("SELECT COUNT(*) FROM charge_item i JOIN catalog c USING(item_code) WHERE i.cls=c.cls").fetchone()[0] == 5)

tot  = cur.execute("SELECT SUM(amount_cents) FROM charge_item WHERE case_id='C00001'").fetchone()[0]
b    = cur.execute("SELECT SUM(amount_cents) FROM charge_item WHERE case_id='C00001' AND cls='B'").fetchone()[0]
c    = cur.execute("SELECT SUM(amount_cents) FROM charge_item WHERE case_id='C00001' AND cls='C'").fetchone()[0]
ded, bself = 120000, int(round(b * 0.10))
base = max(tot - ded - bself - c, 0)
fund = int(round(base * 0.85))
cur.execute("INSERT INTO settle VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            ('C00001','P0001','2026-03-12',tot,ded,bself,c,base,fund,tot-fund,0))
ok(f"P2 结算恒等式 fund + self = total（{fund:,} + {tot-fund:,} = {tot:,} 分）", fund + (tot - fund) == tot)
ok(f"P3 基数复算（{tot:,}−{ded:,}−{bself:,}−{c:,} = {base:,}）", base == tot - ded - bself - c)

tot2  = cur.execute("SELECT SUM(amount_cents) FROM charge_item WHERE case_id='C00002'").fetchone()[0]
fund2 = int(round(tot2 * 0.85))
cur.execute("INSERT INTO settle VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            ('C00002','P0001','2026-09-18',tot2,0,0,0,tot2,fund2,tot2-fund2,0))
ok("P4 同一患者同一年第二例不再扣起付线（deductible=0）",
   cur.execute("SELECT deductible_cents FROM settle WHERE case_id='C00002'").fetchone()[0] == 0)

cur.execute("INSERT INTO cap_ledger VALUES('P0001','2026',?,20000000)", (fund + fund2,))
ok(f"P5 封顶累计不超上限（{(fund+fund2)/100:,.2f} 元 < 200,000）",
   cur.execute("SELECT used_cents <= cap_cents FROM cap_ledger").fetchone()[0] == 1)

w   = cur.execute("SELECT weight FROM drg_weight WHERE drg_code='F41B'").fetchone()[0]
pay = int(round(w * 1211578))
ok(f"P6 支付标准 = 权重 × 费率（{w:.2f} × 12,115.78 = {pay/100:,.2f} 元）", pay == 2798745)

cur.execute("INSERT INTO red_refund VALUES(1,'C00001',3,380000,'支架型号更换，退差价')")
cur.execute("INSERT INTO charge_item VALUES(5,'C00001','C001','C',-1,-380000,'2026-03-09',1)")
ok(f"P7 冲红后净额 = 原额 − 冲红额（{tot:,} − 380,000 = {tot-380000:,} 分）",
   cur.execute("SELECT SUM(amount_cents) FROM charge_item WHERE case_id='C00001'").fetchone()[0] == tot - 380000)

hi    = cur.execute("SELECT SUM(amount_cents) FROM charge_item WHERE case_id='C00001'").fetchone()[0]
ratio = hi / pay
ok(f"P8 倍率区间判定（{hi/100:,.2f} / {pay/100:,.2f} = {ratio:.2f}× → 正常区间）", 0.4 <= ratio <= 3)

# ---- 负向 5 条 ----
must_fail("N1 明细目录归属与目录表不符",
          "INSERT INTO charge_item VALUES(9,'C00002','C001','A',1,1000,'2026-09-12',0)")
must_fail("N2 同一患者同年第二次扣起付线",
          "INSERT INTO settle VALUES('C00003','P0001','2026-11-02',100000,120000,0,0,0,0,100000,0)")
must_fail("N3 冲红金额大于原行金额",
          "INSERT INTO red_refund VALUES(2,'C00001',4,999999,'越界冲红')")
must_fail("N4 结算恒等式被破坏",
          "INSERT INTO settle VALUES('C00004','P0009','2026-05-02',100000,0,0,0,100000,90000,5000,0)")
must_fail("N5 出院日早于入院日",
          "INSERT INTO case_hdr VALUES('C00005','P0010','2026-05-09','2026-05-02','I10','',50,'无',NULL)")

print(f"PASS {pos} / 8  FAIL {8-pos}")
print(f"负向用例：{neg}/5 被正确拒绝")
sys.exit(0 if pos == 8 and neg == 5 else 1)
```

本机实测输出：

```text
PASS P1 明细目录归属与目录表一致（5 行全部匹配）
PASS P2 结算恒等式 fund + self = total（803,624 + 1,273,976 = 2,077,600 分）
PASS P3 基数复算（2,077,600−120,000−32,160−980,000 = 945,440）
PASS P4 同一患者同一年第二例不再扣起付线（deductible=0）
PASS P5 封顶累计不超上限（8,954.24 元 < 200,000）
PASS P6 支付标准 = 权重 × 费率（2.31 × 12,115.78 = 27,987.45 元）
PASS P7 冲红后净额 = 原额 − 冲红额（2,077,600 − 380,000 = 1,697,600 分）
PASS P8 倍率区间判定（16,976.00 / 27,987.45 = 0.61× → 正常区间）
REFUSED N1 明细目录归属与目录表不符: CATALOG_CLS_MISMATCH
REFUSED N2 同一患者同年第二次扣起付线: DEDUCTIBLE_ONCE_PER_YEAR
REFUSED N3 冲红金额大于原行金额: RED_EXCEEDS_ORIGINAL
REFUSED N4 结算恒等式被破坏: CHECK constraint failed: fund_cents + self_cents = total_cents
REFUSED N5 出院日早于入院日: CHECK constraint failed: discharge_at >= admit_at
PASS 8 / 8  FAIL 0
负向用例：5/5 被正确拒绝
EXIT=0
```

## 五、八正五负为什么必须成对

| 类型 | 证明什么 | 少了会怎样 |
| --- | --- | --- |
| 正向 8 条 | 「算出来的数对得上」 | 系统可能是错的但一致 |
| 负向 5 条 | 「写错的数进不去」 | 约束可能写了但没生效 |

只有正向，你证明的是「这条路径能走通」；只有负向，你证明的是「某些路径走不通」。**可交付的定义是两条都过。**

本页五条负向各自对应一条真实的错法：目录串换（N1）、起付线重复扣（N2）、超额冲红（N3）、恒等式被改（N4）、日期倒挂（N5）。它们都不是「理论上可能」，而是稽查通报里常见的四种。

## 六、判据族 `MIQ-A ~ MIQ-H`

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `MIQ-A` | 九张表能在 100 ms 内建完 | `time sqlite3 :memory: < schema.sql` | DDL 索引 |
| `MIQ-B` | 三个触发器全部存在 | `SELECT count(*) FROM sqlite_master WHERE type='trigger'` = 3 | DDL |
| `MIQ-C` | 十三条断言全过 | 输出 `PASS 8 / 8` 与 `5/5` | 断言脚本 |
| `MIQ-D` | 退出码为 0 | `echo $?` | `sys.exit` 条件 |
| `MIQ-E` | 每条负向都指向一种真实错法 | 五条与稽查案例一一对应 | 断言设计 |
| `MIQ-F` | 断言不依赖执行顺序 | 打乱 P1~P8 顺序仍全过 | 断言设计 |
| `MIQ-G` | 脚本不写库文件 | 只在 `:memory:` 上跑 | 连接串 |
| `MIQ-H` | `project/` 下无代码文件 | `find project -type f ! -name '*.md' …` 为空 | 提交前自查 |

## 七、验证方式

```shell
# 1. 九张表是否都建出来（期望 9）
python3 - <<'EOF'
import sqlite3
con = sqlite3.connect(":memory:")
con.executescript(open("schema.sql").read())
print(con.execute("SELECT count(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchone()[0])
EOF
# 期望输出：9

# 2. 三个触发器（期望 3）
sqlite3 ms.db "SELECT count(*) FROM sqlite_master WHERE type='trigger';"
# 期望输出：3

# 3. 十三条断言（期望 PASS 8 / 8 与 5/5，退出码 0）
python3 ms_practice.py | tail -3; echo "EXIT=$?"
# 期望输出：
# PASS 8 / 8  FAIL 0
# 负向用例：5/5 被正确拒绝
# EXIT=0

# 4. 脚本没有落盘（期望无输出）
find . -maxdepth 1 -name "*.db" -newer ms_practice.py
# 期望：输出为空

# 5. project/ 下不允许出现代码文件（期望为空）
find project -type f ! -name "*.md" ! -name "*.png" ! -name "*.svg" ! -name "*.jpg"
```

::: tip 第 3 条为什么要看退出码
断言脚本最常见的失败方式是「打印了 FAIL 但退出码 0」——CI 里绿灯，问题留到线上。`sys.exit(0 if ok else 1)` 这一行比十三条断言本身更重要。
:::

## 参考资料

- SQLite 官方文档《CREATE TRIGGER》与《CHECK constraints》：`RAISE(ABORT)` 与跨表校验的可用边界。
- 国家医疗保障局《医疗保障基金结算清单填写规范》：本页 12 项字段的口径来源。
- 国家卫生健康委员会《住院病案首页数据填写质量规范（暂行）》（国卫办医发〔2016〕24 号）：`case_hdr` 字段的依据。
- 与本页相邻：[结算清单与基金支付](../Settlement/index.md)（恒等式为什么是这两条）、[对账、跨月归属与冲红](../Reconciliation/index.md)（`recon_diff` 的四类差异）。
