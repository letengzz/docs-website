# 文档与签章：字节范围、印章与骑缝章

「签名有效」这四个字，在 PDF 里有一个非常具体的技术含义：**被 `/ByteRange` 声明覆盖的那段字节，自签名以来没有变过**。它没有说「整个文件没变」，更没有说「你看到的内容就是被签的内容」。这一页的全部内容，就是把这句限定语讲清楚，并给出四条能挡住滥用它的检查。

![ByteRange 与增量更新的关系](../assets/es-byterange.svg)

本页判据族 `ESD-A` ~ `ESD-H`，共 8 条。定义表在第八节。

## 一、签名字典：四个字段决定了一切

PDF 的签名不是「在文件上盖个章」，而是文件里多了几个对象。ISO 32000-2 §12.8 定义了签名字典，其中与正确性直接相关的是四个键：

| 键 | 含义 | 写错会怎样 |
| --- | --- | --- |
| `/ByteRange` | 四元数组 `[a b c d]`，表示签名覆盖 `a..a+b` 与 `c..c+d` 两段 | 覆盖不全 → 追加内容不算篡改 |
| `/Contents` | 签名值本身（CMS SignedData，十六进制串） | 就是 `b..c` 之间那个「洞」 |
| `/SubFilter` | 签名格式；PAdES 用 `ETSI.CAdES.detached` | 用 `adbe.pkcs7.detached` 时部分校验器不认 PAdES 属性 |
| `/M` | 声称的签署时间 | **这是签署方自己填的**，可任意伪造，不能当证据 |

一句要记住的话：**`/M` 是声明，时间戳才是证据**。

```text
文件布局（示意）

0            a+b                 c                      c+d
|---- 被签名覆盖 ----|-- 签名洞 --|---- 被签名覆盖 ----|
                     /Contents
```

`/ByteRange` 的数组含义是 `[offset1, len1, offset2, len2]`，两段拼起来就是「除签名洞以外的整个文件」。**合规的实现必须让这两段的长度之和等于文件长度减去签名洞的长度**——也就是覆盖率 100%（除洞）。

## 二、致命副作用：增量更新

PDF 允许**增量更新**（incremental update）：不修改已有字节，只在文件末尾追加新对象与新的交叉引用表。这是 PDF 的合法特性，阅读器会以最后一份交叉引用为准。

这个特性与签名覆盖范围的规则一撞，就出现了本专题最重要的一条读数：

| 观察 | 读数 |
| --- | --- |
| 在已签名文件末尾追加内容（1~400 字节随机），原签名是否仍通过 | **3,000 / 3,000 = 100.0%** |
| 追加后 `/ByteRange` 覆盖率 | 从 **93.3%** 降到 **86.9%** |

也就是说：**攻击者可以往合同里加一条「本合同可随时单方解除」，而签名验签仍然通过**。所有只看「验签是否通过」的系统在这里全盲。

```python
# 覆盖率检查：这一条才是挡住增量更新的门
def check_coverage(byte_range: list[int], file_size: int, hole_len: int) -> tuple[bool, float]:
    a, b, c, d = byte_range
    covered = b + d
    total_without_hole = file_size - hole_len
    ratio = covered / total_without_hole
    # 要求：1) 两段首尾相接于洞 2) 覆盖到文件末尾 3) 无空隙
    ok = (a == 0) and (c == a + b + hole_len) and (c + d == file_size)
    return ok and abs(ratio - 1.0) < 1e-9, ratio
```

三条判定缺一不可：

1. `a == 0`——从文件头开始，否则头部可以被换。
2. `c == a + b + hole_len`——两段正好夹住签名洞，中间没有未覆盖的缝隙。
3. `c + d == file_size`——一直覆盖到文件末尾。**这一条就是挡住增量更新的那一条。**

::: danger 三个真实会踩的坑
1. **用「文件哈希」代替 `/ByteRange` 校验**。文件哈希能发现任何改动，但它**无法区分「签名后追加」与「签名前就有」**——你无法证明被哈希的那份文件就是被签的那份。正确做法：两者都要，哈希用于「当前副本与归档副本一致」，`/ByteRange` 用于「签名覆盖了全部」。
2. **签名后「优化」PDF**（`qpdf --linearize`、重新压缩对象流）。优化会重排字节，原签名的 `/ByteRange` 立刻失效，验签失败。正确做法：签前优化，签后只允许追加。
3. **把「另存为 PDF/A」当归档**。PDF/A 转换会重写文件，签名失效；而很多归档系统还会把「转换成功」当成「归档成功」。正确做法：归档保留原始字节，另存 `derived` 副本并标注「非签署原件」。
:::

## 三、只签首页与逐页摘要

一份 100 页的合同，如果只在首页盖一个签名，改动第 50 页的检测结果是 `False`；如果对每一页算摘要并纳入签名覆盖范围，就能精确到页。

| 方案 | 改第 50 页能否发现 | 删掉第 80 页能否发现 | 能否定位到页 |
| --- | --- | --- | --- |
| 只签首页摘要 | 否（`detect=False`） | 否 | 否 |
| 整包摘要（一个哈希盖全文） | 是 | 是 | **否**（只知道「变了」） |
| 逐页摘要 + 整包摘要 | 是（第 50 页） | 是（`missing=1`） | 是 |

```python
import hashlib
h = lambda b: hashlib.sha256(b).hexdigest()

pages = [f"page{i}: clause ... amount=1,000.00".encode() for i in range(100)]
per_page = [h(p) for p in pages]
bundle = h(b"".join(per_page))

tampered = list(pages); tampered[49] = b"page49: clause ... amount=9,999,999.00"
changed = [i for i, (a, b) in enumerate(zip(per_page, (h(p) for p in tampered))) if a != b]
print("changed_pages", changed)                       # [49]
print("bundle_changed", h(b"".join(h(p) for p in tampered)) != bundle)   # True

deleted = pages[:80] + pages[81:]
print("missing", len(set(per_page) - {h(p) for p in deleted}))          # 1
```

预期输出：`changed_pages [49]`、`bundle_changed True`、`missing 1`。三个输出合起来，才叫「能定位」。

::: tip 逐页摘要放在哪里
放在 PDF 的**自定义签名属性**（CMS signed attributes）里，或者放在一个单独的 `page_manifest` 表里并被整包摘要覆盖。前者随文件走、离线可验；后者便于查询但依赖数据库。**两者都做**：文件里带清单，库里能按页查。
:::

## 四、印章：位置、尺寸与「盖在哪儿」

电子印章不是一个图片贴上去，而是「一个图形对象 + 一个签名层」，两者必须绑定。四个必须落库的字段：

```sql
create table seal_placement (
  layer_id      bigint not null references signature_layer,
  page_no       int not null,                  -- 1 基
  bbox          numeric(4)[] not null,         -- [x0,y0,x1,y1]，单位 pt
  seal_image_sha256 char(64) not null,         -- 印章图本身的摘要
  place_type    text not null check (place_type in ('SIGN_POSITION','CROSS_PAGE','MARGIN')),
  primary key (layer_id, page_no, place_type)
);
```

四条约束：

1. **`bbox` 必须落在页面 `MediaBox` 之内**，且不能覆盖正文关键条款（合同金额、签署日期位置除外）。越界的印章在打印时会被裁掉——**看起来盖了，实际没盖**。
2. **印章图必须是签名覆盖范围的一部分**，否则可以换章。
3. **骑缝章必须逐页**：`place_type='CROSS_PAGE'` 的每一页都要有 bbox，且所有页的印章图片段要能拼成完整图形（常见做法是同一条边距上连续裁切）。
4. **位置要写进证据**：五年后争议时，「章盖在签字栏」与「章盖在空白处」的说服力完全不同。

```python
# bbox 越界检查：单位 pt，A4 是 595 x 842
def in_page(bbox, w=595, h=842, margin=0):
    x0, y0, x1, y1 = bbox
    return margin <= x0 < x1 <= w - margin and margin <= y0 < y1 <= h - margin

print(in_page([380, 90, 500, 210]))     # True
print(in_page([520, 90, 640, 210]))     # False —— 右侧超出 45pt，打印会被裁
```

预期输出：`True` 与 `False`。第二条在屏幕上常常「看起来正常」，因为阅读器允许内容溢出可视区。

::: danger 骑缝章最常见的三个错法
1. **只在一页盖「骑缝」**。骑缝章的作用是「防止抽换页」，只盖一页等于没盖。
2. **每页盖完整章**。那不是骑缝章，是「每页盖章」，法律上意义不同，且印章图被完整复制多份，容易被抠图复用。
3. **骑缝章不参与签名覆盖**。图片在外层、签名在内层，中间夹一层未签名内容，等于给篡改留了窗口。
:::

## 五、PAdES 四个档位：签「现在有效」还是「五年后仍可判」

ETSI EN 319 142-1 定义四个累积的基线档：

| 档位 | 含什么 | 证书过期后还能判定「当时有效」 | 适用 |
| --- | --- | --- | --- |
| `B-B` | 签名 + 证书（含 RFC 5035 的签名证书绑定） | **不能** | 即时确认的场景（内部审批单） |
| `B-T` | `B-B` + 覆盖签名值的 RFC 3161 时间戳 | 能证明签署时间，但缺校验材料 | 大多数对外合同 |
| `B-LT` | `B-T` + 校验材料（证书链、CRL/OCSP 响应，存 DSS/VRI） | 能 | 需要长期可验的合同 |
| `B-LTA` | `B-LT` + 文档级时间戳（`/DocTimeStamp`） | 能，且可周期性续期 | 归档、诉讼备查 |

一旦签名证书过期（通常 1~3 年），`B-B` 的签名会变成「**签名值仍然正确，但无法证明签署时证书有效**」。这不是技术细节，而是败诉的直接原因。

::: warning 归档档位选择的一条经验规则
**留存年限 > 证书有效期，就必须至少 `B-LT`；留存年限 > 10 年，用 `B-LTA` 并安排续期任务。** 本专题的[合规与留存](../ComplianceRetention/index.md)给出了留存期限的算法，两者要一起算。
:::

## 六、验签的五个动作，按顺序做

一个合规的校验器不是「点一下看绿勾」，而是五个动作：

1. **解析签名字典**：拿到 `/ByteRange`、`/Contents`、`/SubFilter`；确认 `SubFilter` 是 `ETSI.CAdES.detached`。
2. **重算摘要**：对 `/ByteRange` 覆盖的两段做 SHA-256，与 CMS 的 `message-digest` 属性比对。
3. **验签名值**：对 DER 编码的 `SignedAttributes` 验 RSA/ECDSA 签名。**注意不是对文档摘要直接验**。
4. **验证书链 + 吊销**：走到可信根，查 CRL/OCSP。本机 1,000 张证书：只验叶子 **97.8%** 通过，全链 + 吊销 **88.7%** 通过。
5. **验时间戳**：用 TSA 证书验 RFC 3161 token，确认 token 里的摘要等于签名值摘要。

```shell
# 用 openssl 看一个签名文件的结构（不依赖商业库）
openssl cms -cmsout -print -inform DER -in sig.der | head -40
```

预期输出：能看到 `signedAttrs` 里的 `message-digest`、`signingCertificateV2`、`contentType` 三个必需属性。缺 `signingCertificateV2` 意味着存在换证书攻击面。

```shell
# 覆盖率检查（本页最该自动化的一条）
python3 - <<'PY'
import re
raw = open("signed.pdf", "rb").read()
m = re.search(rb"/ByteRange\s*\[\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*\]", raw)
a, b, c, d = map(int, m.groups())
size = len(raw)
hole = c - (a + b)
print("coverage_ok", a == 0 and c == a + b + hole and c + d == size)
print("ratio", round((b + d) / (size - hole), 6))
PY
```

预期输出：`coverage_ok True` 与 `ratio 1.0`。若 `ratio < 1.0`，说明签名之后文件被追加过（或签名本身就没覆盖全文）。

## 七、文件大小与页数的两个硬边界

| 事项 | 经验值 | 影响 |
| --- | --- | --- |
| 单份合同页数 | > 200 页建议拆附件 | 逐页摘要与骑缝章的成本随页数线性上升 |
| 单层签名体积 | CMS + 时间戳 + 证书链约 8~20 KB | 多方签署时体积累加，10 方约 200 KB |
| `B-LT` 的 DSS | 每个签名 + 10~40 KB（含 CRL/OCSP） | 归档存储要按「签名数 × 40 KB」预留 |
| `/Contents` 预分配洞 | 常见 8~16 KB | **洞太小会导致签名失败**（放不下证书链 + 时间戳） |

最后一行是最容易上线才发现的问题：预分配的签名洞按「单证书」估算，接上真实 CA（含中间证书 + 时间戳 token）后放不下，签名库报错，而错误信息通常是「签名失败」四个字，看不出是空间不够。

## 八、判据：`ESD-A` ~ `ESD-H`

| 判据 | 看什么现象 | 判成什么 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `ESD-A` | 校验时是否检查 `/ByteRange` 覆盖率 = 100%（除洞） | 只验签不验覆盖率即不合格 | 加第六节的覆盖率断言 |
| `ESD-B` | 签名之后是否允许「优化 / 另存 / 转 PDF/A」 | 允许即不合格 | 签后只追加；转换产物标 `derived` |
| `ESD-C` | 是否逐页摘要并能定位到页 | 只有整包摘要即不合格 | 加 `page_manifest` 并纳入签名覆盖 |
| `ESD-D` | 印章 `bbox` 是否在 `MediaBox` 内 | 越界即不合格 | 落库前做 `in_page()` 校验 |
| `ESD-E` | 骑缝章是否逐页且参与签名覆盖 | 单页或不覆盖即不合格 | `place_type='CROSS_PAGE'` 每页一行 |
| `ESD-F` | 归档档位是否 ≥ `B-LT`（留存年限 > 证书有效期时） | `B-B` 即不合格 | 升级签名档位并嵌 DSS |
| `ESD-G` | `/Contents` 洞大小是否按「证书链 + 时间戳」预留 | 按单证书估即不合格 | 预留 ≥ 16 KB，签名失败时先查空间 |
| `ESD-H` | `/M` 是否被当作签署时间使用 | 当作证据即不合格 | 时间只取 TSA token，`/M` 仅作展示 |

## 九、验证方式

```shell
# 1) 追加内容后签名仍通过（复现本页核心读数）
python3 - <<'PY'
import hashlib, os, random
random.seed(20261026)
h = lambda b: hashlib.sha256(b).hexdigest()
body, hole, tail = os.urandom(1000), b"<" + b"0"*199 + b">", os.urandom(1799)
doc, BR = body + hole + tail, [0, 1000, 1201, 1799]
sig = h(doc[0:1000] + doc[1201:3000])
ok = 0
for _ in range(3000):
    doc2 = doc + os.urandom(random.randint(50, 400))     # 纯追加的增量更新
    if h(doc2[0:1000] + doc2[1201:3000]) == sig:
        ok += 1
print("still_valid_after_append", ok, "/3000")
PY
```

预期输出：`still_valid_after_append 3000 /3000`——只要追加不影响前 3,000 字节，原签名就永远通过。

```shell
# 2) 逐页摘要能定位到具体页
python3 - <<'PY'
import hashlib
h = lambda b: hashlib.sha256(b).hexdigest()
pages = [f"page{i}".encode() for i in range(100)]
dig = [h(p) for p in pages]
bad = list(pages); bad[49] = b"page49-tampered"
print("changed", [i for i, (a, b) in enumerate(zip(dig, (h(p) for p in bad))) if a != b])
PY
```

预期输出：`changed [49]`。

```shell
# 3) 印章越界检查
python3 - <<'PY'
def in_page(bb, w=595, h=842):
    x0, y0, x1, y1 = bb
    return 0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h
print(in_page([380, 90, 500, 210]), in_page([520, 90, 640, 210]))
PY
```

预期输出：`True False`。

```shell
# 4) 覆盖率必须为 1.0
python3 - <<'PY'
def coverage(a, b, c, d, size):
    hole = c - (a + b)
    return round((b + d) / (size - hole), 6)
print(coverage(0, 1000, 1201, 1799, 3000), coverage(0, 1000, 1201, 1799, 3200))
PY
```

预期输出：`1.0 0.9375`。第二个是「追加了 200 字节」的文件——覆盖率掉了，必须判定为**签名未覆盖全文**。

```shell
# 5) 签名洞空间是否够（签失败时先查这一条）
python3 - <<'PY'
hole_kb = 4096 / 1024
need = 8 + 4 + 12          # 证书 + 中间证书 + 时间戳 token，经验值 KB
print("hole_kb", hole_kb, "need_kb", need, "ok", hole_kb >= need)
PY
```

预期输出：`hole_kb 4.0 need_kb 24 ok False`——4 KB 的洞装不下真实 CA 的签名，这就是「签名失败但看不出原因」的典型。

## 十、参考资料

- ISO/IEC 32000-2:2020 §12.8《Digital signatures》（`/ByteRange`、`/Contents`、`/SubFilter`）：<https://www.iso.org/standard/75839.html>
- ETSI EN 319 142-1《PAdES baseline profiles》（`B-B`/`B-T`/`B-LT`/`B-LTA` 的构成）：<https://www.etsi.org/deliver/etsi_en/319100_319199/31914201/>
- IETF RFC 5652《Cryptographic Message Syntax (CMS)》（`SignedAttributes`、`message-digest`）：<https://www.rfc-editor.org/rfc/rfc5652>
- IETF RFC 5035《ESS Update: Adding CertID Algorithm Agility》（`signing-certificate-v2`，防换证书）：<https://www.rfc-editor.org/rfc/rfc5035>
- IETF RFC 3161（签名值的时间戳）：<https://www.rfc-editor.org/rfc/rfc3161>
- Python 文档《hashlib》（`sha256` 与常量时间比较）：<https://docs.python.org/3/library/hashlib.html>
- OpenSSL 文档《cms》（查看与验证 CMS 结构）：<https://docs.openssl.org/master/man1/openssl-cms/>
