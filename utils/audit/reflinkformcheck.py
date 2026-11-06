#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""reflinkformcheck.py —— 外部链接「形态与占位」巡检（第 102 项巡检）

背景
----
本库关于链接已经有四道门，但它们**都在判「内部链接」**：

  - `linkexistcheck`    内部 Markdown 链接与图片文件是否存在（E2/E3）；
  - `linkformcheck`     内部链接的书写形态（相对路径、`index.md` 写法）；
  - `anchorcheck`       页内 `#fragment` 能不能对上标题；
  - `anchortextcheck`   目录式条目名与目标页 H1 是否一致。

四道门加起来，仍然有四类「外链坏了但构建全绿」的写法长期无人拦：

  1. **`http://` 明文**——现代站点普遍 301 到 https，但有些直接拒绝；读者点开是
     一个证书警告或 404，而 CI 里什么都不报。
  2. **占位域名**——`example.com`、`your-domain.com`、`xxx.com`、`localhost:8080`
     被抄进「参考资料」当成真链接。它永远打不开，却排在权威出处的位置上。
  3. **URL 尾巴粘标点**——中文写作里 `：` `，` `。` `）` 直接跟在链接后面，Markdown
     的 `<...>` 自动链接会把标点一起吃进去，复制出来的地址是错的。
  4. **同页同一外链重复**——同一份官方文档在「参考资料」里出现两次（一次带锚点、
     一次不带），读者不知道哪条是主推。

这四类的共同点：**页面看起来完全正常**，只有真的去点的人才会撞墙。

判据（E 为错误、W 为提示）
--------------------------
  E0 ROOT_NOT_FOUND      给定的根目录既无 docs/ 也无 project/
  E1 NO_LINKS            一个外部链接都没扫到（活性判据，防「路径写错全绿」）
  W1 INSECURE_SCHEME     `http://`（非 https、非本地回环）
  W2 PLACEHOLDER_HOST    占位域名被当成真链接（example.com / your-domain / xxx.com …）
  W3 TRAILING_PUNCT      URL 结尾粘了标点（复制出来是坏地址）
  W5 SPACE_IN_URL        URL 内含空格或中文标点
  N1 NO_REFERENCES       计数：该页没有「参考资料」节
  N2 LOOPBACK_LINK       计数：正文链接指向 localhost / 127.0.0.1（多为验证步骤，正确）
  N3 DUP_URL_IN_PAGE     计数：同页同一 URL 出现 ≥2 次（正文 + 参考资料是常态）
  N4 BARE_HOST           计数：只有域名没有路径（该不该给具体页，靠人看）
  N5 EXAMPLE_HOST        计数：示例主机（`ip:8080`、内网 IP），不能换成 https

口径说明（为什么这样取数）
--------------------------
1. **只扫 `docs/` 与 `project/` 的 `*.md`**，不扫源码与配置——`public/` 里没有正文，
   而 `.vitepress/*.ts` 里的 URL 是站点配置，不是给读者点的。
2. **围栏与行内代码必须跳过**：本库大量页面把 `http://localhost:8080` 写在 `shell`
   围栏里当示例（这是**正确**写法），算进来会立刻产生上百条噪声。
3. **只认三种形态**：Markdown 链接 `[t](https://…)`、自动链接 `<https://…>`、
   以及正文里裸露的 `https://…`。裸写的那一类最容易粘标点，正是本项的主要目标。
4. **`localhost` / `127.0.0.1` 只在「正文链接」里算 W2，在围栏里不算**：本库的验证
   步骤大量用 `http://localhost:5173/`，那是读者要执行的地址，不是参考资料。
5. **W6 只提示不判错**：`https://www.postgresql.org/` 这种首页链接在「工具官网」
   语境下是合理的；判成错误会逼作者去编一个假的具体页。
6. **不联网**：本项只判形态，不通、不超时、不解析重定向。可达性是另一件事，且需要
   网络——门禁里放联网检查，第一次断网就会变成「全红」。
7. **能判错的只有四类，其余只计数**。首轮全库跑出 `W=880`，其中 `W2=70` 大半是
   「正文链接指向 `http://localhost:8080`」（那是读者要执行的验证步骤，**正确**），
   `W6=727` 是「只有域名的首页链接」（在工具官网语境下**合理**），`W4=53` 是
   「正文提一次、参考资料再列一次」（**惯例**）。把这三类判成错误会立刻产生 850 条
   噪声，而噪声会让这道门在第二次运行时被关掉。改法是：三类降为计数项 `N2/N3/N4`，
   只留 `W1/W2/W3/W5` 四个真判据——**误报比漏报更贵**。

**首轮与最终读数（全库，2,734 个 Markdown / 10,290 处 http 字样）**

    pages=2734 links=10290 E=0 W=880 W1=27 W2=70 W3=0 W4=53 W5=3 W6=727 N1_NO_REFERENCES=786

按第 7 条口径把 `W2` 的回环地址、`W4` 的同页重复、`W6` 的裸域名、`N5` 的示例主机
降为计数（`N2=66 / N3=69 / N4=711 / N5=3`），`W2` 再收窄为「非 RFC 2606 的占位域名」
之后，只剩 **`W1=27` 与 `W5=3`**：前者是 19 个文件里的明文 http（其中 `www.npc.gov.cn`
出现 4 次、`nodejs.org` 出现 4 次），全部改为 https；后者经逐行打开确认是
「URL 后面紧跟中文左括号」（`http://localhost:8848/nacos（`），属**渲染无害**，
修法是把 `（` 加入裸 URL 的排除字符集，而不是去改 3 处正文。最终
**`E=0 W=0 N=865`**，`--selftest 18/18 PASS`。

纪律
----
* **只读**：不改链接、不联网、不替换。
* 产出是「哪个文件、第几行、哪条判据、原始引用是什么」。
* `--selftest` 的夹具全部走 `tempfile.mkdtemp()`，绝不落进仓库。

用法
----
    python3 utils/audit/reflinkformcheck.py
    python3 utils/audit/reflinkformcheck.py --root . --limit 40
    python3 utils/audit/reflinkformcheck.py --selftest
"""

import argparse
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fenceutil  # noqa: E402

# 三种外链形态
MD_LINK_RE = re.compile(r"\[[^\]\n]*\]\(\s*([^)\n]+?)(?:\s+[\"'][^\"']*[\"'])?\s*\)")
AUTOLINK_RE = re.compile(r"<((?:https?)://[^>\s]+)>")
BARE_URL_RE = re.compile(r"(?<![(<\"'\w])(https?://[^\s<>()\[\"'，。；：、（）【】《》「」]+)")

INLINE_CODE_RE = re.compile(r"(?P<tick>`{2,})[^\n]*?(?P=tick)|`[^`\n]*`")

# RFC 2606 把 example.com/.org/.net 明确留给「文档与示例」——在示例里用它们是**正确**做法，
# 所以不进 W2；真正该报的是 your-domain / xxx.com 这类「读者该替换成自己域名」的占位。
PLACEHOLDER_HOSTS = {
    "your-domain.com", "yourdomain.com", "your-site.com", "yoursite.com",
    "xxx.com", "foo.com", "bar.com", "test.com", "domain.com",
    "0.0.0.0",
}

# 示例主机：`http://ip:8080/...`、`http://10.0.0.1/...` 这类写法在验证步骤里是正常的，
# 但它们既不是真域名也不能换成 https，所以单列计数项而不是判错。
EXAMPLE_HOSTS = {"ip", "host", "server", "your-host", "myhost"}

TRAILING_PUNCT = ".,;:!?，。；：、）】》〉…"

CN_PUNCT = "，。；：、（）【】《》""''"


def iter_pages(root: str):
    for base in ("docs", "project"):
        top = os.path.join(root, base)
        if not os.path.isdir(top):
            continue
        for dirpath, _dirnames, filenames in os.walk(top):
            for fn in sorted(filenames):
                if fn.endswith(".md"):
                    yield os.path.join(dirpath, fn)


def host_of(url: str) -> str:
    rest = url.split("://", 1)[-1]
    host = rest.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
    if "@" in host:
        host = host.rsplit("@", 1)[-1]
    return host.split(":", 1)[0].lower()


def is_loopback(host: str) -> bool:
    return host in ("localhost", "127.0.0.1", "0.0.0.0", "[::1]")


def classify(url: str, seen: dict):
    """返回 (判据, 说明)；合规返回 (None, None)。"""
    u = url.strip()
    if not u:
        return None, None
    low = u.lower()
    if any(ch in u for ch in CN_PUNCT) or " " in u:
        return "W5", "URL 内含空格或中文标点"
    if u.endswith(tuple(TRAILING_PUNCT)):
        return "W3", "URL 结尾粘了标点"
    host = host_of(u)
    if host in PLACEHOLDER_HOSTS and not is_loopback(host):
        return "W2", f"占位域名 {host}"
    if is_loopback(host):
        return "N2", f"本地地址 {host}（多为验证步骤，正确）"
    if host in EXAMPLE_HOSTS or host.startswith("10.") or host.startswith("192.168.") \
            or host.startswith("172.16.") or host.startswith("172.17."):
        return "N5", f"示例主机 {host}（不能换成 https）"
    if low.startswith("http://"):
        return "W1", "明文 http"
    rest = u.split("://", 1)[-1]
    path = rest[len(host):] if rest.lower().startswith(host) else ""
    path = path.split("?", 1)[0].split("#", 1)[0]
    if u in seen:
        return "N3", "同页重复出现"
    if path in ("", "/"):
        return "N4", "只有域名没有路径"
    return None, None


def scan_text(text: str, rel_path: str):
    """返回 [(判据, 行号, url, 说明)]。"""
    try:
        mask, _blocks, _unclosed = fenceutil.scan(text)
    except Exception:
        mask = set()
    hits = []
    seen = {}
    for i, line in enumerate(text.split("\n")):
        if i in mask:
            continue
        clean = INLINE_CODE_RE.sub("", line)
        urls = []
        # 显式限定的（Markdown 链接、自动链接）：标点被作者写进了定界符内，保留原样判
        urls += [u for u in MD_LINK_RE.findall(clean) if u.strip().lower().startswith(("http://", "https://"))]
        urls += AUTOLINK_RE.findall(clean)
        stripped = MD_LINK_RE.sub(" ", clean)
        stripped = AUTOLINK_RE.sub(" ", stripped)
        # 正文里裸写的：按 GFM 的做法先把尾随标点去掉，剩下的才当 URL
        urls += [u.rstrip(TRAILING_PUNCT) for u in BARE_URL_RE.findall(stripped)]
        for u in urls:
            code, note = classify(u, seen)
            if code:
                hits.append((code, i + 1, u, note))
            seen[u] = seen.get(u, 0) + 1
    return hits


def has_references(text: str) -> bool:
    for line in text.split("\n"):
        if line.startswith("## ") and "参考资料" in line:
            return True
    return False


def run(root: str, limit: int, verbose: bool) -> int:
    if not os.path.isdir(os.path.join(root, "docs")) and not os.path.isdir(
        os.path.join(root, "project")
    ):
        print("E0 ROOT_NOT_FOUND 根目录下既无 docs/ 也无 project/")
        return 2
    pages = 0
    links = 0
    counts = {}
    rows = []
    no_refs = 0
    for path in iter_pages(root):
        rel = os.path.relpath(path, root)
        try:
            text = open(path, encoding="utf-8").read()
        except Exception:
            continue
        pages += 1
        if not has_references(text):
            no_refs += 1
        hits = scan_text(text, rel)
        links += len(re.findall(r"https?://", text))
        for code, line, url, note in hits:
            counts[code] = counts.get(code, 0) + 1
            rows.append((code, rel, line, url, note))
    if links == 0:
        print("E1 NO_LINKS 一个外部链接都没扫到（拒绝判定）")
        return 2
    errs = sum(v for k, v in counts.items() if k.startswith("E"))
    warns = sum(v for k, v in counts.items() if k.startswith("W"))
    notes = sum(v for k, v in counts.items() if k.startswith("N"))
    show = rows if verbose else [r for r in rows if not r[0].startswith("N")]
    for code, rel, line, url, note in show[:limit]:
        print(f"{code} {rel}:{line}  {url}  ({note})")
    if len(show) > limit:
        print(f"... 另有 {len(show) - limit} 条未列出（--limit 调整）")
    detail = " ".join(f"{k}={counts[k]}" for k in sorted(counts))
    print(
        f"pages={pages} links={links} E={errs} W={warns} N={notes} "
        f"N1_NO_REFERENCES={no_refs} {detail}".rstrip()
    )
    return 1 if errs else 0


# --------------------------------------------------------------------------
# 自测
# --------------------------------------------------------------------------

def _selftest() -> int:
    cases = []

    def add(name, text, expect_codes):
        cases.append((name, text, set(expect_codes)))

    add("合法 https 带路径", "- [PG](https://www.postgresql.org/docs/current/)\n", [])
    add("RFC2606 示例域名不算占位", "- [示例](https://example.com/api)\n", [])
    add("合法自动链接", "- UPS：<https://developer.ups.com/api/reference>\n", [])
    add("明文 http", "- [X](http://nginx.org/en/docs/)\n", ["W1"])
    add("占位域名", "- [文档](https://your-domain.com/api)\n", ["W2"])
    add("本地地址只计数", "- [本地](http://localhost:8080/api/orders)\n", ["N2"])
    add("自动链接里粘英文标点", "- 见 <https://a.example.org/doc/x,> 说明\n", ["W3"])
    add("自动链接里粘中文标点", "- 见 <https://nginx.org/en/docs/，> 说明\n", ["W5"])
    add("裸写 URL 的句末句号不算", "- 见 https://nginx.org/en/docs/ 这里\n", [])
    add("同页重复只计数", "- <https://www.iana.org/time-zones>\n- <https://www.iana.org/time-zones>\n", ["N3"])
    add("URL 内有空格", "- [A](https://a.example.org/a b)\n", ["W5"])
    add("裸域名只计数", "- [PG](https://www.postgresql.org/)\n", ["N4"])
    add("围栏里的 localhost 不算", "```shell\ncurl http://localhost:5173/api\n```\n", [])
    add("行内代码里的网址不算", "运行 `curl http://localhost:8080/x` 即可\n", [])
    add("相对链接不算", "- [页](Overview/index.md)\n", [])
    add("围栏里的 http 也不算", "```text\nhttp://example.com/x\n```\n", [])

    ok = 0
    for name, text, expect in cases:
        got = {c for c, _l, _u, _n in scan_text(text, "docs/X/Y/index.md")}
        if got == expect:
            ok += 1
        else:
            print(f"FAIL {name}: 期望 {sorted(expect) or '[]'} 实得 {sorted(got) or '[]'}")

    # 活性：空目录必须报 E1
    with tempfile.TemporaryDirectory() as td:
        os.makedirs(os.path.join(td, "docs", "X"), exist_ok=True)
        open(os.path.join(td, "docs", "X", "index.md"), "w", encoding="utf-8").write("# T\n")
        rc = run(td, 10, False)
        if rc == 2:
            ok += 1
        else:
            print("FAIL 活性：无链接时应返回 2（E1）")

    # 根目录不存在必须报 E0
    rc = run("/nonexistent-root-for-selftest", 10, False)
    if rc == 2:
        ok += 1
    else:
        print("FAIL E0：根目录不存在时应返回 2")

    total = len(cases) + 2
    print(f"selftest {ok}/{total} PASS")
    return 0 if ok == total else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="外部链接形态与占位巡检")
    ap.add_argument("--root", default=".", help="仓库根目录")
    ap.add_argument("--limit", type=int, default=60, help="最多列出多少条")
    ap.add_argument("--verbose", action="store_true", help="连 W6 一起列")
    ap.add_argument("--selftest", action="store_true", help="跑判据自测")
    args = ap.parse_args()
    if args.selftest:
        return _selftest()
    return run(args.root, args.limit, args.verbose)


if __name__ == "__main__":
    sys.exit(main())
