# 实名与意愿：怎么证明「是他本人想签」

《电子签名法》第十三条的四条要件里，前两条最难：「签署时制作数据**属于签名人专有**」「签署时**仅由签名人控制**」。这两条不是密码学问题，而是**身份与意愿**问题——证书只能证明「这把私钥签了这份文件」，证明不了「私钥当时在谁手上」。

这一页把「证明是他本人想签」拆成三层：**身份有多强、意愿怎么表达、证据怎么留**。三层各有自己的失效方式，且**都不报错**。

![身份强度与意愿证据的三层](../assets/es-identity.svg)

本页判据族 `ESI-A` ~ `ESI-H`，共 8 条。定义表在第七节。

## 一、四层实名强度，按金额与风险选

「实名认证」不是一个是非题，而是一条阶梯。签一份 200 元的服务协议和签一份 2,000 万的担保合同，合格线的位置完全不同。

| 层级 | 做了什么 | 能证明到哪一步 | 典型误用 |
| --- | --- | --- | --- |
| **L0 无认证** | 只填姓名与手机号 | 有个联系方式 | 当「已实名」用于小额签约 |
| **L1 两要素** | 姓名 + 身份证号（校验位） | 号码格式对、与姓名在库内匹配过 | 身份证号可被穷举（校验位只挡输入错） |
| **L2 三/四要素** | 姓名 + 证件号 + 手机号（+ 银行卡） | 与运营商/银行登记信息一致 | 手机号是经办人号，实际签署人是法人 |
| **L3 生物特征** | 人脸活体 + 公安库比对 | 操作者与证件持有人为同一自然人 | 用照片/视频回放绕过（活体检测未做动作或深度检测） |
| **L4 证书 / 数字身份** | 个人 CA 证书、U 盾、EUDI 钱包 | 私钥受硬件保护，签署行为可归因 | 证书借给他人使用（专有性被破坏） |

**选型规则（本专题建议的默认线）：**

| 合同金额 | 建议下限 | 理由 |
| --- | --- | --- |
| < 1,000 元 | L1 + 短信意愿 | 争议成本高于合同金额 |
| 1,000 ~ 100,000 元 | L2 + 短信一次性凭证 | 需要证明「号码在本人手上」 |
| 100,000 ~ 1,000,000 元 | L3 + 人脸 + `B-T` 签名 | 需要生物特征级归因 |
| > 1,000,000 元 / 担保 / 抵押 | L4（硬件证书）+ `B-LT` | 需要「私钥专有」这一条站得住 |

::: danger 三个最常见的错配
1. **用 L1 签大额合同**。L1 只证明「这个身份证号存在且与姓名匹配」，而身份证号是**半公开信息**——很多场景里它出现在复印件、快递单、入职表上。用它签百万合同，等于用「知道你的身份证号」当授权。
2. **把「企业认证」当成「法定代表人签署」**。企业认证证明的是「这个企业存在 + 经办人有权代表」，而合同上的签署人必须是**法定代表人本人或有明确授权的代理人**。正确做法：`party_role` 里区分 `SIGNER` 与 `AGENT`，代理人必须挂授权文件。
3. **人脸只做「相似度通过」不做「活体」**。照片、视频回放、屏幕翻拍都能过相似度；没有活体检测的人脸，本质上是 L2。
:::

## 二、意愿：不是「点了同意」，是「对这份内容做了特定动作」

「意愿」在法律上要回答三件事：**同意的是什么、什么时候同意的、以什么方式表达的**。三者缺一，意愿就不成立。

| 要素 | 反例（不成立） | 正例（成立） | 落库字段 |
| --- | --- | --- | --- |
| **同意的是什么** | 弹窗「继续即表示同意《服务协议》」 | 展示合同全文 + 版本号，勾选「我已阅读并同意本协议（v3）」 | `contract_id` + `version` + `content_sha256` |
| **什么时候** | 应用服务器 `now()` | TSA token 的 `genTime` | `ts_time` + `ts_token` |
| **以什么方式** | 只记一个 `click` 事件 | 短信验证码（一次性）+ 人脸（可选）+ 手写签名图 | `method` + `evidence` |

```sql
-- 意愿证据：一次签署动作一行，不可更新
create table willingness_evidence (
  evidence_id     bigserial primary key,
  contract_id     bigint not null,
  version         int    not null,
  party_id        bigint not null,
  method          text not null check (method in ('SMS_OTP','FACE','PASSWORD','CERT_PIN','HANDWRITTEN')),
  otp_id          bigint,                  -- 指向一次性凭证
  content_sha256  char(64) not null,       -- 用户当时看到的内容摘要
  ua_hash         char(64),                -- 设备与 UA 的摘要（不存明文 UA）
  ip_hash         char(64),
  ts_token        bytea,
  ts_time         timestamptz,
  created_at      timestamptz not null default now()
);
create unique index uq_evidence_once on willingness_evidence (contract_id, version, party_id, method);
```

`content_sha256` 是这一页最容易被省掉的字段，也是「他到底同意了哪一版」的唯一答案。**展示页上的摘要与服务端 `contract_version.render_sha256` 必须相等**，不等就拒签。

## 三、一次性凭证：可重放就等于没有

短信验证码是「意愿」最常用的载体，也是最容易做成摆设的载体——只要**校验通过后没有作废**，同一串 6 位数字就能被无限次使用。

| 实现 | 同一码重复使用 1,000 次的通过次数 |
| --- | --- |
| 只比对码值（无一次性约束） | **1,000 / 1,000** |
| 校验后写 `used_at` 并清空码 | **1 / 1,000** |

```sql
-- 一次性凭证：用「条件更新」消耗，而不是「先查再比对」
create table otp_token (
  otp_id      bigserial primary key,
  subject     text not null,              -- 手机号 / 用户 ID 的哈希
  purpose     text not null,              -- SIGN:<contract_id>:<version>
  code_hash   char(64) not null,          -- 只存哈希
  attempts    int  not null default 0,
  expires_at  timestamptz not null,
  used_at     timestamptz,
  created_at  timestamptz not null default now()
);
create index idx_otp_lookup on otp_token (subject, purpose) where used_at is null;

-- 校验即消耗：影响 1 行才算成功
update otp_token
set used_at = now()
where otp_id = $1
  and used_at is null
  and expires_at > now()
  and attempts < 5
  and code_hash = $2
returning otp_id;
```

`purpose` 字段是防「跨场景重放」的关键：给合同 A 发的码不能用于合同 B。少了它，攻击者可以用「签一份 1 元协议」拿到的码去签「2,000 万担保」。

::: danger OTP 的四个经典缺陷
1. **比对用 `==` 而不是常量时间比较**。字符串比较在第一个不同字符处返回，理论上可被计时侧信道逐位猜出。用 `hmac.compare_digest`。
2. **不限制尝试次数**。6 位码是 100 万种可能，不限制尝试时穷举的期望次数约 **500,000** 次；限 5 次之后，单码被猜中的概率从 1 降到 5/1,000,000。
3. **过期时间用应用服务器时钟判断**。服务器时间可被回拨，`expires_at > now()` 可能永远成立。正确做法：到期时间用 `created_at + interval`，并且 `created_at` 由数据库写入。
4. **把验证码写在响应里**（测试遗留）。上线扫描的第一条规则就是「响应体里不得出现 4~8 位连续数字字段」。
:::

## 四、人脸：它证明什么、不证明什么

| 人脸方案 | 能证明 | 不能证明 | 成本 |
| --- | --- | --- | --- |
| 静态照比对 | 与证件照相似 | 是不是活人、是不是本人操作 | 低 |
| 动作活体（眨眼/摇头） | 眼前是活人 | 是不是被指挥着做动作 | 中 |
| 静默活体 + 深度检测 | 活人 + 非翻拍 | 极端 3D 面具 | 中高 |
| 活体 + 公安库比对 | 活人 + 与证件同一人 | 是否被胁迫（**任何方案都不能**） | 高 |

第四行那句「都不能」很重要：**胁迫签署是电子签的天然盲区**，法律上靠「显失公平」「重大误解」等事后救济，不靠技术。工程上能做的是留痕（签署时长异常短、IP 与常用地相距过远、同一设备短时间签多份）。

::: tip 人脸的三个工程细节
1. **比对分数要落库**，不只存「通过/不通过」。阈值调整后要能回溯「当时这个分数算不算过」。
2. **人脸影像不要长期保存**。多数合规口径要求「用后即删或加密留存最短必要时间」，只保留比对结果与哈希。
3. **失败重试要有上限并与 OTP 共用计数**。否则「人脸失败 3 次 → 换短信 → 短信失败 3 次」形成绕过路径。
:::

## 五、代理签署：三个主体，两份依据

企业合同最常见的真实形态：法人不亲自点，由经办人代签。这时证据链里有**三个主体**：

| 主体 | 证明什么 | 证据 |
| --- | --- | --- |
| 企业 | 合同相对方是谁 | 营业执照 + 统一社会信用代码 |
| 法定代表人 | 谁有权代表企业 | 工商登记信息（可查） |
| 经办人（代理人） | 谁实际操作了签署 | 授权委托书 + 经办人实名 + 意愿证据 |

```sql
-- 代理关系必须可追溯：谁代谁、依据是什么、有效期
create table signing_authority (
  authority_id  bigserial primary key,
  contract_id   bigint not null,
  agent_party   bigint not null references party,
  principal_party bigint not null references party,
  basis_type    text not null check (basis_type in ('LEGAL_REP','POA','EMPLOYMENT')),
  basis_file_key text,                      -- 授权委托书 / 在职证明
  basis_sha256  char(64),
  valid_from    date not null,
  valid_to      date,
  primary key (authority_id)
);
```

三条硬规定：

1. **`basis_type='LEGAL_REP'` 时，`agent_party` 必须等于工商登记的法定代表人**，且要落登记快照（工商信息会变）。
2. **`basis_type='POA'` 时必须有文件**，文件摘要进 `basis_sha256`，并纳入取证包。
3. **授权有效期必须覆盖签署日**（按 TSA 时间判），过期授权签的合同举证时会直接被质疑。

## 六、证据最小化：留得少，反而更有用

意愿证据里塞得越多，泄露面越大，且**多数字段在举证时用不上**。按「举证时真的会用到」筛一遍：

| 字段 | 举证时用到吗 | 建议 |
| --- | --- | --- |
| 姓名、证件号哈希 | 是（对上是哪个人） | 保留 |
| 手机号 | 是（证明凭证发到本人） | 保留哈希 + 掩码 |
| 设备指纹 / UA | 有时（证明是同一台设备） | 保留哈希 |
| IP | 有时（异常地点的线索） | 保留哈希，不存明文 |
| 人脸影像 | 极少 | 用后删除，只留结果与分数 |
| 完整表单回放 | 几乎不用 | 不存 |
| 短信码明文 | **绝不** | 只存哈希 |

```sql
-- 存储前的脱敏：只留哈希与掩码
select encode(sha256(('salt:' || phone)::bytea), 'hex') as phone_hash,
       overlay(phone placing '****' from 4 for 4) as phone_mask;
```

## 七、判据：`ESI-A` ~ `ESI-H`

| 判据 | 看什么现象 | 判成什么 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `ESI-A` | 实名层级是否与合同金额匹配（按第一节的线） | 低层级签大额即不合格 | 在发起签署时按金额卡层级 |
| `ESI-B` | 意愿证据是否记录 `content_sha256` 且等于版本摘要 | 缺失或不等即不合格 | 展示页回传 `version_id`，服务端比对 |
| `ESI-C` | OTP 校验是否「用后即焚」 | 可重放即不合格 | 条件更新 `set used_at`，按行数判定 |
| `ESI-D` | OTP 是否有 `purpose` 绑定合同与版本 | 无绑定即不合格 | 加 `purpose` 字段并在校验时匹配 |
| `ESI-E` | 验证码比对是否常量时间、是否有尝试上限 | 直接 `==` 或无上限即不合格 | `hmac.compare_digest` + `attempts` 计数 |
| `ESI-F` | 人脸是否落「分数 + 活体类型」，是否长期存影像 | 只存通过标记或长期存影像即不合格 | 落分数，影像用后即删 |
| `ESI-G` | 代理签署是否有 `signing_authority` 且授权期覆盖签署日 | 无授权文件即不合格 | 建授权表，按 TSA 时间校验有效期 |
| `ESI-H` | 证据表是否存了明文证件号 / 手机号 / 验证码 | 存明文即不合格 | 只存哈希与掩码 |

## 八、验证方式

```shell
# 1) 重放：无一次性约束 vs 有（本机读数 1000 vs 1）
python3 - <<'PY'
CODE = "482913"
def run(consume):
    st, ok = {"code": CODE, "used": None}, 0
    for _ in range(1000):
        if st["code"] == CODE and (not consume or st["used"] is None):
            ok += 1
            if consume:
                st["used"] = 1; st["code"] = None
    return ok
print("no_consume", run(False), "consume_once", run(True))
PY
```

预期输出：`no_consume 1000 consume_once 1`。

```shell
# 2) 一次性凭证的条件更新必须只影响 1 行
psql "$DSN" -c "select count(*) from (
  update otp_token set used_at = now()
  where otp_id = 42 and used_at is null and expires_at > now() returning 1
) t;"
```

预期输出：`1`（第一次）。把同一条语句在事务里连续跑两次，第二次必须是 `0`。

```shell
# 3) 尝试次数上限拦得住穷举
python3 - <<'PY'
import random
random.seed(20261026)
target = "482913"
hit = 0
for _ in range(1000):
    tries = 0
    while tries < 5:
        tries += 1
        if f"{random.randint(0, 999999):06d}" == target:
            hit += 1; break
print("hits_in_1000_sessions", hit, "expected_tries_unlimited", 10**6 // 2)
PY
```

预期输出：`hits_in_1000_sessions 0`（期望值 0.005 次），以及 `expected_tries_unlimited 500000`——不设上限时平均 50 万次就能撞上。

```shell
# 4) 意愿证据的内容摘要必须与版本摘要一致
psql "$DSN" -c "select e.evidence_id, e.content_sha256 = v.render_sha256 as ok
from willingness_evidence e join contract_version v using (contract_id, version)
where e.contract_id = 1;"
```

预期输出：所有行 `ok = t`。出现 `f` 说明用户看到的内容与签署的版本不是同一份——**这是最严重的一类缺陷**。

```shell
# 5) 代理授权期覆盖签署日
psql "$DSN" -c "select a.authority_id from signing_authority a
join signature_layer l on l.contract_id = a.contract_id
where l.ts_time::date not between a.valid_from and coalesce(a.valid_to, 'infinity');"
```

预期输出：0 行。有行说明「授权过期后仍签了字」。

## 九、参考资料

- 《中华人民共和国电子签名法》第十三条（专有、受控）、第十五条（失密告知义务）：<https://wap.miit.gov.cn/zwgk/zcwj/flfg/art/2022/art_4ed0e4a46946479c90a9e0f2c76a11ef.html>
- IETF RFC 6238《TOTP: Time-Based One-Time Password Algorithm》（一次性凭证的时间因子）：<https://www.rfc-editor.org/rfc/rfc6238>
- Python 文档《hmac》（`compare_digest` 常量时间比较）：<https://docs.python.org/3/library/hmac.html>
- ETSI TS 119 461《Policy and security requirements for trust service components providing identity proofing》（实名核验的分级要求）：<https://www.etsi.org/deliver/etsi_ts/119400_119499/119461/>
- `project/Complete/EventOrderHub/SupportSLA`（售后场景下的身份与工单绑定，可作为「窄场景」对照）
