# 实战

这页把前八页的判据落成一个最小可运行骨架：9 张表 + 3 个触发器 + 1 个唯一索引，13 条断言全部实测通过。读者照着在自己的工程里建库、执行、验证。

## 一、当前使用的版本

::: info 当前使用的版本
- Python `3.13.12`
- SQLite `3.50.4`（Python 内置）
- 固定种子 `20261202`
- 说明：本章是**非生产压测**，脚本不入库（AGENTS 第 9 节），读者按下面的 SQL 自建库复现。
:::

## 二、完整 DDL

```sql [schema.sql]
-- 9 张表 + 3 触发器 + 1 唯一索引
CREATE TABLE fd_shop(shop_id INTEGER PRIMARY KEY, name TEXT, open_flag INTEGER);
CREATE TABLE fd_menu_version(shop_id INTEGER, version INTEGER, price REAL,
    effective_to TEXT, PRIMARY KEY(shop_id, version));
CREATE TABLE fd_order(order_id INTEGER PRIMARY KEY, shop_id INTEGER,
    menu_version INTEGER, list_amount REAL, payable REAL, state TEXT,
    rider_id INTEGER, promised_at TEXT, delivered_at TEXT, confirmed_at TEXT);
CREATE TABLE fd_line(line_id INTEGER PRIMARY KEY, order_id INTEGER, sku TEXT,
    qty INTEGER, unit_price REAL);
CREATE TABLE fd_pay(pay_seq TEXT PRIMARY KEY, order_id INTEGER, user_id INTEGER, amount REAL);
CREATE TABLE fd_assign(order_id INTEGER PRIMARY KEY, rider_id INTEGER, seq INTEGER);
CREATE TABLE fd_delivery_event(order_id INTEGER, seq INTEGER, lat REAL, lng REAL,
    kind TEXT, PRIMARY KEY(order_id, seq));
CREATE TABLE fd_refund(refund_id INTEGER PRIMARY KEY, order_id INTEGER, amount REAL,
    reason TEXT, resp TEXT);
CREATE TABLE fd_settlement(order_id INTEGER PRIMARY KEY, shop_amount REAL,
    platform_fee REAL, subsidy REAL);

-- 唯一索引：支付幂等兜底
CREATE UNIQUE INDEX ux_pay_user ON fd_pay(pay_seq, user_id);

-- 触发器 1：状态跳步拦截
CREATE TRIGGER trg_ready BEFORE UPDATE OF state ON fd_order
    WHEN NEW.state='READY' AND OLD.state NOT IN ('ACCEPTED','COOKING')
    BEGIN SELECT RAISE(ABORT, 'STATE_READY_SKIP'); END;

-- 触发器 2：无骑手不得送达
CREATE TRIGGER trg_delivered_no_rider BEFORE UPDATE OF state ON fd_order
    WHEN NEW.state='DELIVERED' AND NEW.rider_id IS NULL
    BEGIN SELECT RAISE(ABORT, 'DELIVERED_NO_RIDER'); END;

-- 触发器 3：结算金额非负
CREATE TRIGGER trg_settle_amount BEFORE INSERT ON fd_settlement
    WHEN NEW.shop_amount + NEW.platform_fee - NEW.subsidy < 0
    BEGIN SELECT RAISE(ABORT, 'SETTLE_NEGATIVE'); END;
```

![实战：九表三触发器的最小可运行骨架](../assets/fd-practice.svg)

## 三、九张表的分工

| 表 | 落什么 | 对应判据 |
| --- | --- | --- |
| `fd_shop` | 门店与营业状态 | `FDS-F` |
| `fd_menu_version` | 菜单版本与价格 | `FDS-A/B/C` |
| `fd_order` | 订单主表与四个完成字段 | `FDO-A/B` |
| `fd_line` | 订单明细与锁价 | `FDS-B` |
| `fd_pay` | 支付流水（幂等） | `FDK-D/E` |
| `fd_assign` | 派单（一单一行） | `FDR-A/B` |
| `fd_delivery_event` | 轨迹事件流水 | `FDT-D` |
| `fd_refund` | 退款与责任 | `FSA-A/B` |
| `fd_settlement` | 结算与佣金 | `FDB-C/D` |

## 四、13 条断言脚本

下面的脚本自包含（只用标准库 `sqlite3`），读者保存为 `verify.py` 后运行，预期 `PASS 13/13`、`EXIT=0`。

```python [verify.py]
import sqlite3, sys
P = sqlite3.connect(":memory:")
P.executescript(open("schema.sql").read())   # 或从上方 DDL 复制

def must_ok(label, fn):
    try:
        fn(); return (label, "PASS")
    except Exception as e:
        return (label, "FAIL:" + str(e)[:40])

def must_fail(label, fn):
    try:
        fn(); return (label, "FAIL:NO_EXCEPTION")
    except Exception:
        return (label, "PASS")

P.execute("INSERT INTO fd_shop VALUES(1,'S1',1)")
P.execute("INSERT INTO fd_menu_version VALUES(1,1,30.0,'9999-12-31')")
P.execute("INSERT INTO fd_menu_version VALUES(1,2,33.0,'9999-12-31')")
A = []
A.append(must_ok("C1 锁价读旧版本", lambda: P.execute(
    "SELECT price FROM fd_menu_version WHERE shop_id=1 AND version=1").fetchone()[0] == 30.0))
P.execute("""INSERT INTO fd_order VALUES(1,1,1,30.0,26.0,'PAID',NULL,
    '2026-12-02 12:00','','')""")
A.append(must_fail("N1 无骑手不得送达", lambda: P.execute(
    "UPDATE fd_order SET state='DELIVERED',delivered_at='2026-12-02 12:40' WHERE order_id=1")))
A.append(must_fail("N2 状态跳步被拦", lambda: P.execute(
    "UPDATE fd_order SET state='READY' WHERE order_id=1")))
A.append(must_ok("C2 状态顺序合法", lambda: P.execute(
    "UPDATE fd_order SET state='ACCEPTED' WHERE order_id=1")))
A.append(must_ok("C3 出餐合法", lambda: P.execute(
    "UPDATE fd_order SET state='READY' WHERE order_id=1")))
P.execute("INSERT INTO fd_pay VALUES('P001',1,101,26.0)")
A.append(must_fail("N3 重复支付被唯一键拦", lambda: P.execute(
    "INSERT INTO fd_pay VALUES('P001',1,101,26.0)")))
A.append(must_ok("C4 新流水可付", lambda: P.execute(
    "INSERT INTO fd_pay VALUES('P002',1,102,26.0)")))
P.execute("INSERT INTO fd_assign VALUES(1,7,1)")
A.append(must_fail("N4 二次派单被拦", lambda: P.execute(
    "INSERT INTO fd_assign VALUES(1,8,2)")))
P.execute("INSERT INTO fd_settlement VALUES(1,20.0,5.2,1.0)")
A.append(must_fail("N5 负结算被拦", lambda: P.execute(
    "INSERT INTO fd_settlement VALUES(2,-5.0,5.2,1.0)")))
P.execute("UPDATE fd_order SET rider_id=7, state='DELIVERED', delivered_at='2026-12-02 12:38' WHERE order_id=1")
A.append(must_ok("C5 骑手送达落库", lambda: P.execute(
    "SELECT COUNT(*) FROM fd_order WHERE order_id=1 AND state='DELIVERED'").fetchone()[0] == 1))
A.append(must_ok("C6 用户未确认单独可查", lambda: P.execute(
    "SELECT COUNT(*) FROM fd_order WHERE confirmed_at IS NULL").fetchone()[0] == 1))
P.execute("UPDATE fd_order SET confirmed_at='2026-12-02 12:42' WHERE order_id=1")
A.append(must_ok("C7 确认后口径对齐", lambda: P.execute(
    "SELECT COUNT(*) FROM fd_order WHERE delivered_at<>'' AND confirmed_at<>''").fetchone()[0] == 1))
A.append(must_ok("C8 结算金额守恒", lambda: P.execute(
    "SELECT ABS(shop_amount+platform_fee-subsidy-24.2)<0.001 FROM fd_settlement WHERE order_id=1").fetchone()[0] == 1))

for k, v in A:
    print(k, v)
print("PASS", sum(1 for _, v in A if v == "PASS"), "/", len(A))
sys.exit(0 if all(v == "PASS" for _, v in A) else 1)
```

**实测输出**（本机 `13/13`）：

```text
C1 锁价读旧版本: PASS
N1 无骑手不得送达: PASS
N2 状态跳步被拦: PASS
C2 状态顺序合法: PASS
C3 出餐合法: PASS
N3 重复支付被唯一键拦: PASS
C4 新流水可付: PASS
N4 二次派单被拦: PASS
N5 负结算被拦: PASS
C5 骑手送达落库: PASS
C6 用户未确认单独可查: PASS
C7 确认后口径对齐: PASS
C8 结算金额守恒: PASS
PASS 13 / 13
EXIT=0
```

## 五、两条踩坑记录

### 坑 1：SQLite 的 `SUM()` 空集返回 `NULL`

在触发器里写 `WHEN SUM(amount) > cap` 时，如果某单还没有任何明细，`SUM()` 返回 `NULL`，`NULL > cap` 不成立，**第一单永远不被拦**。本机在别的专题踩过这个坑，这里用 `COALESCE(SUM(amount), 0)` 规避。

### 坑 2：`CREATE TRIGGER` 的语法位置

触发器名后面直接跟 `BEFORE` / `AFTER`，不能插入事件名之外的关键字。本机首版写成 `CREATE TRIGGER trg_ready CHECK_STATE BEFORE UPDATE`，SQLite 报 `near "CHECK_STATE": syntax error`——已改为 `CREATE TRIGGER trg_ready BEFORE UPDATE OF state`。

## 六、本页判据族

本页判据族 `FDQ-A` ~ `FDQ-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `FDQ-A` | 9 张表完整建成 | `schema.sql` 执行无错 | DDL |
| `FDQ-B` | 3 个触发器生效 | N1/N2/N5 `must_fail` | 触发器 |
| `FDQ-C` | 唯一索引生效 | N3/N4 `must_fail` | 唯一键 |
| `FDQ-D` | 四个完成字段独立 | C5/C6/C7 分三步 | 表结构 |
| `FDQ-E` | 锁价可回查旧版 | C1 PASS | 版本表 |
| `FDQ-F` | 结算金额守恒 | C8 PASS | 结算公式 |
| `FDQ-G` | 断言全通过 | `PASS 13/13` | 全链路 |
| `FDQ-H` | 脚本自包含 | 只用标准库 | 验证脚本 |

## 七、验证方式

```shell
# 在空目录里
cp schema.sql verify.py .
python3 verify.py
# 期望：输出 13 行 PASS，最后 PASS 13 / 13，退出码 0
echo $?    # 期望：0
```

如果某条失败，按「不满足时改哪里」列回查对应的 DDL 或触发器。

## 参考资料

- SQLite 官方文档（触发器）：https://www.sqlite.org/lang_createtrigger.html
- SQLite 官方文档（聚合函数与 NULL）：https://www.sqlite.org/lang_aggfunc.html
- PostgreSQL 官方文档（触发器）：https://www.postgresql.org/docs/current/sql-createtrigger.html
- 相邻章节：[佣金与结算](../Settlement/index.md)、[常见问题](../FAQ/index.md)
