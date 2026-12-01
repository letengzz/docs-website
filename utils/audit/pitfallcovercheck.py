#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pitfallcovercheck.py — 巡检「每页有没有易错点与最佳实践」（第 143 项巡检）。

背景
----
`AGENTS.md` 第 5 节把「易错点与最佳实践」列为每页必备模块，并明确
「示例 + 易错点 + 验证不允许缺失」；第 4 节进一步规定了容器的分工：

    :::danger  易错点、必须注意的坑
    :::tip     建议、技巧、一句话总结
    :::warning 补充说明

既有巡检各管一段，但都在**已存在**的容器上做文章：

* `containercheck`（第 82 项）管语法层：开闭配对、未知类型、闭合冒号数；
* `dangerfixcheck`（第 79 项）只读 `:::danger` 的内容层：有没有列表、是否裸句；
* `containershapecheck`（第 134 项）管类型选错与嵌套；
* `tailcheck`（第 107 项）管页面末尾的「验证方式 + 参考资料」；
* `figurecovercheck`（第 136 项）管「这一页有没有图」。

**没有任何一道门在问「这一页到底有没有写易错点」**。页面通篇平铺直叙、
一个 `danger` 都没有时，上述五项全绿——它只是「读完不知道哪里会踩坑」。
本脚本补的正是这一道：页 → 容器 的**覆盖**，与 容器 → 内容 的内容层检查互补。

判据
----
  E0 ROOT_NOT_FOUND   根目录不存在
  E1 NO_PAGES         一个 index.md / *.md 都没扫到（活性，防路径写错全绿）
  E2 NO_SCAN          扫到了页面，但没有任何一页进入判定（防解析器整体失效）
  W1 NO_PITFALL       有 H2 正文页却没有任何 `:::danger`
  W2 NO_ADVICE        有 H2 正文页却没有任何 `:::tip` / `:::warning`
  W3 TOC_ONLY         纯目录页（只有 H1 + 列表、无 H2），按规范跳过，不要求容器

为什么全部只报 W
----------------
存量页面里有大量「概述页 / 目录页 / 参考资料汇编」本来就不需要易错点，
批量补 `:::danger` 只会制造「为配而配」的装饰块。本项的价值是把候选集
从全库几千页缩到「需要人看一眼的页」；**当天新写的页面必须零 W**，
存量 W 按日消化，与 `figurecovercheck` 的 W1 同一条纪律。

口径
----
1. 代码围栏内的 `:::danger` 不算（那通常是「教怎么写容器」的示例）；
2. 容器名只认小写 `danger` / `tip` / `warning`，`:::info`（背景版本）与
   `:::details`（折叠详情）不计入「建议」——它们不回答「怎么做更好」；
3. `::: danger 标题` 与 `:::danger` 两种写法都认；
4. 只扫 `*.md`，不扫 `public/` 与 `node_modules/`。

用法
----
  python3 utils/audit/pitfallcovercheck.py                 # 扫 docs/ 与 project/
  python3 utils/audit/pitfallcovercheck.py --root docs/Backend/MasterDataHub
  python3 utils/audit/pitfallcovercheck.py --selftest     # 16 条自测
"""
import argparse
import os
import re
import sys
import tempfile

FENCE = re.compile(r"^(?:`{3,}|~{3,})")
H2 = re.compile(r"^##\s+\S", re.M)
CONTAINER = re.compile(r"^:::\s*(danger|tip|warning|info|details)\b", re.M)
DANGER = re.compile(r"^:::\s*danger\b", re.M)
ADVICE = re.compile(r"^:::\s*(?:tip|warning)\b", re.M)


def body_lines(text):
    """返回剥掉围栏后的文本（围栏标记行本身也去掉）。"""
    out, inside = [], False
    for ln in text.splitlines():
        if FENCE.match(ln.strip()):
            inside = not inside
            continue
        if not inside:
            out.append(ln)
    return "\n".join(out)


def analyse(text):
    """返回 (has_h2, has_pitfall, has_advice)。"""
    body = body_lines(text)
    return (bool(H2.search(body)), bool(DANGER.search(body)), bool(ADVICE.search(body)))


def iter_md(root):
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in ("node_modules", ".git", "dist", "public")]
        for fn in files:
            if fn.endswith(".md"):
                yield os.path.join(base, fn)


def scan(root):
    """返回 (findings, stats)。findings 为 (level, code, path, detail) 列表。"""
    if not os.path.isdir(root):
        return [("E", "E0 ROOT_NOT_FOUND", root, "根目录不存在")], {}
    pages = list(iter_md(root))
    if not pages:
        return [("E", "E1 NO_PAGES", root, "没有扫到任何 .md 页面")], {"pages": 0}
    findings, scanned, toc = [], 0, 0
    w1 = w2 = 0
    for p in sorted(pages):
        try:
            text = open(p, encoding="utf-8").read()
        except (OSError, UnicodeDecodeError) as e:
            findings.append(("E", "E3 READ_FAIL", p, str(e)))
            continue
        has_h2, has_pit, has_adv = analyse(text)
        if not has_h2:
            toc += 1
            continue
        scanned += 1
        if not has_pit:
            w1 += 1
            findings.append(("W", "W1 NO_PITFALL", p, "有 H2 正文但没有 :::danger"))
        if not has_adv:
            w2 += 1
            findings.append(("W", "W2 NO_ADVICE", p, "有 H2 正文但没有 :::tip / :::warning"))
    if scanned == 0:
        findings.insert(0, ("E", "E2 NO_SCAN", root, "没有一页进入判定"))
    stats = {"pages": len(pages), "scanned": scanned, "toc_only": toc,
             "W1": w1, "W2": w2, "W3": toc}
    return findings, stats


def selftest():
    """16 条单元自测：直接断言 analyse() 的返回值。"""
    cases = [
        ("正常页有 danger 与 tip", "# T\n\n## A\n\n::: danger 坑\n别这样\n:::\n\n::: tip 建议\n这样更好\n:::\n", (True, True, True)),
        ("缺 danger", "# T\n\n## A\n\n::: tip 建议\n这样\n:::\n", (True, False, True)),
        ("缺 advice", "# T\n\n## A\n\n::: danger 坑\n别这样\n:::\n", (True, True, False)),
        ("两者都缺", "# T\n\n## A\n\n正文一段。\n", (True, False, False)),
        ("纯目录页无 H2", "# T\n\n- [A](a.md)\n- [B](b.md)\n", (False, False, False)),
        ("danger 在围栏内不算", "# T\n\n## A\n\n```md\n::: danger 示例\n:::\n```\n", (True, False, False)),
        ("tip 在围栏内不算", "# T\n\n## A\n\n```md\n::: tip 示例\n:::\n```\n::: danger 坑\n:::\n", (True, True, False)),
        ("带空格写法 ::: danger", "# T\n\n## A\n\n::: danger 坑\n:::\n::: warning 说明\n:::\n", (True, True, True)),
        ("不带空格 :::danger", "# T\n\n## A\n\n:::danger 坑\n:::\n:::tip 建议\n:::\n", (True, True, True)),
        ("tip 带标题", "# T\n\n## A\n\n::: tip 一句话理解\n内容\n:::\n::: danger 坑\n:::\n", (True, True, True)),
        ("warning 算建议", "# T\n\n## A\n\n::: warning 补充\n:::\n::: danger 坑\n:::\n", (True, True, True)),
        ("info 不算建议", "# T\n\n## A\n\n::: info 环境\n:::\n::: danger 坑\n:::\n", (True, True, False)),
        ("details 不算建议", "# T\n\n## A\n\n::: details 展开\n:::\n::: danger 坑\n:::\n", (True, True, False)),
        ("大写不认", "# T\n\n## A\n\n::: DANGER 坑\n:::\n::: TIP 建议\n:::\n", (True, False, False)),
        ("H3 不算 H2", "# T\n\n### 小节\n\n::: danger 坑\n:::\n", (False, True, False)),
        ("围栏内 H2 不算", "# T\n\n```md\n## 伪标题\n```\n\n::: danger 坑\n:::\n", (False, True, False)),
    ]
    ok = 0
    for i, (name, text, expect) in enumerate(cases, 1):
        got = analyse(text)
        good = got == expect
        ok += good
        if not good:
            print(f"  FAIL {i:02d} {name}: got={got} expect={expect}")
    print(f"selftest: {ok}/{len(cases)} PASS")
    # 活性用例：空目录与真实目录
    with tempfile.TemporaryDirectory() as d:
        f, _ = scan(d)
        assert any(c.startswith("E1") for _, c, _, _ in f), "空目录必须报 E1"
    f, _ = scan(os.path.join(os.path.dirname(__file__), "..", "..", "docs", "Backend", "MasterDataHub"))
    assert not any(c.startswith("E0") for _, c, _, _ in f), "真实目录不该报 E0"
    print("活性用例: 2/2 PASS")
    return ok == len(cases)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=None)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return 0 if selftest() else 1
    repo = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    roots = [args.root] if args.root else [os.path.join(repo, "docs"), os.path.join(repo, "project")]
    all_f, all_s = [], {"pages": 0, "scanned": 0, "toc_only": 0, "W1": 0, "W2": 0, "W3": 0}
    for r in roots:
        f, s = scan(r)
        all_f += f
        for k in all_s:
            all_s[k] += s.get(k, 0)
    e = [x for x in all_f if x[0] == "E"]
    w = [x for x in all_f if x[0] == "W"]
    for lvl, code, p, detail in e[:20]:
        print(f"{code} {p}: {detail}")
    if args.root:
        for lvl, code, p, detail in w[:40]:
            print(f"{code} {p}: {detail}")
    print(f"pages={all_s['pages']} scanned={all_s['scanned']} "
          f"toc_only={all_s['toc_only']} W1={all_s['W1']} W2={all_s['W2']} "
          f"合计 E={len(e)} W={len(w)}")
    print("RESULT " + ("OK" if not e else "FAIL"))
    return 1 if e else 0


if __name__ == "__main__":
    sys.exit(main())
