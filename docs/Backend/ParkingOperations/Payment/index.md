# 支付与对账

支付成功只说明渠道收到了钱，不说明应收金额对、不说明只收了一次，更不说明这笔钱属于今天。本页用一条回调幂等键、两个冻结触发器和四类对账差异，把「收了钱」变成可复核的证据。

## 一、一次回调的两条写入路径

![支付与对账：一次回调，两条写入路径](../assets/pk-payment.svg)

渠道重投率 `4.2%`。同一笔支付回调重复到达时：

| 写法 | 落库行数 | 金额影响 |
| --- | --- | --- |
| 无幂等键 | 多出 `11,267` 行 | 虚增 `220,942.79` 元 |
| `UNIQUE(gateway_txn)` | 1 行 | 其余抛 `UNIQUE constraint failed` |

```sql [payment.sql]
CREATE TABLE payment (
  pay_id       INTEGER PRIMARY KEY,
  sess_id      INTEGER NOT NULL REFERENCES parking_session,
  gateway_txn  TEXT NOT NULL UNIQUE,
  amount_cents INTEGER NOT NULL,
  paid_at      TEXT NOT NULL
);
CREATE UNIQUE INDEX ux_paid_session ON payment(sess_id);
CREATE TRIGGER trg_fee_frozen BEFORE UPDATE OF fee_cents ON parking_session
  WHEN OLD.state='PAID' AND NEW.fee_cents<>OLD.fee_cents
  BEGIN SELECT RAISE(ABORT,'E_FEE_FROZEN'); END;
CREATE TRIGGER trg_no_reopen BEFORE UPDATE OF state ON parking_session
  WHEN OLD.state='PAID' AND NEW.state<>'PAID'
  BEGIN SELECT RAISE(ABORT,'E_STATE_FROZEN'); END;
```

两道唯一键挡的是两件不同的事：`gateway_txn` 挡**渠道重投**，`sess_id` 挡**同一停单被两条渠道流水重复结清**。少一道都可以在生产里造成多收。

::: danger 三个支付错法
1. **用 `sess_id` 当幂等键**：渠道重试时可能换一个新的 `gateway_txn`，但同一个 `sess_id`；只用 `sess_id` 会把合法的补付误拒。正确做法是两道唯一键共存，并按错误码区分 `E_TXN_DUP` 与 `E_ALREADY_PAID`。
2. **支付成功后再调一次费率函数**：正确做法是 `TO_PAY` 时一次写完 `fee_cents` + `fee_snapshot`，`PAID` 后金额只读。
3. **对账只报净额**：净额 `34,675.00` 元只暴露双向 `58,445.00` 元的 `59.33%`。正确做法是报四个形状各自的笔数与金额。
:::

## 二、状态推进与回退边界

两条合法路径：出场把 `PARKING` 推进到 `TO_PAY`、回调成功推进到 `PAID`；退款则先进入 `REFUNDING`，冲正完成后到 `REFUNDED`。`PAID` 与 `REFUNDED` 都是终态，不回退。

- `TO_PAY → PAID` 只允许一次，由 `ux_paid_session` 保证；
- `PAID → REFUNDING` 要写 `refund_order`，不能回滚 `payment` 行；
- 退款完成后原 `payment` 行保留，**追加一条负数冲正**，否则渠道对账时对不上原始流水。

## 三、对账四形状

![对账四形状：净额为什么总是看起来没事](../assets/pk-reconcile.svg)

本机 `3,916` 条差异：

| 形状 | 笔数 | 含义 | 金额 |
| --- | --- | --- | --- |
| 漏收 `MISSING` | `1,053` | 场内有单、渠道无流水 | 未到账 |
| 重收 `DUPLICATE` | `589` | 渠道多笔、场内一单 | 需退款 |
| 口径差 `RULE` | `1,410` | 两边金额差 5 元 | 规则版本不一致 |
| 跨日 `CROSS_DAY` | `864` | 清算日与自然日不同 | 时间归属 |

双向绝对 `58,445.00` 元；若把漏收与重收相抵，净额只剩 `34,675.00` 元，**掩盖 `40.67%` 的问题金额**。

```sql [reconcile.sql]
SELECT shape, COUNT(*) AS n, COALESCE(SUM(amount_cents),0) AS cents
FROM reconcile_diff
GROUP BY shape;
-- 注意：SUM() 对空集返回 NULL，无差异的日子必须用 COALESCE，
-- 否则「>=0」的门禁会把 NULL 当成「没有差异」而放行。
```

本机实测 `SELECT SUM(amount_cents) FROM reconcile_diff WHERE sess_id=999` 返回 `NULL`；`NULL > 0` 既不是真也不是假，是 `NULL`，`if` 判断直接跳过——**这条坑让第一天的对账门禁永远绿**。

## 四、退款与冲正

```sql [refund.sql]
INSERT INTO payment(sess_id, gateway_txn, amount_cents, paid_at)
VALUES (:sess_id, :refund_txn, -:amount, :now);
-- 原 payment 行不动；两行金额相加为 0，渠道流水可逐笔追到
```

冲正单独的负数行而不是改原行，才有「发生过、后来撤销」的完整证据链。报表要同时给「毛收入」「退款」「净收入」三个数，只用净收入会让运营看不见退款率。

### 对账日报的一行怎么读

日报不能只给「今日差额 12,770.00 元」这种数。一行完整差异至少包含六个字段：

| 字段 | 示例 | 为什么必须有 |
| --- | --- | --- |
| `shape` | `MISSING` | 决定找渠道还是找场内 |
| `sess_id` | `1024` | 能跳回停单逐笔复核 |
| `gateway_txn` | `TXN-88421` | 能和渠道流水对齐 |
| `amount_cents` | `1500` | 知道少收多少 |
| `day_key` | `2026-09-01` | 跨日形状靠它定位 |
| `rule_version` | `2026-09` | 口径差形状靠它定位 |

```sql [daily-report.sql]
SELECT shape, COUNT(*) AS n, COALESCE(SUM(amount_cents),0) AS cents
FROM reconcile_diff WHERE day_key=:day
GROUP BY shape ORDER BY shape;
```

四类都出一行、没有差异的四类也要出 `0` 行，否则「报表上没出现」与「今天没有差异」无法区分。

## 五、验证方式

1. 同一 `gateway_txn` 插入两次，确认第二次抛 `UNIQUE constraint failed`；
2. 把一张 `PAID` 单的 `fee_cents` 改成 0，确认抛 `E_FEE_FROZEN`；
3. 在空表上执行 `SELECT SUM(amount_cents)`，确认得到 `NULL`，加上 `COALESCE` 后得到 0；
4. 插入四类差异各若干行，确认净额小于双向绝对额。

## 六、与其他专题的分工

| 专题 | 它回答什么 | 本册回答什么 |
| --- | --- | --- |
| [请求幂等键](../../IdempotencyStateMachine/IdempotencyKey/index.md) | 请求级重试 | 渠道级重投与业务级唯一键 |
| [账务与对账](../../Ledger/Reconciliation/index.md) | 总账逐笔对平 | 停车四类差异与净额陷阱 |
| [订阅计费对账](../../SubscriptionBilling/Overview/index.md) | 周期账单的对账 | 按次停车的清算日归属 |

## 七、本页判据族

本页判据族 `PKY-A` ~ `PKY-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `PKY-A` | 渠道流水号唯一 | 重复 `gateway_txn` 被拒 | 唯一键 |
| `PKY-B` | 一停单只结清一次 | `ux_paid_session` 生效 | 唯一键 |
| `PKY-C` | 已支付金额冻结 | `E_FEE_FROZEN` 触发器生效 | 触发器 |
| `PKY-D` | 终态不回退 | `E_STATE_FROZEN` 触发器生效 | 触发器 |
| `PKY-E` | 退款追加负数行 | 原支付行保留且两行和为 0 | 退款逻辑 |
| `PKY-F` | 对账报四形状 | 查询按 `shape` 分组输出 4 行 | 对账查询 |
| `PKY-G` | 空集用 `COALESCE` | 空表查询返回 0 而非 `NULL` | 对账 SQL |
| `PKY-H` | 净额与双向绝对同时报 | 两个数都出现在日报 | 报表 |

## 参考资料

- SQLite 官方文档：`UNIQUE` 约束与 `NULL` 语义（https://www.sqlite.org/lang_createindex.html）
- PostgreSQL 官方文档：`SUM()` 对空集返回 NULL（https://www.postgresql.org/docs/current/functions-aggregate.html）
- 本站 [账务与对账](../../Ledger/Reconciliation/index.md)
