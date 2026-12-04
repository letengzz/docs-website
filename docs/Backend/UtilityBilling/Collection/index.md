# 收费：预缴抵扣与销账顺序

钱收进来只是开始，**这笔钱先还哪一期**决定了后续滞纳金、账龄和催缴名单。这页写清顺序如何落进 `payment.alloc`，以及为什么总额相同、结果不同。

## 一、部分缴费：两种顺序，两种结果

一户欠 3 期账单（本金 + 滞纳金）：

| 期次 | 本金 | 滞纳金 | 合计 |
| --- | --- | --- | --- |
| 第 1 期 | 100.00 | 5.00 | 105.00 |
| 第 2 期 | 120.00 | 3.00 | 123.00 |
| 第 3 期 | 90.00 | 1.00 | 91.00 |

应还合计 `319.00` 元，实缴 `300.00` 元。

- **顺序 A（先老账）**：第 1 期销 105.00、第 2 期销 123.00、第 3 期销 72.00；
- **顺序 B（先新账）**：第 3 期销 91.00、第 2 期销 123.00、第 1 期销 86.00。

两者都收了 300 元，但顺序 A 留下第 3 期未结清（`19.00` 元），顺序 B 留下第 1 期未结清（`19.00` 元）——**第 1 期更老，滞纳金日数更长**，同样欠 19 元，顺序 B 后续成本更高。

![销账顺序：部分缴费先还哪一期](../assets/ub-settle.svg)

## 二、销账算法

```python [settle.py]
def settle(bills, amount):
    """bills: [(bill_id, principal, late_fee), ...] 按到期日升序"""
    remain = amount; alloc = []
    for bid, principal, fee in bills:   # 先老账
        if remain <= 0: break
        need = principal + fee
        use = min(remain, need)
        remain -= use
        alloc.append((bid, round(use, 2)))
    return alloc, remain

bills = [(1, 100.0, 5.0), (2, 120.0, 3.0), (3, 90.0, 1.0)]
alloc, remain = settle(bills, 300.0)
# [(1, 105.0), (2, 123.0), (3, 72.0)], 0.0
```

::: danger 收费的三个坑
1. **销账顺序不落库**：只记 `payment.amount`，不记分配到哪几期。正确：`payment.alloc` 存 `(bill_id, 金额)` 列表。
2. **先还新账**：账龄越老滞纳金越多，先还新账让老账继续滚。正确：按 `due_on` 升序先还老账。
3. **预缴当实收**：预缴是负债，不是收入。正确：预缴进单独科目，实际出账时才冲抵。
:::

## 三、payment 表结构

```sql [collection.sql]
CREATE TABLE payment(
  pay_id TEXT PRIMARY KEY, hid INTEGER NOT NULL,
  amount REAL NOT NULL, paid_at TEXT NOT NULL,
  alloc TEXT NOT NULL     -- [(bill_id, amount), ...] JSON
);
-- 一期账单被哪几笔钱冲抵
SELECT bill_id, sum(amount) FROM json_each(alloc) GROUP BY bill_id;
-- 账龄：未结清账单按到期日排序
SELECT bill_id, julianday('now') - julianday(due_on) AS age
FROM bill WHERE state='DUE' ORDER BY due_on;
```

## 四、本页判据族

本页判据族 `UBS-A` ~ `UBS-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `UBS-A` | 三期本金与滞纳金齐全 | 表格三行 | 顺序节 |
| `UBS-B` | 应还 319.00 / 实缴 300.00 | 两个数 | 顺序节 |
| `UBS-C` | 两种顺序分配列表 | A/B 两组三元组 | 顺序节 |
| `UBS-D` | 未结清期次不同 | A 留第 3 期，B 留第 1 期 | 顺序节 |
| `UBS-E` | 销账算法可运行 | `settle.py` 输出 | 算法节 |
| `UBS-F` | 分配落库 | `payment.alloc` 列 | 表结构 |
| `UBS-G` | 账龄按到期日算 | SQL 用 `julianday` | 表结构 |
| `UBS-H` | 预缴与实收分科目 | 易错点第 3 条 | 易错节 |

## 五、验证方式

1. 运行 `settle.py`，确认输出 `[(1,105.0),(2,123.0),(3,72.0)]`；
2. 交换账单顺序再跑，确认未结清期次从第 3 期变成第 1 期；
3. 查 `payment.alloc`，确认每笔缴费都能反查到具体账单。

## 参考资料

- 《供电营业规则》，电费违约金与账单销账顺序。
- SQLite 3.50.4 文档：`json_each` 表值函数。
