# 轨迹归一：词汇、乱序与重复

承运商给你的不是「状态」，是**它自己语言里的一句话**。UPS 的 `X` 是异常、某家国内快递的 `REJECT` 是拒收、聚合平台的 `exception` 同时覆盖「退回」「破损」「丢件」三种完全不同的处置——而你的客服只会问一句：**这单到底还能不能到**。

这一页讲三件事：**怎么把三套词汇压成一个内部态**、**为什么必须按事件时间而不是到达顺序**、以及**重复推送与迟到事件该怎么处理才不丢信息**。

![轨迹归一：三套词汇、一次排序、一把锁](../assets/sc-tracking.svg)

本页判据族 `LGT-A` ~ `LGT-H`，共 8 条。定义表在第七节。

## 一、三套词汇的规模差

先看三家的公开词表（数量级用于说明问题，不代表完整覆盖）：

| 来源 | 词表规模 | 形态 | 典型成员 |
| --- | --- | --- | --- |
| UPS Track | 6 个 status-type + 2 字符 status-code | 类型码 + 明细码 | `M`/`MV`（manifest）、`X`（exception）、`I`（in-progress）、`U`（update）、`D`（delivery） |
| 国内快递节点码 | 约 9 个 | 全大写英文缩写 | `ACCEPT`、`GOT`、`TRANSIT`、`ARRIVAL`、`DELIVERING`、`SIGN`、`FAIL`、`REJECT`、`RETURN` |
| 聚合平台归一态 | 约 9 个 | 小写单词 | `inforeceived`、`transit`、`pickup`、`undelivered`、`delivered`、`exception`、`expired`、`notfound`、`pending` |

三家合计 **24 个原始词**，而你真正需要的内部态大约只有 **7 个**：

| 内部态 | 含义 | 客户可读的文案 | 是不是终态 |
| --- | --- | --- | --- |
| `CREATED` | 已取号，承运商尚未揽收 | 商家已打单，等待揽收 | 否 |
| `PICKED_UP` | 已揽收 | 包裹已揽收 | 否 |
| `IN_TRANSIT` | 运输中（含到站、离站、中转） | 运输中 | 否 |
| `OUT_FOR_DELIVERY` | 派送中 | 正在派送 | 否 |
| `DELIVERED` | 已签收 | 已签收 | **是** |
| `EXCEPTION` | 异常（可恢复 / 不可恢复见[异常件](../ExceptionPromise/index.md)） | 包裹异常，我们正在处理 | 视子类 |
| `RETURNED` | 已退回 / 退回中 | 包裹退回中 | **是** |

::: danger 注意
1. **不要把「归一态」直接当内部态用**。聚合平台的 `exception` 同时包含「天气延误」与「包裹丢失」，两者对客户的话术、赔付、补发决策完全不同。归一态是**输入**，你的内部态是**决策结果**。
2. **不要让 `U`（update）变成一个状态**。UPS 的 `U` 表示「预计送达时间被更新」，它不改变包裹位置。把它映射成 `IN_TRANSIT` 会覆盖掉「派送中」，客户看到状态倒退。
3. **不要给 `notfound` 建业务状态**。它表示「暂时查不到」，通常是运单号刚生成还没入网，或渠道字段填错。它应该**留在查询层重试**，而不是写进轨迹表。
:::

## 二、乱序：为什么必须按事件时间

轨迹事件有两个时间：**事件发生时间**（`event_time`，承运商说的）与**到达你系统的时间**（`received_at`，你的）。推送通道不保证顺序，二者也不能互相推导。

本机读数（5,000 票，每票 5~9 个事件，到达延迟 0~90 分钟抖动）：

```text
「按到达顺序取最后一条」与「按 event_time 取最后一条」不一致：80 / 5,000 = 1.60%
```

1.60% 听起来很小，但它的方向是**单向的**：错的那部分几乎全是「签收之后又收到一条更早的运输中事件」，于是客户看到「已签收」变回「运输中」。

```sql
-- 正确做法：当前状态 = 按 event_time 排序后的最后一条（同时间用 seq 兜底）
select distinct on (waybill_no)
       waybill_no, event_code, event_time, received_at
from shipment_tracking
where waybill_no = 'SF8888888888888'
order by waybill_no, event_time desc, seq desc
limit 1;
```

::: tip 为什么还要 `seq`
同一秒内可能有多条事件（到站 + 离站），`event_time` 精度只到秒。承运商若提供**事件序号**，用它做第二排序键；没有序号时用 `received_at` 兜底，并在文档里注明「同秒事件可能抖动」。
:::

## 三、重复：去重键必须是「业务唯一」

重复推送是常态，不是异常。本机读数（5,000 票，每票被重复推送 1~3 次）：

```text
去重前事件总数 42,518，去重后 32,501，虚增 30.82%
```

去重键有三种候选，选错会让去重失效或误删：

| 键 | 能否用 | 后果 |
| --- | --- | --- |
| 「状态 + 时间」 | ⚠️ | 同一秒两条不同地点的事件会被误删 |
| 消息 ID（承运商提供） | ✅ | 最可靠，但部分承运商不提供 |
| `运单号 + 事件码 + event_time + 地点码` | ✅ | 兜底方案，冲突概率极低 |

```sql
-- 去重靠唯一约束，不靠应用层「先查后插」
create table shipment_tracking (
  id          bigserial primary key,
  waybill_no  text        not null,
  event_code  text        not null,
  event_time  timestamptz not null,
  location    text,
  seq         integer     not null default 0,
  raw_payload jsonb       not null,
  received_at timestamptz not null default now(),
  constraint uq_event unique (waybill_no, event_code, event_time, coalesce(location, ''))
);
```

用唯一约束而不是「先 `select` 再 `insert`」，原因和[幂等](../../IdempotencyStateMachine/IdempotencyKey/index.md)那一课相同：**并发下先查后改必然漏**。

## 四、终态锁：签收之后不许回退

「终态锁」是一条**写侧规则**，不是读侧过滤：

| 现状 | 新来事件 | 允许写入？ | 处理 |
| --- | --- | --- | --- |
| `DELIVERED` | 任何 `IN_TRANSIT` | ❌ | 写轨迹表（保留事实），**不改当前状态** |
| `DELIVERED` | `RETURNED` | ✅ | 签收后拒收退回是真实路径，需人工确认后升格 |
| `RETURNED` | `DELIVERED` | ⚠️ | 允许但打标 `conflict`，进复核队列 |
| `EXCEPTION` | `DELIVERED` | ✅ | 异常恢复后正常签收，正常路径 |
| `CREATED` | `DELIVERED` | ✅ | 揽收扫描丢失的票，跳过中间态直接签收 |

::: danger 一个反直觉的规则
**「保留事实」与「改变状态」是两件事**。终态锁锁的是 `shipment.status`，不是 `shipment_tracking` 表——晚到的运输中事件**必须入库**（它是真实发生过的），只是不许它改写当前状态。把晚到事件丢掉，你就永远无法解释「为什么客户说包裹在他家附近转过一圈」。
:::

## 五、时区：承运商给的常常是本地时间

事件时间有三种常见形态，混用会让排序彻底失效：

| 形态 | 例子 | 处理 |
| --- | --- | --- |
| 带时区（ISO 8601 offset） | `2026-10-26T18:30:00+08:00` | 直接转 UTC 存 |
| 本地时间无时区 | `2026-10-26 18:30:00` | 按**承运商网点所在时区**解释，不是你的服务器时区 |
| 日期 + 时间字符串 | `2026/10/26 18:30` | 先规范化格式，再按上一行处理 |

```python
from datetime import datetime
from zoneinfo import ZoneInfo

# 承运商给的本地时间 + 网点所在时区 → UTC
local = datetime(2026, 10, 26, 18, 30)
utc = local.replace(tzinfo=ZoneInfo("Asia/Shanghai")).astimezone(ZoneInfo("UTC"))
print(utc.isoformat())      # 2026-10-26T10:30:00+00:00
```

预期输出：`2026-10-26T10:30:00+00:00`。**数据库里一律存 `timestamptz`**，展示层再按客户时区渲染——跨境的票在这一步最容易出现「签收时间早于发货时间」。

## 六、拉取兜底：订阅不留历史

推送通道有两个结构性缺陷：**会丢**（你重启、网关超时、对方限流）与**不留历史**。UPS 的 Track Alert 文档写得很明确：订阅**不保留历史**，需要历史就用 Track API 查。

所以轨迹系统必须是**双通道**：

| 通道 | 作用 | 触发条件 |
| --- | --- | --- |
| 推送（webhook） | 实时性 | 正常路径 |
| 拉取（poll/query） | 正确性兜底 | ① 超过 N 小时无事件 ② 推送连续失败 ③ 每日全量对账 |

拉取的频率要**按剩余时效**分层，而不是一律每分钟：临近承诺日的票密查，已签收的票不查。

::: warning 拉取也要幂等
拉取会把「已经知道的事件」再拿一遍，写入时仍走同一张表的唯一约束（第三节）。**不要因为「这是拉取来的」就跳过约束**——那会让重推与拉取互相污染。
:::

## 七、本页判据

| 判据 | 看什么现象 | 判成什么 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `LGT-A` | 原始词表与内部态之间有显式映射表（一码一行） | 词汇可控 | 建 `carrier_event_map(carrier, raw_code, internal_state, severity)` |
| `LGT-B` | 当前状态由 `event_time` 决定，不由到达顺序决定 | 终态稳定 | 改为 `order by event_time desc, seq desc` |
| `LGT-C` | 去重靠 `(waybill, code, time, location)` 唯一约束 | 不虚增 | 加唯一索引，写侧 `on conflict do nothing` |
| `LGT-D` | 终态锁只锁状态，不丢晚到事件 | 事实完整 | 拆「写入」与「改状态」两个动作 |
| `LGT-E` | 所有时间以 `timestamptz` 存储，来源时区显式 | 可排序 | 落 `source_tz` 字段，禁止存裸字符串 |
| `LGT-F` | 存在拉取兜底通道，且有触发阈值 | 不依赖推送 | 加轮询任务 + 「N 小时无事件」告警 |
| `LGT-G` | 归一态与内部态分离，`exception` 有子类 | 可决策 | 见[异常件](../ExceptionPromise/index.md) |
| `LGT-H` | 同秒事件有第二排序键（`seq` 或 `received_at`） | 顺序确定 | 补 `seq` 字段，文档写明兜底规则 |

## 八、验证方式

`LGT-C`（去重）与 `LGT-D`（终态锁）都能用 SQL 直接验。

```sql
-- 1) 重复事件体检：同一票同一事件出现多次即为去重失效
select waybill_no, event_code, event_time, count(*) as c
from shipment_tracking
group by 1, 2, 3
having count(*) > 1
order by c desc
limit 10;
```

预期输出：**空集**。若非空，说明唯一约束没建或写侧用了「先查后插」。

```sql
-- 2) 终态回退体检：当前状态为 DELIVERED，但存在更晚的非签收事件
select s.waybill_no, s.status, max(t.event_time) as last_event
from shipment s
join shipment_tracking t on t.waybill_no = s.waybill_no
where s.status = 'DELIVERED'
  and t.event_code <> 'SIGN'
group by 1, 2
having max(t.event_time) > (select max(event_time) from shipment_tracking t2
                            where t2.waybill_no = s.waybill_no and t2.event_code = 'SIGN')
limit 10;
```

预期输出：正常情况下应为空或极少量（真实「签收后拒收」）。若数量可观，说明状态被晚到事件改写过，`LGT-D` 不通过。

```shell
# 3) 乱序影响面：按两种排序各取末条，统计结论不同的票数
python3 - <<'PY'
import random
random.seed(20261026)
wrong = 0; n = 5000
for _ in range(n):
    k = random.randint(5, 9)
    base = random.randint(0, 86400*3)
    times = sorted(random.sample(range(base, base+86400*4), k))
    codes = ["CREATED","PICKED_UP","IN_TRANSIT","AT_HUB","OUT_FOR_DELIVERY","DELIVERED"][:k]
    ev = list(zip(times, codes))
    arrived = sorted(ev, key=lambda e: e[0] + random.uniform(0, 5400))
    if arrived[-1][1] != sorted(ev)[-1][1]: wrong += 1
print(f"两种排序结论不同：{wrong}/{n} = {wrong/n*100:.2f}%")
PY
```

预期输出：约 `1.6%`（本机 80/5,000）。这个数不是「可以忽略」——按每天 1 万票算，每天约 160 票会出现状态倒退。

## 九、参考资料

- UPS Developer Portal《Track Alert》（status-type `M`/`MV`/`X`/`I`/`U`/`D`、2 字符 status-code、订阅不留历史）：<https://developer.ups.com/api/reference>
- UPS《Quantum View Manage User Guide》（manifest / in transit / out for delivery / exception / delivered 的阶段定义）：<https://wwwapps.ups.com/media/en/gb/Quantum_View_User_Guide.pdf>
- 快递 100 开放平台（订阅推送与实时查询两种形态、地图轨迹推送）：<https://api.kuaidi100.com/>
- IANA Time Zone Database（承运商本地时间的时区来源）：<https://www.iana.org/time-zones>
- PostgreSQL 文档《Date/Time Types》（`timestamptz` 与 `timestamp` 的区别）：<https://www.postgresql.org/docs/current/datatype-datetime.html>
- PostgreSQL 文档《INSERT ... ON CONFLICT》（去重的标准写法）：<https://www.postgresql.org/docs/current/sql-insert.html>
