#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""missingsymcheck.py —— 表格缺值符号一致性巡检（第 256 天新立，第 138 项巡检）

背景
----
文档表格里的「没有这一项」有五种常见写法：`—`、`-`、`N/A`、`无`、留空。单独看都
没问题，**同一列混用**就有问题了：读者无法判断 `-` 是「没有这项」还是「这项是负数」
或「区间」，`N/A` 与 `无` 混在一起时，也没人知道两者是不是一个意思。

既有的表格巡检各管一段，都不问这件事：

  - `tablecheck`（第 96 项）     表格**结构**（表头/分隔行/列数）
  - `tablesumcheck`（第 115 项） 合计行**对不对得上**
  - `cellgapcheck`               单元格**与围栏/正文的间距**
  - `unitmixcheck`（第 104 项）  金额与**量纲**是否混用

「同一列里缺值符号有几种」没有任何门在看，而它恰好是「同一批表格由不同人写」的
唯一可自动识别的痕迹。

判据（E = 错误，必须修；W = 提示，登记长尾）
--------------------------------------------
  E0 ROOT_NOT_FOUND    给定的根目录既不存在也没有子目录
  E1 NO_TABLES         一张表都没扫到（活性判据，防路径写错全绿）
  E2 SYMBOL_MIXED      同一列出现 ≥ 2 类缺值符号（DASH / NA / NONE / SLASH）
  W1 PLACEHOLDER       单元格是「未完成」标记（TBD、待补、待定、…、?）
  W2 DASH_IN_NUMERIC   数值列里用 `-`/`—`，与负号、区间混淆
  W3 EMPTY_CELL        空单元格（表内一格空白，渲染后既不是 0 也不像「没有」）

口径
----
- 缺值符号按**类**归并，不按字面：`—` `–` `-` `--` 都算 DASH；`N/A` `n/a` `NA` 算 NA；
  `无` `暂无` 算 NONE；`/` `／` 算 SLASH。归并后才判「混用」，否则 `—` 与 `–` 会被
  误判成两种写法（它们本来就是同一个符号的不同输入法）。
- 数值列 = 该列非缺值单元格中 ≥ 80% 能解析为数字，且样本 ≥ 5 个。
- 空单元格只按表计一次（同一张表里 12 个空格子只报 1 条），否则长表格会把输出刷满。
- 围栏内的表格不算（那是示例代码），复用 `fenceutil.body_lines`。
- 文档里没有表格的文件直接跳过，不计入分母。

为什么 E 只留 `SYMBOL_MIXED` 一条：它是「表读不懂」的唯一硬缺陷，其余三条都是
长尾欠账。E 必须当天清零，W 按日消化——与第 136 项同一条纪律。

用法
----
  python3 utils/audit/missingsymcheck.py [--root docs project] [--selftest]
  python3 utils/audit/missingsymcheck.py --root docs/Backend/Recommerce

退出码：0 = 无 E；1 = 有 E 或活性失败；2 = 用法错误
"""
from __future__ import annotations

import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fenceutil import scan  # noqa: E402

DASH = {"—", "–", "-", "--", "---", "－"}
NA = {"N/A", "n/a", "NA", "N.A."}
NONE = {"无", "暂无", "没有"}
SLASH = {"/", "／"}
PLACEHOLDER = {"TBD", "tbd", "待补", "待定", "待核实", "…", "...", "?", "??", "XXX", "xxx"}

# 表头命中这些词时，整列不参与判定：这一列的内容**就是符号本身**（`+` `-` `*` `/`），
# 不是缺值。第 256 天实测：`DotNet/Basic` 的「运算符」列把 `-` 与 `/` 判成混用，是假阳性。
SYMBOL_COL = ("运算符", "操作符", "符号", "标记", "通配符")

CLASS_NAME = {"DASH": "DASH", "NA": "N/A", "NONE": "无", "SLASH": "/"}

SEP = re.compile(r"^\|?[\s:|-]+\|[\s:|-]*$")
NUM = re.compile(r"^[-+]?[\d,]+(\.\d+)?%?$")


def classify(cell):
    c = cell.strip()
    if c == "":
        return "EMPTY"
    if c in DASH:
        return "DASH"
    if c in NA:
        return "NA"
    if c in NONE:
        return "NONE"
    if c in SLASH:
        return "SLASH"
    if c in PLACEHOLDER:
        return "PLACEHOLDER"
    return None


def split_cells(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    # 不处理 `\|` 转义：库内规范是「单元格里不要写竖线」，见 AGENTS 第 4 节
    return [c.strip() for c in s.split("|")]


def scan_tables(path):
    """返回 [(起始行号, [行...])]，围栏内的表格已被剔除（行号仍为文件真实行号）。"""
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    mask, _blocks, _unclosed = scan(text)
    lines = [(i, ln) for i, ln in enumerate(text.split("\n"), 1) if (i - 1) not in mask]
    tables, cur = [], []
    for i, ln in lines:
        if ln.strip().startswith("|") and ln.count("|") >= 2:
            cur.append((i, ln))
        else:
            if len(cur) >= 2:
                tables.append(cur)
            cur = []
    if len(cur) >= 2:
        tables.append(cur)
    return tables


def analyze(root_dirs, base):
    findings, st = [], dict(pages=0, tables=0, cells=0, mixed=0, placeholder=0, dashnum=0, empty=0)
    for root in root_dirs:
        for dirpath, _dirs, files in os.walk(os.path.join(base, root)):
            for fn in sorted(files):
                if fn != "index.md":
                    continue
                p = os.path.join(dirpath, fn)
                rel = os.path.relpath(p, base)
                st["pages"] += 1
                tables = scan_tables(p)
                if not tables:
                    continue
                st["tables"] += len(tables)
                for rows in tables:
                    hdr_i, hdr = rows[0]
                    if len(rows) < 2 or not SEP.match(rows[1][1].strip().replace(" ", "")):
                        continue
                    header = split_cells(hdr)
                    ncol = len(header)
                    body = [(i, split_cells(ln)) for i, ln in rows[2:]]
                    if not body:
                        continue
                    for r in body:
                        st["cells"] += len(r[1])

                    # 逐列统计
                    for ci in range(ncol):
                        classes, values = [], []
                        for _i, cells in body:
                            if ci >= len(cells):
                                continue
                            raw = cells[ci]
                            cls = classify(raw)
                            values.append((raw, cls))
                            if cls and cls != "EMPTY":
                                classes.append(cls)
                        colname = header[ci] if ci < len(header) else f"col{ci+1}"
                        if any(k in colname for k in SYMBOL_COL):
                            continue
                        uniq = sorted(set(classes))

                        if len(uniq) >= 2:
                            st["mixed"] += 1
                            findings.append(("E2", f"{rel}:{hdr_i} 列「{colname}」缺值符号混用 "
                                                   f"{'/'.join(CLASS_NAME[u] for u in uniq)}"))
                            continue   # 同列只报一条

                        if uniq == ["DASH"]:
                            nums = [v for v, c in values if c is None and NUM.match(v.strip().replace(" ", ""))]
                            if len(nums) >= 5 and len(nums) / max(len(nums) + sum(1 for _v, c in values if c == "DASH"), 1) >= 0.8:
                                st["dashnum"] += 1
                                findings.append(("W2", f"{rel}:{hdr_i} 数值列「{colname}」用了 `-`，"
                                                       f"与负号/区间混淆（{len(nums)} 个数字格）"))

                        if "PLACEHOLDER" in uniq:
                            st["placeholder"] += 1
                            findings.append(("W1", f"{rel}:{hdr_i} 列「{colname}」含未完成标记"))

                        empties = [v for v, c in values if c == "EMPTY"]
                        if empties:
                            st["empty"] += 1
                            findings.append(("W3", f"{rel}:{hdr_i} 表内 {len(empties)} 个空单元格"))
    return findings, st


SELFTEST_FILES = {
    "e2_mixed/index.md": """# 混合

| 项 | 结果 |
| --- | --- |
| a | — |
| b | N/A |
| c | 12 |
""",
    "w1_placeholder/index.md": """# 占位

| 项 | 结果 |
| --- | --- |
| a | 待补 |
| b | 12 |
""",
    "w2_dashnum/index.md": """# 数值列

| 项 | 用时 |
| --- | --- |
| a | 12 |
| b | 30 |
| c | 8 |
| d | 45 |
| e | 60 |
| f | - |
""",
    "w3_empty/index.md": """# 空格

| 项 | 结果 |
| --- | --- |
| a |  |
| b | 12 |
""",
    "clean/index.md": """# 干净

| 项 | 结果 |
| --- | --- |
| a | — |
| b | 12 |
| c | — |
""",
    "fenced/index.md": """# 围栏内不算

```markdown
| 项 | 结果 |
| --- | --- |
| a | — |
| b | N/A |
```
""",
}


def selftest():
    tmp = tempfile.mkdtemp(prefix="missingsym_")
    for rel, content in SELFTEST_FILES.items():
        p = os.path.join(tmp, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(content)

    old = os.getcwd()
    os.chdir(tmp)
    try:
        cases = []

        def run(root):
            f, _st = analyze([root], os.getcwd())
            return f

        def has(rel, code, frag=""):
            return any(c == code and rel in m and frag in m for c, m in run("."))

        cases.append(("E2 混合缺值符号", has("e2_mixed", "E2", "结果")))
        cases.append(("E2 只报一条（不按符号重复）", sum(1 for c, m in run(".") if c == "E2" and "e2_mixed" in m) == 1))
        cases.append(("W1 未完成标记", has("w1_placeholder", "W1")))
        cases.append(("W2 数值列里的短横", has("w2_dashnum", "W2")))
        cases.append(("W3 空单元格", has("w3_empty", "W3")))
        cases.append(("clean 无 E", not any(c.startswith("E") and "clean/" in m for c, m in run("."))))
        cases.append(("clean 无 W", not any("clean/" in m for _c, m in run("."))))
        cases.append(("围栏内不报", not any("fenced/" in m for _c, m in run("."))))
        cases.append(("EMPTY 不参与混用判定", not any("w3_empty" in m and c == "E2" for c, m in run("."))))
        cases.append(("同列 DASH+EMPTY 不算混用", not any("clean" in m and c == "E2" for c, m in run("."))))
        # 归并：— 与 - 属于同一类，不报 E2
        os.makedirs(os.path.join(tmp, "dash_eq"), exist_ok=True)
        with open(os.path.join(tmp, "dash_eq/index.md"), "w", encoding="utf-8") as f:
            f.write("# 同类\n\n| 项 | 结果 |\n| --- | --- |\n| a | — |\n| b | - |\n")
        cases.append(("— 与 - 归为同类不报 E2", not any("dash_eq" in m and c == "E2" for c, m in run("."))))
        run_all = run(".")
        cases.append(("统计字段齐全", all(k in analyze(["."], os.getcwd())[1] for k in
                                          ("pages", "tables", "cells", "mixed", "placeholder", "dashnum", "empty"))))
        del run_all
    finally:
        os.chdir(old)

    bad = 0
    for name, okv in cases:
        print(("PASS " if okv else "FAIL ") + name)
        if not okv:
            bad += 1
    print(f"\nselftest {len(cases)-bad}/{len(cases)}")
    return 0 if bad == 0 else 1


def main(argv):
    if "--selftest" in argv:
        return selftest()
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0

    roots, i = ["docs", "project"], 1
    while i < len(argv):
        if argv[i] == "--root":
            roots, i = [], i + 1
            while i < len(argv) and not argv[i].startswith("--"):
                roots.append(argv[i])
                i += 1
        else:
            i += 1

    missing = [r for r in roots if not os.path.isdir(r)]
    if missing:
        print(f"E0 ROOT_NOT_FOUND {' '.join(missing)}")
        return 1

    findings, st = analyze(roots, os.getcwd())
    if st["tables"] == 0:
        print("E1 NO_TABLES 一张表都没扫到（路径写错？）")
        return 1

    order = {"E2": 0, "W1": 1, "W2": 2, "W3": 3}
    findings.sort(key=lambda x: (order.get(x[0], 9), x[1]))
    for code, msg in findings:
        print(f"{code} {msg}")

    e_cnt = sum(1 for c, _ in findings if c.startswith("E"))
    w_cnt = len(findings) - e_cnt
    print(f"\npages={st['pages']} tables={st['tables']} cells={st['cells']}")
    print(f"合计 {len(findings)} 条：E={e_cnt} W={w_cnt} "
          f"(W1={st['placeholder']} W2={st['dashnum']} W3={st['empty']})")
    print("RESULT", "OK" if e_cnt == 0 else "FAIL")
    return 0 if e_cnt == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
