# 实战：一票包裹的最小可跑链路

前面六页分别讲了取号、打印、选渠道、轨迹、异常、账单。这一页把它们串成一条**能跑起来、能验证、能重跑**的最小链路：七张表、七步流水、一组负向验收。

目标不是「功能齐全」，而是**每一步都能被一条 SQL 或一条命令证伪**。照着做一遍，你会得到一条从「订单要发货」到「账单可解释」的完整路径，以及一个能自证的验收结论。

![最小可跑链路的七步与七张表](../assets/sc-practice.svg)

本页判据族 `LGP-A` ~ `LGP-H`，共 8 条。定义表在第七节。

::: info 环境与版本（2026-10 口径）
- PostgreSQL **18**（`timestamptz`、部分唯一索引、`on conflict`、`filter` 聚合均需 9.4+）
- Python **3.13**（标准库即可，用于面单点数换算与承诺日计算）
- 承运商用**本地 mock** 代替：一个返回固定 JSON 的 HTTP 服务，不接任何真实开放平台
- 表结构与 SQL 全部可复制执行；本仓库不提供可执行副本（见 [AGENTS.md](../../../../AGENTS.md) 第 9 节）
:::

## 一、七张表

```sql
-- ① 运单（一票一件；一票多件靠 parent_waybill + piece_index）
create table shipment (
  id               bigserial primary key,
  order_id         bigint      not null,
  carrier_code     text        not null,
  product_code     text        not null,
  waybill_no       text        not null,
  parent_waybill   text,
  piece_index      smallint    not null default 1,
  piece_total      smallint    not null default 1,
  status           text        not null default 'CREATED',
  idem_key         text        not null,
  promised_at      timestamptz,
  label_created_at timestamptz not null default now(),
  handed_over_at   timestamptz,
  delivered_at     timestamptz,
  constraint uq_waybill  unique (carrier_code, waybill_no),
  constraint uq_idem     unique (idem_key),
  constraint ck_status   check (status in ('CREATED','PICKED_UP','IN_TRANSIT',
                                           'OUT_FOR_DELIVERY','DELIVERED',
                                           'EXCEPTION','RETURNED'))
);
create unique index uq_active_piece on shipment (order_id, piece_index)
  where status <> 'RETURNED';

-- ② 包裹实测（计费依据 + 争议证据）
create table shipment_parcel (
  id           bigserial primary key,
  waybill_no   text        not null,   -- 逻辑外键：指向 shipment.waybill_no
  real_kg      numeric(8,3) not null check (real_kg > 0),
  length_cm    numeric(6,1) not null check (length_cm > 0),
  width_cm     numeric(6,1) not null check (width_cm > 0),
  height_cm    numeric(6,1) not null check (height_cm > 0),
  measured_at  timestamptz not null default now(),
  device_id    text
);

-- ③ 轨迹事件（唯一约束即去重）
create table shipment_tracking (
  id          bigserial primary key,
  waybill_no  text        not null,
  event_code  text        not null,
  event_time  timestamptz not null,
  location    text,
  seq         integer     not null default 0,
  received_at timestamptz not null default now(),
  constraint uq_event unique (waybill_no, event_code, event_time, coalesce(location,''))
);

-- ④ 异常（A/B/C 三类 + 到期动作）
create table shipment_exception (
  id             bigserial primary key,
  waybill_no     text        not null,
  class          char(1)     not null check (class in ('A','B','C')),
  code           text        not null,
  next_action_at timestamptz not null,
  resolved_at    timestamptz,
  resolution     text
);

-- ⑤ 账单行（四类行项 + 原运单号）
create table invoice_line (
  id            bigserial primary key,
  invoice_no    text        not null,
  waybill_no    text        not null,
  kind          text        not null check (kind in ('FREIGHT','FUEL','SURCHARGE','ADJUST')),
  billed_weight numeric(8,3) not null,
  unit_price    numeric(8,2) not null,
  amount        numeric(10,2) not null,
  adjust_of     text
);

-- ⑥ 产品配置（体积重除数、取整方式）
create table carrier_product (
  carrier_code text not null,
  product_code text not null,
  dim_divisor  numeric(6,1) not null default 6000,
  round_mode   text not null default 'CEIL' check (round_mode in ('CEIL','ROUND')),
  primary key (carrier_code, product_code)
);

-- ⑦ 状态机审计（谁、何时、从什么到什么、为什么）
create table shipment_state_log (
  id          bigserial primary key,
  waybill_no  text        not null,
  from_status text,
  to_status   text        not null,
  reason      text,
  changed_at  timestamptz not null default now()
);
```

七张表的分工：**①③⑥ 是主数据与事实**，**②⑤ 是钱的依据**，**④ 是动作队列**，**⑦ 是追责线**。

## 二、七步流水

### S1 可达与计费重

```sql
-- 计费重 = max(实重, 体积重)，除数与取整来自产品配置
with p as (
  select sp.waybill_no, sp.real_kg,
         (sp.length_cm * sp.width_cm * sp.height_cm) / cp.dim_divisor as vol_kg,
         cp.round_mode
  from shipment_parcel sp
  join shipment s on s.waybill_no = sp.waybill_no
  join carrier_product cp on cp.carrier_code = s.carrier_code
                         and cp.product_code = s.product_code
)
select waybill_no, real_kg, round(vol_kg, 3) as vol_kg,
       case round_mode when 'CEIL' then ceil(greatest(real_kg, vol_kg))
                       else round(greatest(real_kg, vol_kg)) end as chargeable_kg
from p
limit 5;
```

预期输出：`chargeable_kg` ≥ `real_kg`，且 `vol_kg` 大于实重时 `chargeable_kg = ceil(vol_kg)`。

### S2 取号（幂等）

```sql
-- 幂等落库：冲突则返回既有运单号，不新建
insert into shipment (order_id, carrier_code, product_code, waybill_no,
                      piece_index, piece_total, idem_key, promised_at)
values ($1, $2, $3, $4, $5, $6, $7, $8)
on conflict (idem_key) do update
  set waybill_no = shipment.waybill_no        -- 保持原值
returning waybill_no, (xmax = 0) as inserted;
```

预期输出：首次 `inserted = true`；重放 `inserted = false` 且 `waybill_no` 与首次一致。

### S3 面单渲染校验（不打印也能验）

```shell
# 声明的画布必须与纸型一致；必须出现 ^FS 且没有小写命令
grep -qE '\^PW812' label.zpl && grep -qE '\^LL1218' label.zpl && echo "canvas OK"
test -z "$(grep -E '\^[a-z]' label.zpl)" && echo "case OK"
test "$(grep -c '\^FS' label.zpl)" -ge 4 && echo "field OK"
```

预期输出：`canvas OK` / `case OK` / `field OK` 三行齐。

### S4 交接（揽收）

```sql
-- 揽收事件写入后，回填 handed_over_at（只回填一次）
update shipment s
set handed_over_at = t.event_time,
    status = 'PICKED_UP'
from (select waybill_no, min(event_time) as event_time
      from shipment_tracking
      where event_code = 'PICKED_UP'
      group by waybill_no) t
where t.waybill_no = s.waybill_no
  and s.handed_over_at is null;
```

预期输出：`UPDATE n`，`n` 等于「有新揽收事件的票数」；重跑同一句 `n = 0`（幂等）。

### S5 轨迹归一（按事件时间 + 终态锁）

```sql
-- 当前状态 = 按 event_time 排序的最后一条；已 DELIVERED 的不回退
with latest as (
  select distinct on (waybill_no) waybill_no, event_code, event_time
  from shipment_tracking
  order by waybill_no, event_time desc, seq desc
)
update shipment s
set status = case l.event_code
               when 'PICKED_UP'        then 'PICKED_UP'
               when 'IN_TRANSIT'       then 'IN_TRANSIT'
               when 'OUT_FOR_DELIVERY' then 'OUT_FOR_DELIVERY'
               when 'SIGN'             then 'DELIVERED'
               when 'FAIL'             then 'EXCEPTION'
               when 'RETURN'           then 'RETURNED'
               else s.status end,
    delivered_at = case when l.event_code = 'SIGN' then l.event_time else s.delivered_at end
from latest l
where l.waybill_no = s.waybill_no
  and s.status <> 'DELIVERED'
  and s.status <> 'RETURNED';
```

预期输出：已 `DELIVERED` 的票**不会**被旧事件改回（`WHERE` 里的两个不等号是终态锁）。

### S6 异常到期巡检

```sql
-- A 类 48h、B 类 24h、C 类 4h；到期未处理即升级
select waybill_no, class, code, now() - next_action_at as overdue
from shipment_exception
where resolved_at is null and next_action_at < now()
order by next_action_at
limit 50;
```

预期输出：`C` 类应接近 0 行；若 `A` 类最多，说明自愈型异常没有被自动关闭。

### S7 账单核对（三层）

```sql
-- L1 金额层：账单总额 vs 自算应收
select il.waybill_no,
       round(sum(il.amount), 2)                                    as billed,
       round(sum(il.billed_weight * il.unit_price), 2)             as declared,
       round(sum(il.amount) - sum(il.billed_weight * il.unit_price), 2) as diff
from invoice_line il
where il.invoice_no = 'INV-2026-10-001'
group by 1
having abs(sum(il.amount) - sum(il.billed_weight * il.unit_price)) > 1.0
order by 3 desc;
```

预期输出：差异行应当**能被 `D1~D6` 解释**；无法解释的行才是真争议。

## 三、负向验收：三条必须失败的用例

正常路径永远测不到守卫。下面三条**故意要失败**，失败才说明守卫在。

| 用例 | 操作 | 期望结果 | 守的是哪条判据 |
| --- | --- | --- | --- |
| **N1 重复取号** | 同一 `idem_key` 连调 3 次 | 只有 1 个 `waybill_no`，第 2、3 次 `inserted=false` | `LGL-C` |
| **N2 终态回退** | 已 `DELIVERED` 的票写入一条更早的 `IN_TRANSIT` | `status` 仍为 `DELIVERED`，但 `shipment_tracking` 多一行 | `LGT-D` |
| **N3 非法实测值** | 写入 `real_kg = 0` 的包裹记录 | 插入被 `check (real_kg > 0)` 拒绝 | `LGS-B` |

```sql
-- N1：三次重放后仍只有一个运单号
select count(distinct waybill_no) as distinct_waybills, count(*) as rows
from shipment where idem_key = '10086-1';
```

预期输出：`distinct_waybills=1`、`rows=1`。

```sql
-- N2：签收后写入旧事件，状态不变
insert into shipment_tracking (waybill_no, event_code, event_time)
values ('SF8888888888888', 'IN_TRANSIT', now() - interval '2 day')
on conflict do nothing;
select status, delivered_at from shipment where waybill_no = 'SF8888888888888';
```

预期输出：`status = DELIVERED`，`delivered_at` 不变。

```sql
-- N3：非法实测值必须被拒（预期报 check 违反）
insert into shipment_parcel (waybill_no, real_kg, length_cm, width_cm, height_cm)
values ('SF8888888888888', 0, 10, 10, 10);
```

预期输出：`ERROR: new row for relation "shipment_parcel" violates check constraint "shipment_parcel_real_kg_check"`。

## 四、可重跑：整条流水跑两遍，读数必须一致

| 步骤 | 第二遍的期望 | 为什么能一致 |
| --- | --- | --- |
| S1 计费重 | 结果不变（纯计算） | 无副作用 |
| S2 取号 | `inserted=false`，运单号不变 | 幂等键 |
| S4 交接 | `UPDATE 0` | `handed_over_at is null` 守卫 |
| S5 归一 | `UPDATE 0`（已无变化） | 终态锁 + 相同末条 |
| S6 巡检 | 行数减少或不变 | `resolved_at` 过滤 |
| S7 核对 | 完全相同 | 只读 |

::: tip 「可重跑」是这套设计的最大收益
不是因为「怕重复执行」，而是因为**只有可重跑，才能在看不懂的时候直接再跑一遍看读数**。一条重跑就会改数据的流水，排障时没人敢碰。
:::

## 五、验收结论怎么读

跑完 S1~S7 与 N1~N3，你会得到一组读数。**它们的价值不在「全绿」，而在「能解释」**：

| 读数 | 本机参考 | 偏离时说明什么 |
| --- | --- | --- |
| 体积重胜出比例 | 62.39%（20,000 件，除数 6000） | 偏低 → 尺寸缺失；接近 100% → 实重被写成了体积重 |
| 承诺日落在周末的比例 | 0（工作日口径） | ≈29% → 在用自然日 |
| 乱序导致结论不同的比例 | 1.60%（5,000 票） | 偏高 → 推送延迟大或事件时间不准 |
| 重复推送虚增比例 | 30.82%（5,000 票） | 偏低 → 可能推送本来就没发全 |
| 账单错误行比例 | 4.87%（3,000 行注入） | 远高于 8% → 合同价目未同步 |

## 六、本页判据

| 判据 | 看什么现象 | 判成什么 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `LGP-A` | 七张表齐备，且主键/唯一/check 三层约束都在 | 结构可守 | 补约束，禁止只靠应用层校验 |
| `LGP-B` | 取号走 `on conflict` 且返回既有运单号 | 可重放 | 见 S2 |
| `LGP-C` | 计费重的除数与取整来自配置表 | 口径可换 | 建 `carrier_product` |
| `LGP-D` | 归一 SQL 带终态锁（`status <> 'DELIVERED'`） | 不回退 | 见 S5 的 `WHERE` |
| `LGP-E` | 每条异常有 `next_action_at` | 不悬挂 | 见 S6 |
| `LGP-F` | 账单行能回指运单号（`waybill_no` 非空） | 可关联 | 加外键 |
| `LGP-G` | 三条负向用例都能「按预期失败」 | 守卫在 | 见第三节 |
| `LGP-H` | 整条流水重跑后读数完全一致 | 可重跑 | 见第四节 |

## 七、验证方式

除上面的逐步验证，最后跑两条**总验证**：

```sql
-- 1) 三个「已发货」的口径差（LGO-B 的可执行形态）
select count(*) filter (where label_created_at is not null)                    as label_created,
       count(*) filter (where handed_over_at  is not null)                    as handed_over,
       count(*) filter (where delivered_at    is not null)                    as delivered,
       count(*) filter (where label_created_at is not null
                          and handed_over_at is null)                         as stuck
from shipment;
```

预期输出：`label_created ≥ handed_over ≥ delivered`，且 `stuck` 一般不为 0（当天截单后仍在仓里的单）。`stuck` 长期占 `label_created` 的 5% 以上，说明交接环节没闭环。

```shell
# 2) 面单点数与承诺日的两个换算（纯计算，任何环境可跑）
python3 - <<'PY'
from datetime import date, timedelta
print("203dpi 4x6in:", 4*203, "x", 6*203)
print("203dpi 10x15cm:", round(100/25.4*203), "x", round(150/25.4*203))
H = {date(2026,10,1), date(2026,10,2), date(2026,10,3)}
def biz(d, n):
    cur, k = d, 0
    while k < n:
        cur += timedelta(days=1)
        if cur.weekday() < 5 and cur not in H: k += 1
    return cur
print("周五发货+3 工作日:", biz(date(2026,10,9), 3))
PY
```

预期输出：

```text
203dpi 4x6in: 812 x 1218
203dpi 10x15cm: 799 x 1198
周五发货+3 工作日: 2026-10-14
```

前两行的差（13 点）就是[面单渲染](../LabelRender/index.md)里那个「贴边字段被裁掉」的来源；第三行与「自然日」的 `2026-10-12` 相差 2 天，就是[异常件与时效承诺](../ExceptionPromise/index.md)那 28.96% 的来源。

## 八、参考资料

- PostgreSQL 文档《Constraints》（`check`、`unique`、部分唯一索引）：<https://www.postgresql.org/docs/current/ddl-constraints.html>
- PostgreSQL 文档《INSERT ... ON CONFLICT》（幂等取号的标准写法）：<https://www.postgresql.org/docs/current/sql-insert.html>
- PostgreSQL 文档《Aggregate Functions》（`count(*) filter (where ...)` 做口径对比）：<https://www.postgresql.org/docs/current/functions-aggregate.html>
- 顺丰开放平台《国内丰密电子面单打印规则》（面单字段与模板规格）：<https://open.sf-express.com/InternalWaybillGuide>
- UPS Developer Portal《Track Alert》（轨迹事件结构与订阅限制）：<https://developer.ups.com/api/reference>
