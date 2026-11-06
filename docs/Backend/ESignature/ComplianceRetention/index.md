# 合规与留存：可靠签名的四要件怎么落地

法条写的是一句话：「可靠的电子签名与手写签名或者盖章具有同等的法律效力」。工程要回答的是另一句：**我们的实现，凭什么算「可靠」**。这一页把《电子签名法》第十三条的四条要件逐条翻译成可检查的工程对象，再把「存多久、怎么删、能不能出境」三个运营问题算清楚。

![四要件与工程落点的对应](../assets/es-retention.svg)

本页判据族 `ESK-A` ~ `ESK-H`，共 8 条。定义表在第七节。

## 一、四要件 → 工程对象 → 验证动作

| 要件（第十三条） | 法条原文要点 | 工程落点 | 一条验证动作 |
| --- | --- | --- | --- |
| ① **专有** | 制作数据用于签名时属于签名人专有 | 证书主题 = 实名主体；私钥在硬件/托管环境，不可导出 | 查证书 SAN/subject 与 `party.id_no_hash` 是否同一主体 |
| ② **受控** | 签署时制作数据仅由签名人控制 | 一次性凭证 + 实名因子 + 签名口令/人脸；无私钥共享 | 同一 OTP 重放 1,000 次，通过数必须为 1 |
| ③ 签名改动可发现 | 签署后对电子签名的任何改动能被发现 | 签名值 + 时间戳进哈希链；`signature_sha256` 落库 | 改 `signature_layer.signature_sha256` 后链校验必须断 |
| ④ 内容改动可发现 | 签署后对数据电文内容和形式的任何改动能被发现 | `/ByteRange` 覆盖率 100% + 逐页摘要 + 版本快照 | 追加 200 字节后覆盖率必须 < 1.0 |

四要件里，**③④ 是纯技术可判的**，做没做一目了然；**①② 是流程与治理问题**，只能靠「证据能对上人」来间接证明。这也是为什么本专题反复强调：**技术合规只覆盖一半，另一半在实名与意愿**。

::: danger 三类「自称合规」但站不住的做法
1. **「我们用的是某平台的证书，所以合规」**。平台证书只解决「签名值有效」；要件 ①② 要求「证书属于签署人专有且受其控制」，如果签署人只是点了平台页面上一个按钮、私钥在平台手里，那么平台就是签名人——这在很多场景下不成立。正确做法：个人证书由签署人持有（U 盾/手机证书/钱包），或使用平台托管但**有明确授权与审计**的模式，并在合同里写清。
2. **「我们有日志，所以可追溯」**。应用日志可以被运维改。要件 ③④ 要的是**密码学可验证**，不是「有人记了」。
3. **「PDF 上有签名图标」**。图标是外观，`/ByteRange` 才是事实。见[文档与签章](../SealDocument/index.md)。
:::

## 二、哪些文书不能走电子签

《电子签名法》第三条第二款明确列出不适用情形，这不是技术选择，而是**业务准入**：

| 不适用情形 | 举例 | 工程做法 |
| --- | --- | --- |
| 涉及婚姻、收养、继承等人身关系 | 婚前协议、收养协议、遗嘱 | 入口硬拦截，走线下/公证 |
| 涉及停止供水、供热、供气等公用事业服务 | 停水通知、断供确认 | 不走电子签 |
| 法律、行政法规规定不适用电子文书的其他情形 | 部分司法文书、特定行政许可文件 | 维护可配置清单，随法规更新 |

```python
# 准入检查：模板创建与合同发起两处都要过
BLOCKED = [
    ("marriage", "婚前协议"), ("adoption", "收养"), ("inheritance", "遗嘱/继承"),
    ("utility_cutoff", "停水停热停气"),
]

def assert_signable(template_tags: set[str], contract_type: str) -> None:
    hits = [name for tag, name in BLOCKED if tag in template_tags]
    if hits:
        raise PermissionError(f"该文书不适用电子签名: {hits}")
```

**两处都要过**的原因：模板可能被复用（同一个「协议模板」被改造成婚前协议），只在创建时检查会漏。

## 三、留存期限：三把尺子取最大

合同该存多久，取决于三件事同时成立的最长期限：

| 尺子 | 依据 | 典型期限 |
| --- | --- | --- |
| **诉讼时效** | 《民法典》第一百八十八条：普通诉讼时效 **3 年**；最长权利保护期 **20 年**（自权利受损之日起） | 3 年，特殊情况 20 年 |
| **会计档案** | 《会计档案管理办法》（财政部、国家档案局令第 79 号，2016-01-01 施行）：会计凭证、账簿 **30 年**；月/季/半年财务报告 **10 年**；**年度财务报告永久** | 30 年 / 永久 |
| **行业专项** | 例如金融、医疗、建设工程各有更长的留存要求（以行业规定为准） | 按行业 |

```sql
-- 留存到期日 = max(签署日 + 诉讼时效, 会计年度末 + 30 年, 行业期限)
create table retention_policy (
  contract_type   text primary key,
  legal_min_years int not null default 3,     -- 诉讼时效
  archive_years   int,                        -- 会计档案（null = 永久）
  industry_years  int,
  basis           text not null
);

create or replace view contract_retention as
select c.contract_id, c.contract_no,
       coalesce(v.signed_at, c.created_at) as anchor,
       greatest(
         coalesce(v.signed_at, c.created_at) + (p.legal_min_years || ' years')::interval,
         case when p.archive_years is null then 'infinity'::timestamptz
              else date_trunc('year', coalesce(v.signed_at, c.created_at)) + '1 year'::interval
                   + (p.archive_years || ' years')::interval end,
         case when p.industry_years is null then 'infinity'::timestamptz
              else coalesce(v.signed_at, c.created_at) + (p.industry_years || ' years')::interval end
       ) as expire_at
from contract c
join retention_policy p using (contract_type)
left join contract_version v on v.contract_id = c.contract_id and v.version = c.current_version;
```

三条容易算错的地方：

1. **会计档案的起算日是「会计年度终了后的第一天」**（办法第十四条），不是签署日。按签署日算会少存最多一年。
2. **「未结清的债权债务凭证不得销毁」**（办法第十九条）。合同已过 30 年但对方还欠钱，就不能删——留存策略必须能查「是否已结清」。
3. **永久保存的档案不能进「到期清理」任务**。用 `infinity` 表示而不是 `null`，避免 `null` 在比较时被当成「最小」。

::: warning 一条被忽略的规则
《会计档案管理办法》第八条、第九条对「仅以电子形式保存」设了六个条件（来源真实、系统能读、系统符合长期保管要求、能防篡改、有备份、不属于永久保存价值）。第九条进一步明确：**从外部接收的电子会计资料，附有符合《电子签名法》规定的电子签名的，可仅以电子形式归档**。这句话反过来读就是：**没有合规电子签名的外部文件，不能只留电子件**。
:::

## 四、删除权与证据留存：怎么同时成立

《个人信息保护法》要求「最小必要」与「可删除」，而合同要留存 30 年。两者不冲突的解法是**分层留存**：证据层不可删，个人信息层可脱敏。

| 数据 | 删除请求到来时 | 理由 |
| --- | --- | --- |
| 合同正文、签名值、时间戳 | **保留** | 证据，且不含多余个人信息 |
| 证件号明文 | 置空 | 可脱敏且不影响验证 |
| 证件号哈希 | 保留 | 用于「是不是同一个人」的比对 |
| 手机号明文 | 置空/掩码 | 通知已结束，无必要留存 |
| 人脸影像 | 早已删除（用后即删） | 从未长期保存 |
| 设备指纹 / IP 哈希 | 保留（哈希） | 用于异常行为回溯 |
| 意愿证据中的表单回放 | 删除 | 无举证价值 |

```sql
-- 一次删除请求的落地：只抹可读，不动证据
begin;
update party set id_no_enc = null, id_no_mask = '***',
                 phone_enc = null, phone_mask = null
where party_id = $1;
insert into contract_audit (contract_id, actor, action, detail)
values ($2, 'privacy_request', 'DESENSITIZE',
        jsonb_build_object('party_id', $1, 'fields', array['id_no','phone']));
commit;
```

**审计本身也要留**：谁在什么时候基于哪一条请求做了脱敏，是应对监管检查的第一份材料。

## 五、跨境：三件必须先确认的事

| 事项 | 为什么关键 | 工程检查 |
| --- | --- | --- |
| 存证/签署服务在哪个区域 | 合同与证据出境可能触发数据出境合规评估 | 查对象的存储区域与 TSA 的国别 |
| TSA 的证书是否被目标法域接受 | 中国诉讼用境外 TSA 的时间戳，证明力会被质疑 | 建立「法域 → 可用 TSA 列表」映射 |
| 跨境传输是否有合法路径 | 标准合同、认证、安全评估三条路径之一 | 传输清单 + 目的地 + 法律依据落档 |

工程上最实用的做法是**按法域分桶**：中国客户的合同与证据只落境内区域；欧盟客户用 EUDI/合格签名与欧盟境内 TSA；两者的链互不混。这样「跨境」问题在架构层就被消掉了，而不是留给合规团队逐单判断。

## 六、审计与访问：谁能看证据

证据系统的权限比业务系统更严，因为它存的是「能打赢官司的材料」：

| 角色 | 可读 | 可导出 | 可删 |
| --- | --- | --- | --- |
| 业务经办 | 本合同元数据 | 否 | 否 |
| 法务 | 全部 | 是（带水印 + 记链） | 否 |
| 客服 | 本合同状态 | 否 | 否 |
| 审计 | 全部（只读） | 是（记链） | 否 |
| DBA | 结构，不含正文 | 否 | 否（删需双人） |
| 系统 | 按服务账号最小权限 | 任务内 | 到期清理任务（双人审批） |

```sql
-- 导出必须留痕：谁、何时、导了哪些合同、用途
create table evidence_export_log (
  export_id   bigserial primary key,
  actor       text not null,
  purpose     text not null,
  contract_ids bigint[] not null,
  manifest_sha256 char(64) not null,
  chain_seq   bigint not null,            -- 对应链上的 EXPORT 事件
  created_at  timestamptz not null default now()
);
```

## 七、判据：`ESK-A` ~ `ESK-H`

| 判据 | 看什么现象 | 判成什么 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `ESK-A` | 四要件是否各有对应的工程对象与验证动作 | 有任何一条只有口头保证即不合格 | 按第一节的表格逐条落库 |
| `ESK-B` | 签署人证书主体是否与实名主体可对上 | 对不上即不合格 | 证书申请时绑定 `party.id_no_hash` |
| `ESK-C` | 不适用文书是否在「模板创建」与「合同发起」两处拦截 | 只拦一处即不合格 | 两处都调 `assert_signable` |
| `ESK-D` | 留存到期日是否取三把尺子的最大值，且会计档案按年度末起算 | 按签署日算即不合格 | 用 `contract_retention` 视图 |
| `ESK-E` | 未结清债权债务的合同是否被排除在到期清理之外 | 未排除即不合格 | 清理任务加 `settled = true` 条件 |
| `ESK-F` | 删除请求是否只脱敏不删证据 | 删证据即不合格 | 按第四节改写为脱敏 |
| `ESK-G` | 跨境场景是否按法域分桶存储 | 混存即不合格 | 存储桶与 TSA 按法域拆分 |
| `ESK-H` | 证据导出是否进链并留 `evidence_export_log` | 无留痕即不合格 | 导出时追加 `EXPORT` 事件 |

## 八、验证方式

```shell
# 1) 留存到期日：同为 2026-10-26 签署，三类合同各自到期
psql "$DSN" -c "select contract_no, anchor::date, expire_at::date
from contract_retention order by expire_at limit 5;"
```

预期输出：`expire_at` 明显晚于 `anchor` 至少 3 年；年度财务报告类合同应显示 `infinity`（或极大值），**不应该是 null**。

```shell
# 2) 不适用文书必须被拦
python3 - <<'PY'
BLOCKED = [("marriage","婚前协议"), ("inheritance","遗嘱/继承")]
def assert_signable(tags):
    hits = [n for t, n in BLOCKED if t in tags]
    if hits: raise PermissionError(f"该文书不适用电子签名: {hits}")
try:
    assert_signable({"marriage", "property"})
except PermissionError as e:
    print("blocked:", e)
PY
```

预期输出：`blocked: 该文书不适用电子签名: ['婚前协议']`。

```shell
# 3) 删除请求只抹可读
psql "$DSN" -c "select id_no_enc is null as enc_cleared, id_no_hash is not null as hash_kept
from party where party_id = 7;"
```

预期输出：`enc_cleared = t`、`hash_kept = t`。若 `hash_kept = f`，证据比对能力已被破坏。

```shell
# 4) 到期清理不能碰未结清合同
psql "$DSN" -c "select count(*) from contract_retention r
join contract c using (contract_id)
where r.expire_at < now() and c.amount_unsettled > 0;"
```

预期输出：该查询用于**预演**将被误删的数量。清理任务的 `where` 必须显式排除这些行——查询结果大于 0 说明清理条件写漏了。

```shell
# 5) 导出留痕
psql "$DSN" -c "select actor, purpose, cardinality(contract_ids) as n, chain_seq
from evidence_export_log order by export_id desc limit 3;"
```

预期输出：每行都有 `chain_seq`（> 0），且链上对应 seq 的事件类型是 `EXPORT`。

## 九、参考资料

- 《中华人民共和国电子签名法》（第三条不适用情形；第五条原件；第六条保存；第十三条四要件；第十四条效力）：<https://wap.miit.gov.cn/zwgk/zcwj/flfg/art/2022/art_4ed0e4a46946479c90a9e0f2c76a11ef.html>
- 《会计档案管理办法》（财政部、国家档案局令第 79 号，2016-01-01 施行）：<https://www.gov.cn/gongbao/content/2016/content_5041555.htm>
- 《中华人民共和国民法典》第一百八十八条（诉讼时效）：<https://www.gov.cn/xinwen/2020-06/01/content_5516649.htm>
- 《中华人民共和国个人信息保护法》（最小必要与删除权）：<https://www.gov.cn/xinwen/2021-08/20/content_5632486.htm>
- 《人民法院在线诉讼规则》第十六条至第十八条（电子数据真实性审查）：<https://www.court.gov.cn/fabu/xiangqing/309551.html>
- Regulation (EU) 2024/1183（eIDAS 2.0，跨境合格签名的认定基础）：<https://eur-lex.europa.eu/eli/reg/2024/1183/oj>
- 本库[隐私工程](../../../Others/PrivacyEngineering/index.md)（同意、最小化与删除权的通用模型）
