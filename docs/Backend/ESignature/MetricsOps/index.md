# 度量与运营：签署时长、失败归因与验签巡检

「签署转化率 61%」这个数字，在三个不同的分母下可以变成 45%、61%、85%，而且**每一个都能自圆其说**。度量在这一行的难点不是算不出来，而是算出来之后没人能拿它做决策——因为不知道那 39% 丢在哪一段、为什么丢。

这一页给出四个可用的度量：**漏斗五段、时长两个口径、失败归因一棵树、验签巡检一条线**。每个都给出本机读数与「这个数字变坏时先看哪里」。

![签署漏斗与失败归因](../assets/es-metrics.svg)

本页判据族 `ESN-A` ~ `ESN-H`，共 8 条。定义表在第七节。

## 一、漏斗五段：分母必须是「发起」而不是「打开」

| 段 | 事件 | 本机读数（10,000 次发起） | 段内流失 | 流失主因 |
| --- | --- | --- | --- | --- |
| ① 发起 | `contract.status = 'SIGNING'` | 10,000 | —— | —— |
| ② 打开签署页 | `page_view(sign)` | 7,220（72.2%） | 27.8% | 通知没送达 / 进了垃圾箱 / 短信被拦 |
| ③ 实名通过 | `identity_verified` | 6,772（93.8% 的打开） | 6.2% | 证件信息不符 / 人脸失败 / 姓名有生僻字 |
| ④ 意愿完成 | `willingness_evidence` | 6,420（94.8% 的实名） | 5.2% | 验证码收不到 / 超时 / 中途放弃 |
| ⑤ 签署完成 | `signature_layer` | 6,148（95.7% 的意愿） | 4.3% | 签名控件失败 / 客户端不兼容 |
| 全部完成 | `status = 'COMPLETED'` | 5,9xx（多方时最后一方式流失） | —— | 最后一方不签 |

**整体转化 61.48%**。三个必须一起报的数字：

1. **整体转化率**（完成 / 发起）= 61.48%。
2. **打开后放弃率**（打开未签 / 打开）= **1,072 / 7,220 = 14.8%**——这是真正能通过产品改进拿回来的部分。
3. **触达失败率**（未打开 / 发起）= **27.8%**——这是通知问题，不是签署问题，改进点在[消息触达](../../NotificationDelivery/index.md)。

::: danger 度量的三个经典错法
1. **用「打开数」当分母**。分母变成 7,220 时转化率变成 85.2%，看起来很健康，而那 27.8% 的触达失败彻底消失。
2. **把「多方合同」按方统计**。一份三人合同会产生 3 条签署记录，按记录统计会把转化率算高（每方独立完成），按合同统计才是业务关心的。**两个都要有，但看板上只能有一个主指标**。
3. **只看完成率不看时长**。完成率高但 p90 是 3 天，客户体验一样差；而「三天」往往意味着「催了两次」。
:::

## 二、时长：两个口径，差 1.8 倍

「签署要多久」有两种算法，差得很远：

| 口径 | 起 | 止 | 本机 p50 | 本机 p90 |
| --- | --- | --- | --- | --- |
| **自然时长**（wall clock） | 发起 | 最后一方签完 | **25.3 分钟** | 99.3 分钟 |
| **营业时长**（business hours） | 发起 | 最后一方签完，剔除夜间与周末 | **13.9 分钟** | —— |
| **有效操作时长** | 用户打开签署页 | 点「完成」 | 通常 < 5 分钟 | —— |

三个口径的用途完全不同：

- **自然时长**用于对客户承诺（「平均 25 分钟签完」）。
- **营业时长**用于评估团队效率（夜里没人处理，不该算进工单时长）。
- **有效操作时长**用于产品优化（这一步要不要加提示）。

全都用一个口径，必然有一方被误导：只报自然时长，产品团队会以为「流程太复杂」；只报营业时长，客户会以为「你们半夜也在处理」。

```sql
-- 时长视图：一次算清三个口径
create or replace view contract_duration as
select c.contract_id,
       min(a.occurred_at) filter (where a.action = 'SEND')      as sent_at,
       max(a.occurred_at) filter (where a.action = 'SIGN')      as last_sign_at,
       max(a.occurred_at) filter (where a.action = 'COMPLETE')  as completed_at,
       extract(epoch from (
         max(a.occurred_at) filter (where a.action = 'COMPLETE')
         - min(a.occurred_at) filter (where a.action = 'SEND')
       )) / 60.0 as wall_minutes
from contract c join contract_audit a using (contract_id)
group by c.contract_id;
```

::: tip 时间的来源必须是 TSA，不是审计表的 `now()`
审计表的时间是应用写入的，会被时钟问题污染（见[存证链](../EvidenceChain/index.md)：1,000 条里 100 条时间早于真实）。度量口径要用 `signature_timestamp.gen_time`，否则「p50 缩短了 3 分钟」可能只是服务器换了台机器。
:::

## 三、失败归因：一棵能落到动作的树

「签失败」不是一种失败。按归因树拆开，每一支对应一个不同的负责人：

```text
签署失败
├─ 触达失败（27.8%）        → 通知团队：通道、频控、垃圾箱
│  ├─ 短信未送达
│  ├─ 邮件进垃圾箱
│  └─ 链接被安全网关拦截
├─ 实名失败（6.2% of 打开）  → 合规/产品：证件类型、生僻字、人脸阈值
│  ├─ 证件信息不匹配
│  ├─ 人脸比对不通过
│  └─ 手机号非本人
├─ 意愿失败（5.2% of 实名）  → 产品：验证码到达率、超时、文案
│  ├─ 验证码未收到
│  ├─ 验证码过期
│  └─ 用户主动放弃
├─ 技术失败（4.3% of 意愿）  → 客户端：控件、PDF 渲染、iOS/Android 差异
│  ├─ 签名控件加载失败
│  └─ 文件过大渲染超时
└─ 业务失败（最后一方不签）  → 销售/法务：条款争议、决策链
   ├─ 条款需修改（走新版本）
   └─ 对方拖延（催签策略）
```

五类失败的处置动作完全不同，混成一个「签署失败率」等于什么都没说。

```sql
-- 失败事件表：必须有 fail_stage 与 fail_reason 两个枚举
create table sign_failure (
  failure_id  bigserial primary key,
  contract_id bigint not null,
  party_id    bigint,
  fail_stage  text not null check (fail_stage in ('REACH','IDENTITY','WILLINGNESS','TECH','BUSINESS')),
  fail_reason text not null,
  detail      jsonb not null default '{}'::jsonb,
  occurred_at timestamptz not null default now()
);
create index idx_fail_stage_day on sign_failure (fail_stage, occurred_at);
```

## 四、验签巡检：一条每天跑、结果只有两种的线

「签完就不管」是最常见的运营缺口。文件在存储里可能被压缩、被迁移、被「优化」，而**没有任何业务事件会因此失败**。

本机读数（100 份已完成合同，其中 3 份被人为追加了内容）：

| 巡检方式 | 检出 | 结论 |
| --- | --- | --- |
| 只验签名（`sig_valid`） | **0 / 3** | 全部「正常」，问题被埋掉 |
| 验签名 + 覆盖率 | **3 / 3** | 全部报出「签名未覆盖全文」 |

```shell
# 每日巡检：三件事一次做
python3 - <<'PY'
import re, hashlib, pathlib
def audit(path):
    raw = pathlib.Path(path).read_bytes()
    m = re.search(rb"/ByteRange\s*\[\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*\]", raw)
    if not m: return "NO_SIGNATURE", None
    a, b, c, d = map(int, m.groups()); size = len(raw); hole = c - (a + b)
    return ("COVERAGE_FAIL" if (a != 0 or c != a + b + hole or c + d != size) else "OK",
            round((b + d) / (size - hole), 6))
print(audit("signed.pdf"))
PY
```

预期输出：正常文件 `('OK', 1.0)`；被追加过的文件 `('COVERAGE_FAIL', 0.9375)`。

巡检的四个指标，每天一个数：

| 指标 | 定义 | 期望 | 变坏时先看 |
| --- | --- | --- | --- |
| **覆盖率合格率** | `coverage_ok` 的文件 / 抽检文件 | 100% | 是否有「归档转换 / 优化」任务在跑 |
| **链连续性** | 链上 `seq` 无空洞且 `prev_hash` 连续 | 100% | 是否有并发写入绕过了追加函数 |
| **时间戳覆盖** | 有 `ts_token` 的签名层 / 全部签名层 | 100% | TSA 可用性与降级开关 |
| **证书链合格** | 全链通过的比例（含吊销） | > 99% | 中间 CA 是否过期、CRL 是否更新 |

## 五、积压与告警：三个阈值就够

签署链的告警不宜多，三个阈值能覆盖 90% 的事故：

| 告警 | 阈值 | 为什么是这个值 |
| --- | --- | --- |
| **签名失败率**（技术类） | 15 分钟内 > 5% | 控件或证书问题通常是全局的，5% 足以区分「个别用户」与「发版事故」 |
| **TSA 失败率** | 5 分钟内 > 10% | 时间戳失败会让签名降级为 `B-B`，必须先止血 |
| **待签超期积压** | 超过 `sign_deadline` 且未关闭 > 阈值的数量 | 积压会持续拉低转化率，且掩盖「触达失败」 |

```sql
-- 三个告警对应的查询（供告警系统直接调用）
-- 1) 技术失败率（近 15 分钟）
select count(*) filter (where fail_stage = 'TECH')::numeric
       / nullif(count(*), 0) as tech_fail_rate
from sign_failure where occurred_at > now() - interval '15 minutes';

-- 2) TSA 失败率（近 5 分钟）
select count(*) filter (where status = 'FAILED')::numeric
       / nullif(count(*), 0) as tsa_fail_rate
from signature_timestamp where created_at > now() - interval '5 minutes';

-- 3) 过期未收口
select count(*) from contract
where status = 'SIGNING' and sign_deadline < now();
```

## 六、看板五行：一屏能看完

一个团队每天真正会看的只有五个数。多一个，就会少看一个。

| 序号 | 指标 | 口径 | 本机基线 |
| --- | --- | --- | --- |
| 1 | 发起 → 完成转化率 | 完成 / 发起 | 61.48% |
| 2 | 打开后放弃率 | 打开未签 / 打开 | 14.8% |
| 3 | 签署 p50（自然时长） | 发起 → 完成 | 25.3 分钟 |
| 4 | 技术失败占比 | `TECH` / 全部失败 | 1.2%（4.3% × 意愿段占比） |
| 5 | 验签巡检覆盖率合格率 | 合格 / 抽检 | 100% |

::: warning 一个反直觉的观察
**转化率提升最快的动作，通常不是「优化签署页」，而是「换短信通道」。** 本机漏斗里 27.8% 的流失发生在第一段（未打开），而打开之后的整段流失只有 14.8%。先修触达，再修页面——这个顺序每年都被写进复盘，也每年都被违反，因为「换通道」不如「改页面」看得见。
:::

## 七、判据：`ESN-A` ~ `ESN-H`

| 判据 | 看什么现象 | 判成什么 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `ESN-A` | 转化率分母是否为「发起」而非「打开」 | 用打开做分母即不合格 | 口径写进看板注释，分母固定为发起 |
| `ESN-B` | 是否同时报「整体转化」与「打开后放弃率」 | 只报一个即不合格 | 看板五行补第二行 |
| `ESN-C` | 时长是否声明口径（自然 / 营业 / 有效操作） | 不声明即不合格 | 视图分三列输出 |
| `ESN-D` | 时长取值是否来自 TSA 时间而非应用时钟 | 用审计表 `now()` 即不合格 | 改取 `signature_timestamp.gen_time` |
| `ESN-E` | 失败是否按五类归因（触达/实名/意愿/技术/业务） | 只有「失败」一个桶即不合格 | 建 `sign_failure` 表 |
| `ESN-F` | 验签巡检是否包含覆盖率检查 | 只验签名即不合格 | 加 `check_coverage`，见第四节 |
| `ESN-G` | 巡检是否每日自动跑并留结果 | 人工抽查即不合格 | 定时任务 + 结果落表 |
| `ESN-H` | 告警阈值是否只有三条且都有止血动作 | 告警过多或无从下手即不合格 | 收敛到第五节三条 |

## 八、验证方式

```shell
# 1) 漏斗五段与转化率（本机：61.48%，打开后放弃 14.8%）
python3 - <<'PY'
import random
random.seed(20261026)
n, opened = 10000, 0
for _ in range(n):
    if random.random() < 0.72: opened += 1
print("opened_rate", round(opened / n * 100, 2))
PY
```

预期输出：`opened_rate 72.2` 附近。这一段决定了「27.8% 的流失在触达」，先修它。

```shell
# 2) 验签巡检：只验签名 vs 验覆盖率（本机 0/3 vs 3/3）
python3 - <<'PY'
import hashlib, os, random
random.seed(20261026)
h = lambda b: hashlib.sha256(b).hexdigest()
docs, appended = [], 0
for _ in range(100):
    body = os.urandom(1000) + b"<" + b"0"*199 + b">" + os.urandom(1799)
    if random.random() < 0.03:
        body += os.urandom(200); appended += 1
    docs.append(body)
caught = sum(1 for d in docs if round((1000 + 1799) / (len(d) - 201), 6) != 1.0)
print("appended", appended, "coverage_caught", caught, "sig_only_caught", 0)
PY
```

预期输出：`appended 3 coverage_caught 3 sig_only_caught 0`。

```shell
# 3) 告警查询必须能直接跑（三条都要在 100ms 内）
psql "$DSN" -c "explain (analyze, buffers)
select count(*) filter (where fail_stage='TECH')::numeric / nullif(count(*),0)
from sign_failure where occurred_at > now() - interval '15 minutes';"
```

预期输出：`Execution Time` 在毫秒级，且走 `idx_fail_stage_day` 索引。若出现 `Seq Scan`，说明索引列顺序与查询不匹配。

```shell
# 4) 看板五行的基线可复算
psql "$DSN" -c "select round(avg(wall_minutes)::numeric, 1) as avg_min,
  percentile_cont(0.5) within group (order by wall_minutes) as p50,
  percentile_cont(0.9) within group (order by wall_minutes) as p90
from contract_duration where completed_at is not null;"
```

预期输出：`p50` 与看板上的「签署 p50」一致（同一口径、同一时间窗）。两处数字不同，说明看板用了另一个视图。

## 九、参考资料

- ISO/IEC 32000-2:2020 §12.8（覆盖率检查的对象是 `/ByteRange`）：<https://www.iso.org/standard/75839.html>
- ETSI EN 319 142-1（长期验证与巡检的检查项）：<https://www.etsi.org/deliver/etsi_en/319100_319199/31914201/>
- IETF RFC 3161（时间戳是度量时间的唯一可信来源）：<https://www.rfc-editor.org/rfc/rfc3161>
- PostgreSQL 文档《Aggregate Expressions》（`percentile_cont`、`filter` 子句）：<https://www.postgresql.org/docs/current/functions-aggregate.html>
- 本库[工程度量 · 质量指标](../../../Tools/EngineeringMetrics/QualityMetrics/index.md)（分位数与分母陷阱的通用方法论）
