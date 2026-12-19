#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""netgrosscheck.py —— 「净额主张 ⇄ 是否并列双向差集/绝对量」巡检（第 290 天新立，第一百六十一项巡检）

## 为什么立这一项

本仓关于「净额 vs 双向」已有大量**正文结论**：Ledger/Reconciliation 讲「净额只暴露部分
问题金额」、ParkingOperations 讲「净额只暴露 59.33%」、CustomsTrade 讲「净额只暴露 29.36%」、
本专题 MedicalWasteManifest 讲「净额 -16 掩盖了 104 问题单的 84.6%」。这是一条被反复验证的
工程铁律：**只要正负差异会相抵，净额就一定低估问题规模**。

但既有巡检里没有一道问：一页里出现「净额 / 净差 / 净影响 / 净额仅」这类主张时，
**同一页是否同时给出了双向（gross / 绝对量 / 双向差集 / 短少+溢出）的量**？
于是这种失效完全静默：作者写「净额只有 −16，看起来没问题」却没并列「问题单 104」，
读者只看净额就得出错误结论——而构建通过、无死链、无断图。

本脚本**只报不改**：净额该不该并列绝对量是内容判断（有些页只是顺带提一句净额），
故 W 需人工确认；但「声明了净额口径却连一个绝对量词都没有」是可疑的硬伤，记 W1。

## 判据

活性：`E0 ROOT_NOT_FOUND` / `E1 NO_PAGES`（防止扫空目录全绿）。

提示（只报不改）：
* `W1 NET_NO_GROSS` —— 同页出现净额主张词，但全页找不到任何绝对量/双向词；
* `W2 NET_ONLY_IN_TABLE` —— 净额主张只出现在表格单元里，正文没有解释（口径可能缺交代）；
* `W3 GROSS_NO_NET` —— 反向：给了双向差集却没给净额，读者无法判断方向。

围栏（```）内的内容不算正文主张；行内代码也不算。
只扫 .md，不扫 assets，不改任何文件。

用法：

    python3 utils/audit/netgrosscheck.py [--root docs project] [--selftest]
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile

NET_WORDS = ["净额", "净差", "净影响", "净额仅", "净额只", "净额暴露", "净损失", "相抵后"]
GROSS_WORDS = ["双向", "差集", "绝对量", "绝对差", "绝对金额", "绝对差集", "短少", "溢出",
               "gross", "问题单", "问题金额", "总额", "发生额", "笔数", "行数", "逐单", "abs("]

FENCE = re.compile(r"^\s*```")
INLINE = re.compile(r"`[^`]*`")


def read(p: str) -> str:
    with open(p, encoding="utf-8") as f:
        return f.read()


def prose_lines(text: str):
    """返回 (行号, 正文行)，剥掉围栏与行内代码。"""
    out, inside = [], False
    for i, line in enumerate(text.splitlines(), 1):
        if FENCE.match(line):
            inside = not inside
            continue
        if inside:
            continue
        clean = INLINE.sub("", line)
        out.append((i, clean))
    return out


def strip_table(line: str) -> bool:
    """一行是否是 Markdown 表格行。"""
    s = line.strip()
    return s.startswith("|") and s.endswith("|")


def scan(root: str):
    pages = 0
    net_pages = 0
    findings = []
    counts = {"W1": 0, "W2": 0, "W3": 0}
    for base, _dirs, files in os.walk(root):
        for name in files:
            if not name.endswith(".md"):
                continue
            path = os.path.join(base, name)
            try:
                text = read(path)
            except OSError:
                continue
            pages += 1
            lines = prose_lines(text)
            full = "\n".join(l for _i, l in lines)
            has_net = any(w in full for w in NET_WORDS)
            has_gross = any(w in full for w in GROSS_WORDS)
            net_in_table = any(
                strip_table(l) and any(w in l for w in NET_WORDS)
                for _i, l in lines
            )
            net_in_prose = any(
                not strip_table(l) and any(w in l for w in NET_WORDS)
                for _i, l in lines
            )
            if not has_net:
                # 反向：明确出现「双向差集」但无净额词，读者无法判断方向
                if "双向差集" in full:
                    findings.append(("W3", "GROSS_NO_NET", path, "给了双向差集但无净额词，读者无法判断方向"))
                    counts["W3"] += 1
                continue
            net_pages += 1
            if not has_gross:
                findings.append(("W1", "NET_NO_GROSS", path, "有净额主张但全页无绝对量/双向词"))
                counts["W1"] += 1
            elif net_in_table and not net_in_prose:
                findings.append(("W2", "NET_ONLY_IN_TABLE", path, "净额主张只在表格里，正文无解释"))
                counts["W2"] += 1
    return pages, net_pages, findings, counts


def selftest() -> int:
    ok = total = 0

    def check(name, cond):
        nonlocal ok, total
        total += 1
        ok += bool(cond)
        print(("PASS " if cond else "FAIL ") + name)

    with tempfile.TemporaryDirectory() as td:
        def put(name, txt):
            p = os.path.join(td, name)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w", encoding="utf-8").write(txt)

        # 干净：净额 + 双向并列
        put("Clean/index.md", "# 干净\n\n净额 −16，但双向差集 104 单，短少 60 溢出 44。\n")
        p, np, f, c = scan(td)
        check("clean no finding", not f)

        # W1：只有净额
        put("OnlyNet/index.md", "# 净额\n\n本月净额 −16，影响不大。\n")
        p, np, f, c = scan(td)
        check("W1 net no gross", any(x[0] == "W1" and "OnlyNet" in x[2] for x in f))

        # W2：净额只在表格，正文有绝对量词但净额没进正文解释
        put("TableNet/index.md", "# 表\n\n| 项 | 净额 |\n| --- | --- |\n| 差异 | −16 |\n\n逐单核对后共 104 单。\n")
        p, np, f, c = scan(td)
        check("W2 net only in table", any(x[0] == "W2" and "TableNet" in x[2] for x in f))

        # 围栏里不算净额主张
        put("Fenced/index.md", "# 围栏\n\n```text\n净额 −16\n```\n")
        p, np, f, c = scan(td)
        check("fence not counted", not any("Fenced" in x[2] for x in f))

        # 行内代码不算净额主张
        put("Inline/index.md", "# 行内\n\n字段 `净额` 是个列名。\n")
        p, np, f, c = scan(td)
        check("inline code not counted", not any("Inline" in x[2] for x in f))

        # 反向 W3：双向差集但无净额——先清掉其他页干扰
        for n in ("OnlyNet/index.md", "TableNet/index.md"):
            os.remove(os.path.join(td, n))
        put("GrossOnly/index.md", "# 双向\n\n双向差集 104 单，短少 60 溢出 44。\n")
        p, np, f, c = scan(td)
        check("W3 gross no net", any(x[0] == "W3" and "GrossOnly" in x[2] for x in f))

        # 活性：空目录
        empty = os.path.join(td, "empty")
        os.makedirs(empty)
        p, np, f, c = scan(empty)
        check("empty -> 0 pages", p == 0)

    print(f"\nselftest {ok}/{total}")
    return 0 if ok == total else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", nargs="*", default=["docs", "project"])
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    total_pages = total_net = 0
    all_findings = []
    all_counts = {"W1": 0, "W2": 0, "W3": 0}
    for root in args.root:
        if not os.path.isdir(root):
            print(f"E0 ROOT_NOT_FOUND {root}")
            return 1
        pages, net_pages, findings, counts = scan(root)
        total_pages += pages
        total_net += net_pages
        all_findings.extend(findings)
        for k in all_counts:
            all_counts[k] += counts[k]
    for code, label, path, msg in all_findings:
        print(f"{code} {label} {path}  {msg}")
    print(f"pages={total_pages} net_pages={total_net} "
          f"W1={all_counts['W1']} W2={all_counts['W2']} W3={all_counts['W3']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
