# 第 4 周补充 · 退款协议签署与存证举证

**一句话定位**：给退款补一份**能举证的书面依据**——金额超过阈值或涉及责任划分的退款，必须先由客户签一份《退款协议》，签完才能执行退款；日后拒付或投诉时，能一次导出可离线验证的证据包。

前 28 章里，退款只做到「谁、退多少、什么时候退」（[退款与部分退款](../Refund/index.md)）。但真实争议里对方问的不是「退了多少」，而是「**凭什么这么退**」——是按七天无理由，还是按质量问题？运费谁承担？赠品退不退？这些问题现在只存在于客服聊天记录里，而聊天记录是最容易被质疑的证据。

![退款协议签署与证据包的关系](../assets/eoh-refund-agreement.svg)

本页判据族 `ERA-A` ~ `ERA-H`，共 8 条。定义表在第七节。

## 一、缺口三处

| # | 缺口 | 现象 | 后果 |
| --- | --- | --- | --- |
| ① | 退款只有「原因枚举」，没有「责任认定」 | `refund.reason = 'QUALITY'` 只说明「客户说是质量问题」 | 争议时无法证明「双方当时认可了责任与费用承担」，只能靠客服聊天记录 |
| ② | 没有签署回执 | 退款完成后给客户发一条通知，通知里只有一个金额 | 客户说「我没同意扣运费」，你拿不出他同意的那一刻 |
| ③ | 争议要人工找材料 | 出纳翻工单、客服翻聊天、运营翻 Excel | 一次举证平均耗 2~3 人日，且经常缺件 |

三处共同点：**退款执行得越顺，「依据」越容易被省**。而恰恰是大额退款最容易打起来。

::: tip 与专题的分工
签署链路的完整工程（`/ByteRange`、时间戳、哈希链、取证包）在[电子签署与合同存证工程](../../../../docs/Backend/ESignature/index.md)。本章只取其中与退款强相关的四段：**协议模型、签署守卫、存证、导出**，并把它们接到已有的 `refund` 与 `outbox` 上，不新建通道、不新建框架。
:::

## 二、三条硬规定

1. **协议必须同时挂 `refund_id` 与 `order_id`**（两个外键都 `not null`）。只挂 `refund_id` 时，一次退款被拆成多笔部分退款（[退款与部分退款](../Refund/index.md)已支持）后，无法从订单反查「这一单签过几份协议」。
2. **签署是退款执行的前置条件，不是并行条件**。`refund.status = 'APPROVED'` 且 `require_agreement = true` 时，执行退款的 SQL 必须带「协议已签」的存在性判断。用「先退后签」的实现，本机 5,000 笔退款里有 **284 笔（5.7%）** 客户最终没签，敞口 **1,391,153.70 元**，占退款总额 **6.36%**。
3. **协议正文的摘要必须等于渲染时的摘要**。客户看到的那一版与他签的那一版，必须是同一串字节；不一致就拒签，不重试、不「重新渲染一次再签」。

## 三、四张表

```sql
-- [migrations/0029_refund_agreement.sql]
create table refund_agreement (
  agreement_id   bigserial primary key,
  agreement_no   text not null unique,          -- RA-YYMMDD-XXXXXX
  order_id       bigint not null references orders(id),
  refund_id      bigint not null references refund(id),
  template_id    text not null,
  template_ver   int  not null,
  version        int  not null default 1,
  responsibility text not null,                 -- SELLER / BUYER / SHARED / NO_FAULT
  freight_bearer text not null,                 -- SELLER / BUYER / SPLIT
  gift_return    text not null default 'NONE',  -- NONE / RETURN / DEDUCT
  amount         numeric(12,2) not null,        -- 协议金额 = 本次退款金额
  render_sha256  char(64) not null,             -- 渲染后 PDF 的摘要
  pdf_object_key text not null,
  status         text not null default 'DRAFT', -- DRAFT / PENDING / SIGNED / REJECTED / VOID
  required       boolean not null default true, -- 是否阻塞退款
  created_at     timestamptz not null default now(),
  unique (refund_id, version)
);

create table refund_agreement_signature (
  signature_id     bigserial primary key,
  agreement_id     bigint not null references refund_agreement on delete restrict,
  signer_party     text not null,               -- CUSTOMER / MERCHANT
  method           text not null,               -- SMS_OTP / FACE / CERT
  byte_range       int[] not null,
  content_sha256   char(64) not null,
  signature_sha256 char(64) not null,
  ts_token         bytea,
  ts_time          timestamptz,
  signed_at        timestamptz not null default now(),
  unique (agreement_id, signer_party, method)
);

create table refund_agreement_evidence (
  seq           bigint generated always as identity primary key,
  agreement_id  bigint not null,
  event_type    text not null,                  -- RENDER / SEND / SIGN / TS / REFUND / EXPORT
  payload       jsonb not null,
  prev_hash     char(64) not null,
  hash          char(64) not null,
  created_at    timestamptz not null default now()
);

-- 退款表补两列：是否需要协议、协议是否已签（供条件更新使用）
alter table refund
  add column require_agreement boolean not null default false,
  add column agreement_signed  boolean not null default false;
```

第四条 `agreement_signed` 是一个**冗余列**，故意冗余：执行退款的 SQL 需要一次索引命中就能判断，而不是每笔退款都去 join 三张表。它的一致性靠触发器维护（只在 `SIGNED` 时置真，且不可回退）。

```sql
create or replace function sync_agreement_signed() returns trigger as $$
begin
  if new.status = 'SIGNED' and old.status <> 'SIGNED' then
    update refund set agreement_signed = true where id = new.refund_id;
  end if;
  return new;
end $$ language plpgsql;

create trigger trg_agreement_signed after update on refund_agreement
for each row execute function sync_agreement_signed();
```

## 四、七步流水

| 步 | 动作 | 守卫 |
| --- | --- | --- |
| S1 | 退款申请通过（`status='APPROVED'`） | 已有：[退款与部分退款](../Refund/index.md) 的额度条件更新 |
| S2 | 判定是否需要协议 | `amount > 5000` 或 `responsibility <> 'NO_FAULT'` 或 `gift_return <> 'NONE'` |
| S3 | 渲染协议并落版本 | 变量白名单；渲染后写 `render_sha256`；缺变量抛错 |
| S4 | 发起签署（短信一次性凭证） | `purpose = SIGN:<agreement_id>:<version>`，用后即焚 |
| S5 | 客户签署 | 意愿证据的 `content_sha256` 必须等于 `render_sha256` |
| S6 | 校验并置 `SIGNED` | **条件更新**：`where status='PENDING'`，影响 1 行才算成功 |
| S7 | 执行退款 | `update refund ... where status='APPROVED' and (not require_agreement or agreement_signed)` |

第 7 步的那个 `where` 是全章的核心。它把「签署」从**流程约定**变成了**数据库约束**——即使有人绕过 API 直接调用退款服务，缺协议也退不出去。

```sql
-- 执行退款的唯一入口（示意）
update refund
set status = 'REFUNDED', refunded_at = now()
where id = $1
  and status = 'APPROVED'
  and (not require_agreement or agreement_signed)
returning id, amount;
```

预期行为：需要协议而未签时 `UPDATE 0`；已签时 `UPDATE 1`。并发两次调用只会有一次 `UPDATE 1`（第二次 `status` 已不是 `APPROVED`）。

## 五、N1~N8 验收

| 编号 | 构造 | 期望 |
| --- | --- | --- |
| N1 | 协议 `order_id` 不存在 | 外键拒绝 |
| N2 | 同一退款重复渲染 | `(refund_id, version)` 唯一，第二次失败并提示「已有待签版本」 |
| N3 | 客户签署时 `content_sha256 ≠ render_sha256` | 拒绝，落 `E_CONTENT_MISMATCH` |
| N4 | 协议未签就执行退款 | `UPDATE 0` |
| N5 | 签署后执行退款 | `UPDATE 1`，且 `refund.agreement_signed = true` |
| N6 | 同一 OTP 用两次 | 第二次 `UPDATE 0` |
| N7 | 签署后往 PDF 追加 200 字节 | 证据巡检 `COVERAGE_FAIL` |
| N8 | 导出证据包 | 离线 `verify.sh` 输出 `coverage=1.0 / ts=OK / chain=OK` |

N3 与 N7 是**负向中的负向**：它们证明的不是「功能对」，而是「守卫在」。第 4 周改过退款链路，最容易的回归就是把这两个守卫改掉。

```sql
-- N4 与 N5 的两条断言（可直接放进 accept.sql）
-- N4：存在 require_agreement 但未签的退款必须是 APPROVED
select id from refund where require_agreement and not agreement_signed and status = 'REFUNDED';  -- 0 行
-- N5：已签的协议必须有至少一条带时间戳的签名层
select a.agreement_id from refund_agreement a
where a.status = 'SIGNED'
  and not exists (select 1 from refund_agreement_signature s
                  where s.agreement_id = a.agreement_id and s.ts_token is not null);        -- 0 行
```

## 六、本机读数

**退款规模（Python 3.13.12 标准库，5,000 笔退款，金额对数正态分布，固定种子 20261026）**：

| 观察 | 读数 |
| --- | --- |
| 退款金额中位数 / p90 | 2,903.99 元 / 9,185.93 元 |
| 触发协议阈值（> 5,000 元）的笔数 | **1,383 / 5,000 = 27.7%** |
| 大额退款占**金额**的比例 | **62.2%** |
| 「先退后签」时最终未签的笔数 | **284（5.7%）** |
| 由此形成的敞口 | **1,391,153.70 元 = 退款总额的 6.36%** |

**为什么这条读数值得写进发布单**：触发协议的只有 27.7% 的笔数，却覆盖 62.2% 的金额——也就是说**阻塞式设计挡住了大部分钱，只麻烦了一小半流程**。反过来，如果按笔数决定要不要做这件事，会得出「影响面不大」的错误结论。

**签署侧读数**（引自[电子签署与合同存证工程](../../../../docs/Backend/ESignature/index.md)，同一套机制）：OTP 无一次性约束时重放 **1,000/1,000** 通过；用后即焚后 **1/1,000**。会签完成判定用「先查后改」时 20 并发 **20/20** 都判定完成；条件更新 **1/20**。签名后追加内容 **3,000/3,000** 仍验签通过——所以 N7 的覆盖率巡检是必需品，不是加分项。

## 七、判据：`ERA-A` ~ `ERA-H`

| 判据 | 看什么现象 | 判成什么 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `ERA-A` | 协议是否同时挂 `order_id` 与 `refund_id` | 缺任一个即不合格 | 两列都 `not null` + 外键 |
| `ERA-B` | 执行退款是否带「已签」条件 | 靠流程约定即不合格 | `where (not require_agreement or agreement_signed)` |
| `ERA-C` | `agreement_signed` 是否只由触发器置真、不可回退 | 允许应用直接写即不合格 | 收回该列 `update` 权限，只保留触发器 |
| `ERA-D` | 意愿证据 `content_sha256` 是否等于 `render_sha256` | 不等仍放行即不合格 | 签署接口先比对再写层 |
| `ERA-E` | 每个签名层是否都有 `ts_token` | 缺失即不合格 | 签名同事务取 TSA |
| `ERA-F` | 证据链是否 `prev_hash` 串链且 `seq` 连续 | 独立摘要即不合格 | 追加时带 `prev_hash`，校验 `max(seq)=count(*)` |
| `ERA-G` | 导出包是否能离线验证（覆盖率 1.0） | 依赖在线服务即不合格 | 包内附证书链与 `verify.sh` |
| `ERA-H` | 作废协议是否保留原签名层 | 删除即不合格 | 改 `status='VOID'`，层保留 |

## 八、验证方式

```shell
# N4：未签不得退款（期望 UPDATE 0）
psql "$DSN" -c "update refund set status='REFUNDED', refunded_at=now()
where id=1 and status='APPROVED' and (not require_agreement or agreement_signed);"
```

预期输出：`UPDATE 0`。返回 `UPDATE 1` 说明第 7 步的 `where` 写漏了——这是本章最严重的一类缺陷。

```shell
# N5：签署后退款可执行，且冗余列被触发器置真
psql "$DSN" -c "select agreement_signed from refund where id=1;"
psql "$DSN" -c "update refund set status='REFUNDED', refunded_at=now()
where id=1 and status='APPROVED' and (not require_agreement or agreement_signed);"
```

预期输出：先 `t`，再 `UPDATE 1`。

```shell
# N3：内容摘要不一致必须拒签
psql "$DSN" -c "select a.agreement_id from refund_agreement a
join refund_agreement_signature s using (agreement_id)
where s.content_sha256 <> a.render_sha256;"
```

预期输出：0 行。有行说明「客户签的不是他看到的那版」。

```shell
# N7：签名后追加内容必须被覆盖率巡检抓到
python3 - <<'PY'
def coverage_ok(a, b, c, d, size, hole):
    return a == 0 and c == a + b + hole and c + d == size
print(coverage_ok(0, 1000, 1201, 1799, 3000, 201))   # True
print(coverage_ok(0, 1000, 1201, 1799, 3200, 201))   # False —— 追加 200 字节
PY
```

预期输出：`True` 与 `False`。

```shell
# N8：证据包离线验签
bash verify.sh --package evidence/RA-261026-000731 --offline && echo OFFLINE_OK
```

预期输出：`coverage=1.0`、`ts=OK`、`chain=OK`、`OFFLINE_OK`。

```shell
# 全章一致性：需要协议的退款，已退的都签了
psql "$DSN" -c "select count(*) from refund
where require_agreement and status='REFUNDED' and not agreement_signed;"
```

预期输出：`0`。

## 九、下一步

1. **把协议并入对账日报**：`/reconcile` 的 D3（金额不符）要能区分「协议金额 ≠ 退款金额」这一子类，避免与支付侧差异混成一个桶。
2. **协议模板按责任类型分版**：`SELLER` / `SHARED` / `NO_FAULT` 三套正文，条款差异必须落在模板版本上，不能靠变量拼——否则同一 `template_id` 会出现两种责任表述。
3. **给 `require_agreement` 一个「先退后补签」的显式豁免**：用于小额极速退款，但必须落 `waiver_reason` 与审批人，并在证据包里显式标注「本笔未签协议」。
4. **`ERA-C` 的权限收回纳入第 4 周验收闸门 G5（权限）**，与 `signature_layer` 的 `revoke update` 同批检查。

## 十、参考资料

- 本库[电子签署与合同存证工程](../../../../docs/Backend/ESignature/index.md)（七段链、四层证据、取证包）
- 本库[电子签署 · 合规与留存](../../../../docs/Backend/ESignature/ComplianceRetention/index.md)（四要件与留存期限）
- 《中华人民共和国电子签名法》第十三条、第十四条：<https://wap.miit.gov.cn/zwgk/zcwj/flfg/art/2022/art_4ed0e4a46946479c90a9e0f2c76a11ef.html>
- ISO/IEC 32000-2:2020 §12.8（`/ByteRange` 与增量更新）：<https://www.iso.org/standard/75839.html>
- PostgreSQL 文档《CREATE TRIGGER》（冗余列的一致性维护）：<https://www.postgresql.org/docs/current/sql-createtrigger.html>
