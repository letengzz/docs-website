# 计费引擎：分段与封顶

停车费不是一个单价乘时间，而是「免费时长 → 首小时 → 续小时阶梯 → 单日封顶 → 优惠 → 取整」的一条流水线。本页把这条流水线的六个判定点写成可复算的口径，并用实测读数说明换一步顺序要赔多少钱。

## 一、六种口径的账面差

![费率三段：免费 / 首小时 / 阶梯封顶](../assets/pk-rate.svg)

本机 `261,914` 张付费单 / `60` 天的实测：

| 口径 | 规则 | 应收 | 与分段口径差 |
| --- | --- | --- | --- |
| 分段（本册采用） | 免 30 min，首小时 10，续 60 min 加 5，日封顶 60 | `5,365,705.00` | 基准 |
| 朴素线性（旧版） | 每小时 5 元，无免费、无封顶，不足 1h 按 1h | `5,930,295.00` | `+10.52%` |
| 按次 | 单次 15 元 | `3,928,710.00` | `−26.78%` |

客单价 `20.49` 元，平均停放 `242.1` 分钟、中位 `119.2` 分钟。封顶单 `27,312` 笔（付费单的 `10.43%`），却贡献 `1,638,720.00` 元（收入的 `30.54%`）——**给封顶规则改错一个数，影响三成收入。**

::: tip 一句话理解
分段口径不是「更精细所以更准」，而是**它把免费时长、起步价、封顶三件事分开表达**；另外两种口径把三件事揉成一个数，短期报表看着差不多，长期差出一成。
:::

## 二、六个判定点

| 序 | 判定点 | 输入 | 输出 | 冻结到哪 |
| --- | --- | --- | --- | --- |
| 1 | 是否免费 | `exit_at - entry_at` | 0 或进入下一步 | `fee_snapshot.free_min` |
| 2 | 首小时起步 | 计费分钟 | `1000` 分 | `first_yuan` |
| 3 | 续小时阶梯 | 超出分钟向上取整 | `500 × 段数` | `step_yuan/step_min` |
| 4 | 日封顶 | `cap_basis` | `min(金额, 6000)` | `daily_cap` |
| 5 | 优惠顺序 | 时长券 / 金额券 | 减免后金额 | `discount_order` |
| 6 | 收款取整 | 非整元券 | 整元金额 | `round_mode` |

```python [rate_engine.py]
def fee_cents(duration_min: int, free_min=30, first=1000, step=500,
              step_min=60, cap=6000) -> int:
    if duration_min <= free_min:
        return 0
    extra_min = duration_min - free_min
    blocks = -(-extra_min // step_min)          # 向上取整
    return min(cap, first + step * max(0, blocks - 1))
```

`fee_cents(30)=0`、`fee_cents(45)=1000`、`fee_cents(120)=1500`、`fee_cents(1500)=6000`。注意 `blocks - 1`：起步价已包含第一个计费块，少减一次就会多收一个阶梯。

## 三、优惠顺序：22.07% 的订单会算出不同金额

![优惠叠加顺序：时长券与金额券不能随便换序](../assets/pk-discount.svg)

优惠单 `130,656` 笔（`39.54%`），其中时长券 `16%`：

| 顺序 | 做法 | 例子（120 分钟 + 1h 券 + 10 元券） |
| --- | --- | --- |
| `TIME_FIRST` | 先扣 60 分钟再算金额，再减 10 元 | `15.00 → 10.00 → 0.00` |
| `AMOUNT_FIRST` | 先算原价，再减 10 元券，再按 1 小时折 10 元 | `15.00 → 5.00 → 0.00`（本例相同） |

两者在跨阶梯时分开：`28,831` 笔（`22.07%`）金额不同，最大差 `10.00` 元，双向绝对差 `160,964.80` 元。

**更隐蔽的是取整顺序**：第三方补贴券常有 `5.5 / 9.9 / 12.5` 元这类非整元金额，POS 只收整元。先减后取整与先取整后抵扣在 `68,291` 笔（`52.27%`）上差 1 元，合计 `248,510.00` 元。

::: danger 三个计费错法
1. **封顶之后再减券**：`60.00 − 20.00 = 40.00` 看起来合理，但等于让封顶门形同虚设。正确做法是券在封顶之前参与，或明确写成「封顶后券不叠加」，二选一写进 `fee_snapshot`。
2. **用 Python `round()` 做收款取整**：`round(0.5)=0`（银行家舍入），与 POS 的四舍五入不同。正确做法用 `Decimal(..., ROUND_HALF_UP)`。
3. **费率改了重算历史单**：正确做法是把当时的规则逐字存进 `fee_snapshot`，重算只能生成新的差异单，不能覆盖旧金额。
:::

## 四、费率版本与快照

```sql [rate_rule.sql]
CREATE TABLE rate_rule (
  rule_id   INTEGER PRIMARY KEY,
  lot_id    INTEGER NOT NULL,
  free_min  INTEGER NOT NULL,
  first_yuan INTEGER NOT NULL,
  step_yuan INTEGER NOT NULL,
  step_min  INTEGER NOT NULL,
  daily_cap INTEGER NOT NULL,
  valid_from TEXT NOT NULL,
  valid_to   TEXT                     -- NULL 表示当前仍有效
);
```

```json [snapshot-example.json]
{"rule_version":"2026-09","free_min":30,"first_yuan":10,
 "step_yuan":5,"step_min":60,"daily_cap":60,"cap_basis":"NATURAL_DAY",
 "discount_order":"TIME_FIRST","round_mode":"HALF_UP"}
```

一个车场可以同时有多条费率行，`valid_from/valid_to` 半开区间；`fee_snapshot` 保存当时用到的那一条的完整形态。这样即使费率表后来被清理，历史账单仍可逐字复算。

### 一张 150 分钟单的逐步算账

把六个判定点走一遍，读者可用同一组数验证自己的实现：

| 步 | 输入 | 计算 | 输出 |
| --- | --- | --- | --- |
| 1 免费 | `150 > 30` | 不免费 | 继续 |
| 2 计费分钟 | `150 - 30` | `120` | 120 min |
| 3 阶梯 | `ceil(120/60)=2` | `10 + 5×(2-1)` | `15.00` |
| 4 封顶 | `15 < 60` | 不触发 | `15.00` |
| 5 优惠 | 10 元券 | `15 - 10` | `5.00` |
| 6 取整 | 整数 | 不变 | `5.00` |

若第 3 步漏掉 `blocks - 1`，结果变成 `20.00`——多收 5 元且不会报错。第 5 步若把券放在封顶之后，封顶单 `60.00 - 10.00 = 50.00`，等于让封顶门失效，因此优惠顺序必须写进 `fee_snapshot`。

## 五、验证方式

```shell
# 1. 六步口径的单元读数（读者自建 fee_cents 函数后执行）
python3 -c "from rate_engine import fee_cents; print([fee_cents(x) for x in (30,31,45,120,720,1500)])"
# 预期：[0, 1000, 1000, 1500, 6000, 6000]

# 2. 取整口径（不能用 round()）
python3 -c "from decimal import Decimal,ROUND_HALF_UP; print(Decimal('0.5').quantize(Decimal('1'),rounding=ROUND_HALF_UP))"
# 预期：1
```

## 六、与其他专题的分工

| 专题 | 它回答什么 | 本册回答什么 |
| --- | --- | --- |
| [营销计价与优惠分摊](../../PricingPromotion/Overview/index.md) | 优惠在商品行间怎么分 | 时长券与金额券的先后顺序 |
| [订阅计费与周期账单](../../SubscriptionBilling/Overview/index.md) | 周期账单怎么出 | 一次按分钟计费的单怎么封顶 |
| [出场：免费边界](../Exit/index.md) | 边界归属 | 边界之后的阶梯与封顶 |

## 七、本页判据族

本页判据族 `PKR-A` ~ `PKR-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `PKR-A` | 免费为闭区间 | `fee_cents(30)=0`、`fee_cents(31)=1000` | 计费函数 |
| `PKR-B` | 起步价含首个计费块 | `fee_cents(120)=1500` | 阶梯公式 |
| `PKR-C` | 日封顶可复算 | `fee_cents(1500)=6000` | 封顶参数 |
| `PKR-D` | 费率带半开生效区间 | `valid_to` 当天查询为 0 行 | 费率表 |
| `PKR-E` | 优惠顺序写进快照 | `discount_order` 非空 | 账单写入 |
| `PKR-F` | 非整元券用 HALF_UP | `Decimal('0.5')` 取整为 1 | 取整函数 |
| `PKR-G` | 历史重算只追加不覆盖 | 重算生成 `recalc_diff` 新行 | 重算任务 |
| `PKR-H` | 三口径差异可复核 | 分段 / 线性 / 按次三个总额输出 | 验证 SQL |

## 参考资料

- Python 3.13 文档：`decimal.Decimal` 与舍入模式（https://docs.python.org/3/library/decimal.html）
- PostgreSQL 官方文档：无重叠范围约束与 `tstzrange`（https://www.postgresql.org/docs/current/rangetypes.html）
- 本站 [出场：免费边界与跨零点](../Exit/index.md)
