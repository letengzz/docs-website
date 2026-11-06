# 取号契约：运单号、子母件与幂等

取号（create label）是整条链上**唯一一次「你的写操作会改变外部系统状态」**。它和普通接口的差别只有一句：**失败了不代表没发生**。超时、连接重置、网关 502——在你这边都是「失败」，在承运商那边都可能是「已建单」。

这一页把取号当成一个**契约**来拆：交换什么数据、运单号怎么编、子母件怎么表达、幂等键放哪里、面单过期与作废怎么收尾。目标只有一个：**任何重试都不会产生第二张面单**。

![取号契约的四层与三个状态](../assets/sc-label-contract.svg)

本页判据族 `LGL-A` ~ `LGL-H`，共 8 条。定义表在第六节。

## 一、取号交换的四层数据

不同承运商的字段名千差万别，但语义层永远是这四块：

| 层 | 内容 | 缺了会怎样 | 谁最容易漏 |
| --- | --- | --- | --- |
| **寄件方** | 月结账号、发货仓编码、联系人、电话、地址 | 直接拒单（缺账号）或计费到错误主体 | 多仓场景下把仓库编码写死成默认仓 |
| **收件方** | 姓名、电话、省市县、详址、邮编 | 能建单，但面单缺字段，派送时退回 | 电话写成 `138****0000` 这类脱敏值 |
| **包裹** | 件数、实重、长宽高、温层、易碎/带电标识 | 计费重量错、附加费漏申报、安检退回 | 只报实重不报尺寸（见[选渠道](../Sourcing/index.md)） |
| **服务** | 产品代码、时效类型、增值服务（保价、签收回单） | 建了单但走错产品，钱与服务都不对 | 把「标快」当默认，实际客户买的是「特快」 |

::: danger 注意
1. **不要把脱敏后的手机号传给承运商**。面单上的电话是派送员唯一能拨的号码，脱敏值会直接导致「联系不上收件人」。脱敏只发生在**展示层**，取号必须传原值（并在传输层做加密）。
2. **不要只报实重**。承运商的计费重是 `max(实重, 体积重)`，体积重的除数各产品不同（国内常见 6000，部分国际产品 5000）。你报的实重只是它算价的输入之一，尺寸缺一项它就会用自己的测量值补——而那个值通常更大。
3. **不要把「产品代码」做成自由文本**。它必须是枚举，且与合同里那张价目表一一对应；自由文本会让「走错产品」在半年后才被账单发现。
:::

## 二、运单号与子母件：一票多件不是多条记录

「一票多件」是**一个主运单号 + N 个子单号**，不是 N 条互不相关的运单。

| 概念 | 含义 | 唯一性 | 面单上打什么 |
| --- | --- | --- | --- |
| **主运单号**（母单） | 这一「票」对外的主标识，计费与查询用它 | 全局唯一 | 主条码 |
| **子单号** | 这一票里第 i 个包裹的标识 | 票内唯一，通常带件序号 | 子条码 + 件数标识（如 `2/3`） |
| **件数** | 本票的总件数 | 与实际包裹数一致 | 必须打，否则分拨中心会按单件处理 |

顺丰开放平台对 76×130 模板的说明写得很直白：**一票一件只打运单号；一票多件则需打印子单号、母单号、件数标识**。这句话反过来说明：如果你的数据模型里没有「子单」这个概念，一票多件在系统层面就是**三条看起来毫不相干的运单**，客户收到两件、系统显示三个「已发货」。

```sql
-- 运单表：主子关系用自引用 + 唯一约束表达
create table shipment_label (
  id              bigserial primary key,
  order_id        bigint      not null references orders(id),
  carrier_code    text        not null,              -- SF / JD / CAINIAO ...
  product_code    text        not null,
  waybill_no      text        not null,              -- 主运单号或子单号
  parent_waybill  text,                              -- 子单号指向主单；主单为 null
  piece_index     smallint    not null default 1,    -- 第几件
  piece_total     smallint    not null default 1,    -- 共几件
  state           text        not null default 'ISSUED',  -- ISSUED / VOIDED / EXPIRED
  idem_key        text        not null,              -- 见第三节
  label_blob      bytea,                             -- PDF 或渲染好的位图
  label_format    text        not null default 'PDF',-- PDF / ZPL / PNG
  issued_at       timestamptz not null default now(),
  expires_at      timestamptz,
  voided_at       timestamptz,
  constraint uq_waybill unique (carrier_code, waybill_no),
  constraint uq_idem    unique (idem_key),
  constraint ck_piece   check (piece_index between 1 and piece_total)
);

-- 同一订单同一件只能有一个「有效」面单（部分唯一索引）
create unique index uq_active_label
  on shipment_label (order_id, piece_index)
  where state = 'ISSUED';
```

两个约束各有分工：`uq_waybill` 防**承运商侧重复**（同一运单号被写两次），`uq_active_label` 防**业务侧重复**（同一件被取号两次）。**只加第一个是不够的**——两票不同的运单号指向同一件，恰恰是最常见的错。

## 三、幂等：键从哪来、放哪里、怎么验

取号的幂等键**必须来自业务事实**，不能来自请求本身：

| 键的候选 | 能不能用 | 原因 |
| --- | --- | --- |
| 时间戳 + 随机数 | ❌ | 重试时它变了，承运商就会新建一票 |
| `request_id`（每次调用新生成） | ❌ | 同上，只是名字好听 |
| `order_id` | ⚠️ | 一单多件时会撞（同一单要取两张面单） |
| `order_id + piece_index` | ✅ | 一件一票，唯一且稳定 |
| `order_id + piece_index + carrier` | ✅ | 允许「换承运商重取」，但必须显式作废旧票 |

本机读数（1,000 单 / 3,000 次请求，12% 响应丢失）：

```text
无幂等键：1,000 单最终产生 1,360 个运单号  → 360 张面单永远用不上
有幂等键：1,000 单产生 1,000 个运单号       → 重试全部命中同一票
```

那 360 张不是「零成本」的：作废面单在多数合同里要收工本费，未作废的会在月底账单里按「已创建未使用」计费或直接计入最低消费。

::: tip 三个必做的动作
1. **先落库再调外部**：本地先写一行 `state='PENDING'` + 幂等键，再去调承运商。这样即使进程在调用中途被杀，重启后也能凭幂等键找回结果（或查单）。
2. **超时不算失败，算未知**：把 `TIMEOUT` 单列一个状态，走「查询确认」而不是「直接重试新建」。查询接口不支持时，用同一幂等键重试——前提是承运商支持幂等键；不支持就只能靠**业务侧去重 + 人工核对**，这一点必须写进设计文档。
3. **作废要留痕**：`voided_at` + 作废原因 + 承运商回执号。只改状态不留证据，月底对账时无法解释「为什么这单有两张面单」。
:::

## 四、面单有效期与作废

面单不是永久凭证，它有三个时间点：

| 时间点 | 含义 | 过期后果 | 应对 |
| --- | --- | --- | --- |
| `issued_at` | 承运商分配运单号的时刻 | —— | 记录，用于算「取号到揽收」的时长 |
| `expires_at` | 面单可用的最后时刻（各承运商不同，常见 7~30 天） | 扫描时提示「运单已失效」 | 到期前一天扫描，未揽收的作废重取 |
| `voided_at` | 主动作废的时刻 | 该运单号不再可用 | 与「重取」成对出现，不能只作废不重取 |

::: warning 「取号了但一直没揽收」是最贵的状态
它同时占着三样东西：一个有效运单号、一张已计费的面单、一个客户的期待。本机 10,000 单里处于这个状态的有 **582 单（5.82%）**。工程上必须有一条**每日巡检**：`issued_at < now() - interval '72 hour' and handed_over_at is null` 的票，要么补发，要么作废重取——不允许它自然存在。
:::

## 五、字段完备性：漏一个字段的四种后果

| 漏的字段 | 表面现象 | 真实后果 | 发现时点 |
| --- | --- | --- | --- |
| 收件人电话 | 建单成功 | 派送失败、退回 | 3~7 天后 |
| 件数 | 建单成功 | 分拨按单件处理，少件不认 | 客户投诉时 |
| 尺寸 | 建单成功 | 按承运商测量值计费 | 月底账单 |
| 商品名称 | 建单成功 | 安检退回或按普货错报 | 当天或次日 |
| 保价金额 | 建单成功 | 丢件只按运费倍数赔 | 丢件时 |

**这五个字段的共同点是：缺了都能建单成功。** 所以完备性校验必须做在**你自己的**取号入口上，不能指望承运商报错——它只会校验它计费需要的字段。

## 六、本页判据

| 判据 | 看什么现象 | 判成什么 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `LGL-A` | 运单号在 `(carrier_code, waybill_no)` 上唯一 | 号码不重 | 加唯一约束，冲突时按「已存在」处理而不是覆盖 |
| `LGL-B` | 子母件用 `parent_waybill` + `piece_index/piece_total` 表达 | 一票多件可表达 | 建自引用字段，禁止用「多条独立运单」近似 |
| `LGL-C` | 幂等键 = `order_id + piece_index (+carrier)`，且落唯一索引 | 重试不造新票 | 把随机键换成业务键，见第三节 |
| `LGL-D` | 「超时」是独立状态，不与「失败」合并 | 未知可处理 | 加 `TIMEOUT` 状态与查询补偿 |
| `LGL-E` | 同一 `(order_id, piece_index)` 只有一个 `ISSUED` 面单 | 业务侧不重 | 加部分唯一索引 `uq_active_label` |
| `LGL-F` | 作废有 `voided_at` + 原因 + 承运商回执 | 作废可追 | 补审计字段，禁止裸改 `state` |
| `LGL-G` | 取号前校验五个必填字段（电话/件数/尺寸/品名/保价） | 字段完备 | 在入口加校验，报错要指出具体字段 |
| `LGL-H` | 有「取号后 72 小时未揽收」的巡检 | 悬挂可发现 | 加每日任务，输出待处理清单 |

## 七、验证方式

`LGL-C`（幂等）只能用**并发 + 重放**来验，人工点两次是验不出来的。

```sql
-- 1) 重放同一请求三次，运单号必须只有一个
--    假设幂等键为 order_id=10086, piece_index=1
select count(distinct waybill_no) as distinct_waybills,
       count(*)                    as rows
from shipment_label
where order_id = 10086 and piece_index = 1;
```

预期输出：`distinct_waybills = 1`。若 `rows > 1` 而 `distinct_waybills = 1`，说明重复请求被写成了多行同一运单号——那是**写侧**没做 upsert；若 `distinct_waybills > 1`，说明幂等键没生效，`LGL-C` 不通过。

```shell
# 2) 并发重放：20 个并发打同一幂等键，看最终行数
for i in $(seq 1 20); do
  curl -s -X POST http://localhost:8080/api/shipments/label \
    -H 'Content-Type: application/json' \
    -d '{"orderId":10086,"pieceIndex":1,"carrier":"SF","idemKey":"10086-1"}' &
done; wait
```

预期输出：20 个响应里 `waybillNo` **完全一致**；再跑一次上面的 SQL，`rows = 1`。如果出现两个不同的 `waybillNo`，说明唯一索引建在错的地方（建在 `id` 上而不是业务键上）。

```sql
-- 3) 悬挂面单巡检（对应 SCL 的 72 小时规则与 LGO-D）
select order_id, waybill_no, now() - issued_at as hanging_for
from shipment_label
where state = 'ISSUED'
  and issued_at < now() - interval '72 hour'
  and not exists (select 1 from shipment_tracking t
                  where t.waybill_no = shipment_label.waybill_no
                    and t.event_code = 'PICKED_UP')
order by issued_at
limit 20;
```

预期输出：正常情况下应为空；若长期非空，说明「交接」这一段没有闭环，应转[总览](../Overview/index.md)的 `LGO-D`。

## 八、参考资料

- 顺丰开放平台《国内丰密电子面单打印规则》（一票一件/一票多件的打单规则、条码区尺寸）：<https://open.sf-express.com/InternalWaybillGuide>
- 京东物流开放平台《云打印接入指南》（模板、打印数据、云端渲染三条路径）：<https://open.jdl.com/>
- 快递 100 开放平台（订阅推送、电子面单、智能单号识别等能力的接口划分）：<https://api.kuaidi100.com/>
- PostgreSQL 文档《Indexes — Partial Indexes》（部分唯一索引表达「只有一个有效面单」）：<https://www.postgresql.org/docs/current/indexes-partial.html>
- PostgreSQL 文档《INSERT ... ON CONFLICT》（幂等 upsert 的标准写法）：<https://www.postgresql.org/docs/current/sql-insert.html>
