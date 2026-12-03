#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""figureclaimcheck.py — 「示意图里的数字是不是正文还说着的数」巡检（第 281 天新立并结清，第一百五十二项）

## 为什么立这一项

到今天为止，本库有一整族与「数字」有关的门：`countclaimcheck` 数条数、
`tablesumcheck` 核合计、`ratiocheck` 验 a/b=p%、`statsclaimcheck` 问有没有采样口径、
`figurecovercheck` 问每页有没有图、`svgtextfitcheck` 问字有没有出框。
**没有一道门问「图里写的那个数与这一页正文还一致吗」。**

图是先画的，正文是后改的：一次口径返工把 `64.26%` 改成 `68.31%`、把 `7,420` 改成
`7,600`，正文全改完了，SVG 里那行字还留在原处。渲染不报错、链接有效、所有数字门
全绿，读者看到的是一张**自证了旧结论的配图**。这类缺陷只在人眼逐张对照时出现。

本项做一件很窄的事：从 Markdown 页面引用的本地 SVG 的 `<text>` 里取「显著数字」
（千分位、五位以上整数、两位以上小数、百分数），检查同一串数字是否仍出现在这页正文里。
取不到就记 W，提醒人工确认；**不自动改正文，不把 W 当 E**。

## 判据

  E0 ROOT_NOT_FOUND   根目录不存在
  E1 NO_PAGES         扫到目录但没有 Markdown（活性：拒绝空集全绿）
  E2 READ_FAIL        引用的 SVG 读不出来 / XML 解析失败
  W1 NUMBER_ORPHAN    图中显著数字不在正文里
  W2 PERCENT_ORPHAN   图中百分数不在正文里
  N1 PAGES / N2 FIGURES / N3 TOKENS 计数

## 口径四条（全部来自首轮真实语料）

1. 只看**页面自己引用的 SVG**，按相对路径解析；外链图不归本项管。
2. 剥围栏与行内代码：示例里的数字不是本页声明。
3. 千分位与纯数字统一去掉逗号比较：`7,420` 与 `7420` 视为同一个数。
4. 四位年份（2026）不算显著数字（它在每页都出现，会刷屏）；两位小数与百分数才算。

用法：
  python3 utils/audit/figureclaimcheck.py                         # 全库 docs/ + project/
  python3 utils/audit/figureclaimcheck.py --root docs/Backend/Foo # 指定目录
  python3 utils/audit/figureclaimcheck.py --selftest              # 自测
退出码：0 = 无 E；1 = 有 E 或活性失败；2 = 用法错误
"""
from __future__ import annotations

import argparse, os, re, sys, tempfile, urllib.parse, xml.etree.ElementTree as ET

FENCE = re.compile(r"```.*?```", re.S)
INLINE = re.compile(r"`[^`]*`")
IMG = re.compile(r"!\[[^\]]*\]\(([^)]+\.svg)\)|<img\s+src=[\"']([^\"']+\.svg)[\"']", re.I)
TEXT = re.compile(r"<text\b[^>]*>(.*?)</text>", re.S | re.I)
NUM = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d{5,}(?:\.\d+)?|\d+\.\d{2,})(?![\w.])")
YEAR = re.compile(r"^(?:19|20)\d{2}$")


def strip_md(s: str) -> str:
    # 围栏整段剥掉（那是示例代码）；行内代码里既有读数也有示例，
    # 只剥「看起来像代码」的片段（含 = ; { } 或语句关键字），保留 `7,420` 这类读数。
    s = FENCE.sub(" ", s)
    def keep_reading(m):
        inner = m.group(0)
        return " " if re.search(r"[={};()]|SELECT|CREATE|def |import |PRAGMA", inner, re.I) else inner
    s = INLINE.sub(keep_reading, s)
    return re.sub(r"\]\([^)]*\)", "]", s)


def tokens(s: str) -> tuple[set[str], set[str]]:
    nums, pcts = set(), set()
    for m in NUM.finditer(s):
        raw = m.group(1)
        compact = raw.replace(",", "")
        if YEAR.match(compact):
            continue
        tail = s[m.end():m.end() + 1]
        if tail == "%":
            pcts.add(raw + "%")
        else:
            nums.add(compact)
    return nums, pcts


def scan(root: str) -> dict:
    out = dict(pages=0, figures=0, tokens=0, findings=[], errors=[], E=0, W1=0, W2=0)
    if not os.path.isdir(root):
        out["errors"].append(("E0", "ROOT_NOT_FOUND", root)); out["E"] = 1
        return out
    pages = []
    for dp, _, fs in os.walk(root):
        pages += [os.path.join(dp, f) for f in fs if f.endswith(".md")]
    if not pages:
        out["errors"].append(("E1", "NO_PAGES", root)); out["E"] = 1
        return out
    out["pages"] = len(pages)
    for page in sorted(pages):
        try:
            body = strip_md(open(page, encoding="utf-8").read())
        except OSError as e:
            out["errors"].append(("E2", "READ_FAIL", f"{page}: {e}")); out["E"] = 1
            continue
        body_nums, body_pcts = tokens(body)
        for m in IMG.finditer(open(page, encoding="utf-8").read()):
            rel = urllib.parse.unquote(m.group(1) or m.group(2))
            fig = os.path.normpath(os.path.join(os.path.dirname(page), rel.split("#")[0]))
            out["figures"] += 1
            try:
                raw = open(fig, encoding="utf-8").read()
                root_xml = ET.fromstring(raw)
            except (OSError, ET.ParseError) as e:
                out["errors"].append(("E2", "READ_FAIL", f"{fig}: {e}")); out["E"] = 1
                continue
            for node in root_xml.iter():
                if node.tag.rsplit("}", 1)[-1].lower() != "text":
                    continue
                txt = "".join(node.itertext())
                nums, pcts = tokens(txt)
                out["tokens"] += len(nums) + len(pcts)
                for n in sorted(nums):
                    if n not in body_nums:
                        out["findings"].append(("W1", "NUMBER_ORPHAN", page, rel, n)); out["W1"] += 1
                for p in sorted(pcts):
                    if p not in body_pcts:
                        out["findings"].append(("W2", "PERCENT_ORPHAN", page, rel, p)); out["W2"] += 1
    return out


def selftest() -> int:
    ok = 0
    with tempfile.TemporaryDirectory() as d:
        good_svg = '<svg xmlns="http://www.w3.org/2000/svg"><text>7,420 单 77.69%</text></svg>'
        bad_svg = '<svg xmlns="http://www.w3.org/2000/svg"><text>99,999 单 12.34%</text></svg>'
        open(os.path.join(d, "good.svg"), "w", encoding="utf-8").write(good_svg)
        open(os.path.join(d, "bad.svg"), "w", encoding="utf-8").write(bad_svg)
        open(os.path.join(d, "a.md"), "w", encoding="utf-8").write(
            "# A\n\n本机 7,420 单，占 77.69%。\n\n![g](good.svg)\n")
        open(os.path.join(d, "b.md"), "w", encoding="utf-8").write(
            "# B\n\n正文只说了一句。\n\n![b](bad.svg)\n")
        r = scan(d)
        empty = os.path.join(d, "empty")
        os.makedirs(empty, exist_ok=True)
        cases = [
            ("E0", scan(os.path.join(d, "nope"))["E"] == 1),
            ("E1", scan(empty)["E"] == 1),
            ("match-number", not any(x[0] == "W1" and "good.svg" in x[3] for x in r["findings"])),
            ("match-percent", not any(x[0] == "W2" and "good.svg" in x[3] for x in r["findings"])),
            ("orphan-number", any(x[0] == "W1" and x[4] == "99999" for x in r["findings"])),
            ("orphan-percent", any(x[0] == "W2" and x[4] == "12.34%" for x in r["findings"])),
            ("comma-normalized", tokens("7,420")[0] == {"7420"}),
            ("year-skipped", "2026" not in tokens("2026 年")[0]),
            ("decimal-kept", "0.7213" in tokens("α=0.7213")[0]),
            ("fence-stripped", not tokens(strip_md("```\n123456\n```"))[0]),
            ("inline-code-stripped", not tokens(strip_md("`SELECT 987654`"))[0]),
            ("inline-reading-kept", "987654" in tokens(strip_md("`987654`"))[0]),
            ("no-figures", scan(d)["figures"] == 2),
        ]
        for name, cond in cases:
            print(f"{name:20s} {'PASS' if cond else 'FAIL'}")
            ok += bool(cond)
    print(f"SELFTEST {ok} / {len(cases)} PASS")
    return 0 if ok == len(cases) else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=None)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    root = args.root
    if root is None:
        cwd = os.getcwd()
        roots = [os.path.join(cwd, "docs"), os.path.join(cwd, "project")]
        agg = dict(pages=0, figures=0, tokens=0, findings=[], errors=[], E=0, W1=0, W2=0)
        for r in roots:
            sub = scan(r)
            for k in ("pages", "figures", "tokens", "W1", "W2"):
                agg[k] += sub[k]
            agg["findings"] += sub["findings"]
            agg["errors"] += sub["errors"]
            agg["E"] = max(agg["E"], sub["E"])
        result = agg
    else:
        result = scan(root)
    print(f"pages={result['pages']} figures={result['figures']} tokens={result['tokens']} "
          f"E={result['E']} W1={result['W1']} W2={result['W2']}")
    for code, kind, *rest in result["errors"]:
        print(f"{code} {kind} {rest[0]}")
    for code, kind, page, rel, val in result["findings"][:40]:
        print(f"{code} {kind} {page} {rel} {val}")
    if len(result["findings"]) > 40:
        print(f"... {len(result['findings']) - 40} more")
    print("RESULT", "OK" if result["E"] == 0 else "FAIL")
    return 0 if result["E"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
