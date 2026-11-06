# 结算：三条通道与抵扣券负债

结算是回收链上唯一「钱真的出去了」的一段。它的难点不在支付，在**三条通道的对账口径完全不同**：现金看钱箱，转账看流水，抵扣券看核销。

![三本账的漏斗](../assets/rc-settle.svg)

::: tip 一句话理解
结算金额不是「报价打个折」，而是**报价单的有效期内、按质检实测档位重算的那个数**。这句话听起来是废话，但实测里 67.0% 的机器都会被下调——如果结算直接写 `quote.amount`，你就在按一个用户自己报的档位付款。
:::

## 一、三条通道

| 通道 | 占比 | 到账时点 | 对账凭据 | 失败形态 |
| --- | --- | --- | --- | --- |
| 现金 `CASH` | 46.6% | 即时 | 钱箱 + 班结单 | 长短款、假币、找零错 |
| 转账 `TRANSFER` | 31.5% | T+0 ~ T+1 | 银行流水（附言 = 结算单号） | 户名不符、退票、附言丢失 |
| 抵扣券 `COUPON` | 21.9% | 即时（负债） | 券码 + 核销记录 | 重复核销、过期、跨店不可用 |

三条通道的对账周期也不同：现金**每班结**，转账**每日对**，券**按月盘**。把三者塞进一张日报，必然有一项永远对不上。

::: warning 附言是转账通道的唯一线索
「结算单号」必须写进银行附言。没有附言时，一笔 2,100 元的入账可能对应 3 张结算单（金额相同的概率不低，因为报价都取整到 10 元）。这时只能靠「日期 ± 3 天 + 金额」模糊匹配，实测这类匹配的歧义率会到 10% 以上。
:::

## 二、结算的两条硬约束

```sql
CREATE TABLE settlement(
  settle_no  INTEGER PRIMARY KEY,
  sn         TEXT NOT NULL REFERENCES device(sn),
  quote_no   INTEGER NOT NULL REFERENCES quote(quote_no),
  amount     INTEGER NOT NULL CHECK (amount >= 0),
  pay_channel TEXT NOT NULL CHECK (pay_channel IN ('CASH','TRANSFER','COUPON')),
  paid_at    TEXT NOT NULL,
  UNIQUE (sn)                              -- ① 一台设备只能结算一次
);

CREATE TRIGGER trg_settle_ceiling BEFORE INSERT ON settlement
BEGIN
  SELECT CASE
    WHEN NEW.amount > COALESCE((SELECT amount FROM quote
        WHERE quote_no = NEW.quote_no AND sn = NEW.sn AND state = 'OPEN'), -1)
    THEN RAISE(ABORT, 'SETTLE_OVER_QUOTE')  -- ② 结算不得超过有效报价
  END;
END;
```

这两条约束分别挡住两类事故：

| 约束 | 挡住什么 | 不挡的后果 |
| --- | --- | --- |
| `UNIQUE(sn)` | 同一台机器被两个门店各结算一次 | 一台机器付两次钱，且两次都「合法」 |
| `trg_settle_ceiling` | 结算时手滑多打一个 0，或按过期的旧报价付 | 无法追回，只能走「不当得利」流程 |

::: danger 触发器里那个 `COALESCE(..., -1)` 不能省
`SELECT ... FROM quote WHERE ... state='OPEN'` 在「报价已过期」时返回 **NULL**，而 `amount > NULL` 在 SQL 里是 `UNKNOWN`——`CASE WHEN UNKNOWN` 不会触发 `RAISE`，触发器**静默放过**。这就是这一类约束最常见的失效方式：写法看起来对，测试用「有效报价」也能过，只有过期报价真正走到时才漏。

正确写法是给它一个哨兵值（`-1`），让「空集」变成「比任何金额都小」，从而必然触发。这条坑在[实战](Practice/index.md)里有一条专门的负向用例。
:::

## 三、三本账的漏斗

| 层 | 金额 | 相对上一层 | 差额构成 |
| --- | --- | --- | --- |
| 线上报价 | 8,993,950 | — | — |
| 到店结算 | 8,192,813 | **91.09%** | 扣减 802,137（含拒收不计部分） |
| 上架价 | 11,614,560 | 141.8% | 翻新 708,298 + 毛利 2,714,347（未售口径 23.36%） |

「结算率 91.09%」这个数有三个候选分母，写报表时必须写明用的是哪个：

| 口径 | 公式 | 数值 | 什么时候用 |
| --- | --- | --- | --- |
| 金额口径 | 结算额 ÷ 报价额 | 91.09% | 看**价格**被削了多少 |
| 单量口径 | 结算单数 ÷ 报价单数 | 96.9% | 看**转化**掉了多少 |
| 到店口径 | 结算单数 ÷ 到店台数 | 100% | 看**到店后**的成交质量 |

::: tip 三个数一起看才有意义
金额口径 91.09% 而单量口径 96.9%，说明「被拒收的单很少，但被拒收的都是大额单」——这才是真正需要追的问题（大额单被拒收，通常是报价时对高端机型的扣减估得太乐观）。
:::

## 四、抵扣券：不是优惠，是负债

以旧换新场景下，用户拿到的不是现金，是一张券。这笔钱在会计上**已经付出去了**（旧机已经收了），但它还没变成收入。

| 指标 | 实测值 |
| --- | --- |
| 以旧换新台数 | 1,317 台（21.9%） |
| 券面额合计 | 1,804,643 元 |
| 7 天有效期核销率 | 71.4% → 过期 516,128 元 |
| 30 天有效期核销率 | 84.2% → 过期 285,134 元 |
| 90 天有效期核销率 | 88.9% → 过期 200,315 元 |
| 永久有效 | 200,315 元永远挂账 |

::: danger 券的三种「假收入」
1. **把券当收入**：券面额计入了当期销售，但用户没买东西，这笔收入是虚的。
2. **把过期当利润**：过期的券确实不用兑付，但它对应的是「用户被得罪了一次」，下一次他不会再来。把过期计入利润，会让运营误以为短有效期是好事。
3. **不设有效期**：200,315 元永久挂账，五年后仍然是一笔说不清的负债。
:::

正确的处理是**负债科目 + 到期核销**：

```sql
CREATE TABLE coupon(
  coupon_no  TEXT PRIMARY KEY,
  sn         TEXT NOT NULL REFERENCES device(sn),
  face_value INTEGER NOT NULL CHECK (face_value > 0),
  used_on    TEXT,                        -- 订单号，NULL 表示未用
  expires_at TEXT NOT NULL
);

CREATE TRIGGER trg_coupon_face BEFORE UPDATE OF used_on ON coupon
BEGIN
  SELECT CASE
    WHEN OLD.used_on IS NOT NULL
    THEN RAISE(ABORT, 'COUPON_REUSE')     -- 已核销的券不能再核销
  END;
END;
```

注意触发器判的是 **`OLD.used_on IS NOT NULL`**，不是 `NEW.used_on = OLD.used_on`。后者只能挡住「改成同一个值」，挡不住「改成另一个订单号」——这是本项目实测踩出来的（第一版就写错了，`N10` 断言直接失败）。

## 五、拒收：报价承诺唯一的刹车

拒收率 **6.4%**（约 384 台）。这个数字有两个用途：

1. **它是报价准确度的反向指标**。拒收率突然上升，说明报价阶段的扣减估得太松。
2. **它是承诺成本的度量**。每次拒收，公司付出的是「一次上门/一次物流 + 一次用户失望」。

拒收必须落库，且必须记录**原因码**：

| 原因码 | 含义 | 占比（经验值） |
| --- | --- | --- |
| `PRICE_DROP` | 降档后价格不接受 | 62% |
| `LOCKED` | 有激活锁，无法回收 | 18% |
| `DATA` | 用户不愿交出数据/不愿擦除 | 11% |
| `OTHER` | 其他 | 9% |

`LOCKED` 占 18% 这一项值得单独说：它意味着**报价阶段没查锁，白白付出了一次上门成本**。见[擦除与合规](DataWipe/index.md)的四道闸门。

## 六、凭证链：结算单要能自证

一张结算单至少要能回答四个问题：

| 问题 | 字段 |
| --- | --- |
| 付给谁 | `device.sn` → 用户信息（脱敏存储） |
| 付多少 | `amount` |
| 凭什么 | `quote_no` + `inspection.insp_no` |
| 什么时候 | `paid_at` |

四者缺一，这张单在审计时就不成立。特别是「凭什么」——只有 `quote_no` 没有 `insp_no`，等于「按报价付的，没质检」。

::: warning 发票与税务不在本页展开
自然人向企业出售二手物品的票据处理（含资源回收领域的反向开票安排）属于税务口径问题，各地执行细节不同。本页只保证**业务凭证链完整**（报价单 → 质检单 → 结算单 → 上架单），税务处理请以主管税务机关口径为准，不要用本页的字段设计去替代税务判断。
:::

## 七、本页判据族（`RCT-A` ~ `RCT-H`）

| 编号 | 判据 | 判定方式 |
| --- | --- | --- |
| `RCT-A` | 一台设备只有一条结算记录 | `UNIQUE(sn)`；重复插入报错 |
| `RCT-B` | 结算额不超过报价单金额 | 触发器 `SETTLE_OVER_QUOTE` |
| `RCT-C` | 结算单必引用有效报价单 | `quote.state IN ('OPEN','USED')` 且 `sn` 一致 |
| `RCT-D` | 结算单必引用质检单（拒收除外） | `settlement` 关联 `inspection` 非空 |
| `RCT-E` | 三条通道金额之和等于结算总额 | 日报三列相加与总额差为 0 |
| `RCT-F` | 券只能核销一次 | 触发器 `COUPON_REUSE` |
| `RCT-G` | 过期券在到期日次日批量核销为「失效」 | 每日任务，`used_on IS NULL AND expires_at < today` |
| `RCT-H` | 拒收单必带原因码 | `state='RETURNED'` 的行 `reason_code` 非空 |

## 八、验证方式

```shell
cd /tmp && python3 rc_practice.py 2>&1 | grep -E "C2|C6|N1|N2|N10"
```

预期：

```text
PASS C2 成本 = 结算 + 翻新
PASS C6 有 sale 行的设备 state 必为 SOLD
PASS N1 结算超报价  <- IntegrityError: SETTLE_OVER_QUOTE
PASS N2 同一台重复结算  <- IntegrityError: UNIQUE constraint failed: settlement.sn
PASS N10 抵扣券重复核销  <- IntegrityError: COUPON_REUSE
```

三条负向断言覆盖本页最关键的三个约束。如果 `N1` 变成 `FAIL`，先检查触发器里有没有 `COALESCE(..., -1)`。

## 参考资料

- 《中华人民共和国个人信息保护法》第 47 条——交易完成后个人信息的删除义务，与结算单的留存期直接相关。
- 中国人民银行《现金管理暂行条例》相关规定——大额现金交易的登记要求（现金通道占比高时必看）。
- 财政部《企业会计准则第 14 号——收入》关于「合同负债」的定义——抵扣券作为负债的会计依据。
