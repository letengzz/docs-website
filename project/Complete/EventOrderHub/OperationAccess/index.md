# 第 4 周补充 · 运营后台的权限与 PII 边界

前 27 章里出现过七种「人」：下单的客户、拣货的仓、调库存的运营、退款的财务、开票的税务、发消息的运营、接工单的客服。**但没有一章回答「他们凭什么看得到这条订单的地址」**。系统里只有一种账号，所有后台操作共用一个 `admin`。

这一章补的不是功能，是**边界**：谁能做什么（动作 × 资源）、能看到哪些字段（列级）、看过之后留下什么（审计）。三件事缺一件，前面 27 章的任何一条不变量都可以被人从后台绕过。

![运营后台的三层边界与审计闭环](../assets/eoh-access.svg)

判据族 `EAC-A` ~ `EAC-H`，共 8 条。定义表在第七节。

## 一、缺口三处

| # | 缺口 | 现在的样子 | 真实后果 |
| --- | --- | --- | --- |
| ① | 没有「谁在操作」这个维度 | 后台一个共享账号，日志里只有 `admin` | 事故复盘时无法回答「谁把库存改成了 0」 |
| ② | PII 明文可读 | 客服列表页直接展示手机号与详址，导出也一样 | 一次导出就是一份可外流的名单 |
| ③ | 没有「看过什么」的记录 | 只有「改了什么」有审计 | 「谁查过这个客户的地址」无从回答 |

三者的共同点：**都不影响功能，都影响事故的性质**。第一条让事故变成「不可归因」，第二条让事故变成「合规事件」，第三条让事故无法「证明没发生」。

::: tip 这一章的位置
它不属于第 1~3 周的任何一步——前三周的所有验收都在问「系统对不对」，这一章第一次问「**谁有权让它对**」。放在第 4 周补充，是因为它必须在前 27 章的接口全部稳定之后才能一次性收口：权限点要照着**已经存在的动作**去切，而不是照着想象切。
:::

## 二、三张表

```sql
-- ① 角色：只表达「一组权限」，不含人
create table ops_role (
  code        text primary key,          -- WAREHOUSE / SUPPORT / FINANCE / ADMIN
  name        text not null,
  description text
);

-- ② 人 ↔ 角色：一个人可多角色，但审计按「人」记
create table ops_user_role (
  user_id   bigint not null,
  role_code text   not null references ops_role(code),
  granted_at timestamptz not null default now(),
  granted_by bigint,
  primary key (user_id, role_code)
);

-- ③ PII 访问日志：读也要记，且必须带「用途」
create table pii_access_log (
  id         bigserial primary key,
  user_id    bigint      not null,
  order_id   bigint      not null,
  field_set  text[]      not null,      -- {receiver_phone,receiver_address}
  purpose    text        not null,      -- 见第三节第二条
  granted    boolean     not null,
  accessed_at timestamptz not null default now()
);
create index idx_pii_user_time on pii_access_log (user_id, accessed_at desc);
```

三张表的分工：**① 是策略**，**② 是绑定**，**③ 是证据**。缺 ③ 时权限系统只能「防」，不能「查」；而事故里最需要的恰恰是「查」。

### 2.1 动作 × 资源 × 字段 三元组

权限点不是「订单模块」，而是三元组。本章把前 27 章的动作收成 9 个、角色收成 4 个：

| 动作 | 资源 | 涉及 PII 字段 | 仓 | 客服 | 财务 | 管理员 |
| --- | --- | --- | --- | --- | --- | --- |
| `order.read` | 订单主体 | 否 | ✅ | ✅ | ✅ | ✅ |
| `order.read_pii` | 收件人信息 | 是 | ✅ | ✅ | ❌ | ✅ |
| `order.cancel` | 订单状态 | 否 | ❌ | ✅ | ❌ | ✅ |
| `stock.adjust` | 库存 | 否 | ✅ | ❌ | ❌ | ✅ |
| `shipment.label_reprint` | 面单 | 是 | ✅ | ❌ | ❌ | ✅ |
| `refund.create` | 退款 | 否 | ❌ | ❌ | ✅ | ✅ |
| `invoice.issue` | 发票 | 是 | ❌ | ❌ | ✅ | ✅ |
| `ticket.assign` | 工单 | 否 | ❌ | ✅ | ❌ | ✅ |
| `export.bulk` | 任意列表 | 是 | ❌ | ❌ | ✅ | ✅ |

**9 个动作 × 4 个角色 = 36 格**，其中允许 **12 格**、拒绝 **24 格**。这个 24 就是「默认拒绝」与「默认允许」的差别：如果权限表写成「除显式禁止外都允许」，这 24 格全是越权面。

## 三、三条硬规定

::: danger 三条不可让步的规定
1. **权限判定必须在服务端，且判在「取数之前」**。前端隐藏按钮不算权限——`curl` 一下就绕过。判定点放在 Repository 层之上、业务逻辑之下，且必须能回答「这个用户对这个资源的这个字段有没有权限」。
2. **每次读 PII 都要写一条 `purpose`**。取值只有四个：`FULFILLMENT`（发货）、`AFTER_SALE`（售后）、`AUDIT`（审计）、`LEGAL`（法务）。**没有用途就没有读取**——这不是为了合规好看，而是为了在事后能区分「客服为处理工单看过」与「有人批量翻过」。
3. **导出必须带条数上限 + 水印 + 二次确认**。单次导出上限 5,000 行；超过要审批。水印写「导出人 + 时间 + 用途」，因为导出的文件一旦离开系统，剩下的只有纸面证据。
:::

### 3.1 脱敏是「展示层」的事，不是「存储层」的事

一个常见误解：把手机号在库里存成 `138****0000` 就安全了。这会让三件事同时坏掉：

| 坏掉的事 | 原因 |
| --- | --- |
| 取号 | 面单要真实电话，否则派送员打不通（见[履约交付 · 取号契约](../../../docs/Backend/ShippingCarrier/LabelContract/index.md)） |
| 通知 | 短信通道要真实号码 |
| 对账 | 与承运商账单核对时要按收件人信息排查 |

正确做法：**库里存原值（加密或至少列级权限保护），展示层按角色脱敏**。脱敏规则是一张表，不是散落在各处的 `if`：

| 字段 | 仓 | 客服 | 财务 | 管理员 |
| --- | --- | --- | --- | --- |
| `receiver_name` | 全显 | 全显 | 首字 + `*` | 全显 |
| `receiver_phone` | 全显 | 前 3 + `****` + 后 4 | 全掩 | 全显 |
| `receiver_address` | 全显 | 省市区 + `***` | 全掩 | 全显 |

## 四、五步流水

```text
S1 认证：拿到 user_id（不是「后台」这个角色）
S2 授权：动作 × 资源 → 允许/拒绝；拒绝即 403，且写审计（granted=false）
S3 取数：仅取该角色可见的列（列级投影，不是取全字段再过滤）
S4 脱敏：按第三节的表做展示层处理
S5 审计：写 pii_access_log（含 purpose），异步落库，失败不回滚业务
```

第 S3 步的「列级投影」是关键：**先取全字段再在应用层删掉**，等于 PII 已经进了进程内存与日志，脱敏只是「没打印出来」。正确写法是 SQL 里就不 `select` 那些列。

```sql
-- 财务角色查订单：SQL 层就不取 PII 列
select o.id, o.status, o.total_amount, o.created_at
from orders o
where o.id = $1;
-- 客服角色查同一单：取 PII 列，但必须带 purpose
select o.id, o.status, o.receiver_name, o.receiver_phone, o.receiver_address
from orders o
where o.id = $1;
```

## 五、本机读数（权限矩阵与越权面）

矩阵本身的读数（4 角色 × 9 动作 = 36 格）：

```text
允许 12 格 / 拒绝 24 格
默认拒绝：越权面 0 格（未授权即 403）
默认允许：越权面 24 格（需要逐条写禁止规则，且新增动作时默认放行）
```

第二行是本章的核心论点：**权限系统的风险不在「写错了哪条规则」，而在「默认值选错了」**——因为新增动作时，默认允许的写法会静默多出一个洞，而没人会收到通知。

再看 PII 访问的分布（按 9 个动作统计「是否触碰 PII」）：

| 是否触碰 PII | 动作数 | 说明 |
| --- | --- | --- |
| 是 | 4 | `order.read_pii`、`shipment.label_reprint`、`invoice.issue`、`export.bulk` |
| 否 | 5 | 其余 |

也就是说 **9 个动作里有 4 个会碰到 PII**，接近一半。如果只在「导出」这一个入口做审计，覆盖率是 **1/4 = 25%**；把 4 个入口全部纳入，才等于 100%。

## 六、N1~N8 验收

| # | 场景 | 期望 | 守的是哪条 |
| --- | --- | --- | --- |
| N1 | 仓角色调 `refund.create` | **403**，且 `pii_access_log` 有 `granted=false` | `EAC-A` |
| N2 | 客服调 `order.read_pii` 不带 `purpose` | **400**（缺用途），不返回数据 | `EAC-B` |
| N3 | 财务调 `order.read_pii` | **403**（财务无该动作） | `EAC-A` |
| N4 | 财务查订单列表 | 响应里**没有** `receiver_phone` 字段（不是空字符串） | `EAC-C` |
| N5 | 客服查订单 | `receiver_phone` 为 `138****0000`，库里仍是原值 | `EAC-D` |
| N6 | 单次导出 5,001 行 | 拒绝，提示「超过上限，需审批」 | `EAC-E` |
| N7 | 同一用户 1 分钟内读 200 个不同订单的 PII | 触发告警（批量翻查特征） | `EAC-F` |
| N8 | 权限变更后 5 秒内 | 新权限生效（无长缓存导致的滞后） | `EAC-G` |

**N4 与 N5 是核心**：它们分辨「列级投影」与「应用层过滤」——前者字段根本不存在，后者字段存在但被清空。看响应体的字段名就能判断实现方式。

## 七、本页判据

| 判据 | 看什么现象 | 判成什么 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `EAC-A` | 每个动作都有显式的「角色 → 允许」行，默认拒绝 | 无隐式放行 | 权限表按白名单建，新增动作默认拒绝 |
| `EAC-B` | 读 PII 必须带 `purpose`，取值在四个枚举内 | 用途可追 | 入口加必填校验，日志落 `purpose` |
| `EAC-C` | 无权限角色的响应体里**没有** PII 字段 | 列级投影 | 改 SQL 的 `select` 列表，不靠应用层删 |
| `EAC-D` | 展示层脱敏，存储层保留原值 | 业务可用 | 见 3.1 的脱敏表 |
| `EAC-E` | 批量导出有上限 + 审批 + 水印 | 不可拖库 | 加导出策略，超限走审批 |
| `EAC-F` | 出现「短时间大量读不同订单 PII」时有告警 | 异常可见 | 加滑动窗口告警 |
| `EAC-G` | 权限变更在秒级生效，无常驻缓存滞后 | 收权及时 | 改缓存策略或加版本号 |
| `EAC-H` | 审计日志写入失败不影响业务，但有独立告警 | 不丢证据 | 异步写 + 失败队列 + 告警 |

## 八、如何验证（读者可执行）

```sql
-- 1) 建表（读者自己的工程里执行迁移后）
--    表结构见第二节
select count(*) from ops_role;                       -- 期望 4
select count(*) from ops_user_role where role_code = 'FINANCE';  -- 期望 ≥1
```

```sql
-- 2) 越权面体检：是否存在「没有显式允许却能被访问」的动作（对应 EAC-A）
--    这里用一张策略表表达：每行一个 (role, action) 允许
with allowed as (
  select * from ops_policy          -- (role_code, action, allowed)
),
actions as (select distinct action from ops_policy),
roles   as (select code as role_code from ops_role)
select r.role_code, a.action
from roles r cross join actions a
left join allowed p on p.role_code = r.role_code and p.action = a.action
where coalesce(p.allowed, false) = false
order by 1, 2;
```

预期输出：**恰好 24 行**（36 格减 12 个允许）。若少于 24 行，说明有格子漏写——漏写的格子在实际运行时会被默认值决定，而默认值通常是「允许」。

```shell
# 3) 越权与缺用途的两次请求（对应 N1 / N2）
curl -s -o /dev/null -w "%{http_code}\n" \
  -X POST http://localhost:8080/api/refunds -H 'X-User-Id: 1001' \
  -H 'Content-Type: application/json' -d '{"orderId":10086,"amount":10}'

curl -s -o /dev/null -w "%{http_code}\n" \
  http://localhost:8080/api/orders/10086/pii -H 'X-User-Id: 1002'
```

预期输出：第一行 `403`（仓角色无 `refund.create`），第二行 `400`（缺 `purpose`）。**两行都不是 200** 才说明判定发生在服务端。

```sql
-- 4) 列级投影体检：确认财务的接口没有把 PII 列取出来（对应 EAC-C）
--    用 pg 的统计视图看最近执行过的 SQL 是否包含 PII 列名
select query, calls
from pg_stat_statements
where query ilike '%receiver_phone%'
order by calls desc
limit 10;
```

预期输出：只应出现**客服/仓/管理员**路径的查询（各自的 SQL 文本不同）。若财务接口的 SQL 也出现在这里，说明它是「先取全字段再删」，`EAC-C` 不通过。

```sql
-- 5) 批量翻查告警（对应 N7）：同用户 1 分钟内读 200 个不同订单
select user_id, count(distinct order_id) as orders
from pii_access_log
where accessed_at > now() - interval '1 minute'
  and granted
group by 1
having count(distinct order_id) > 200;
```

预期输出：正常情况下为空；若有行，先看 `purpose` 是不是 `AUDIT`（审计场景合法），否则按异常处理。

## 九、下一步

1. **把 `purpose` 接进工单系统**：客服读 PII 时必须挂一个工单号，让「用途」从自由枚举变成可核对的引用（见[售后工单受理](../SupportSLA/index.md)的 `ESA-B`）。
2. **权限点按客户侧与运营侧分开**：本章只覆盖运营后台；客户端（客户查自己的单）走的是另一套「主体 = 客户自己」的判定，不要复用角色表。
3. **审计日志的保留期与争议窗口对齐**：承运商账单争议可能跨 180 天，`pii_access_log` 的保留期不能短于它（见[承运商账单核对](../../../docs/Backend/ShippingCarrier/InvoiceAudit/index.md)的 `LGB-G`）。
4. **把 24 格拒绝做成测试用例**：每格一条 `403` 断言，进第 3 周的一致性用例矩阵，防止后续加动作时静默放行。

## 参考资料

- OWASP《Authorization Cheat Sheet》（默认拒绝、服务端判定、避免 IDOR）：<https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html>
- OWASP ASVS 4.0《Access Control》与《Data Protection》章节（列级权限与敏感数据保护要求）：<https://owasp.org/www-project-application-security-verification-standard/>
- NIST SP 800-162《Guide to Attribute Based Access Control (ABAC)》（动作 × 资源 × 属性的判定模型）：<https://csrc.nist.gov/pubs/sp/800/162/upd2/final>
- 中华人民共和国《个人信息保护法》（最小必要、目的限定、访问记录）：<https://www.gov.cn/xinwen/2021-08/20/content_5632486.htm>
- PostgreSQL 文档《Row Security Policies》（行级安全作为最后一道防线）：<https://www.postgresql.org/docs/current/ddl-rowsecurity.html>
