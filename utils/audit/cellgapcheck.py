#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cellgapcheck.py —— 表格数据行的空单元格巡检（第 128 项）。

为什么立这一项
--------------
本库的表格密度极高：分工表、读数表、参数表、判据表、对照表——它们的共同点是
**每一格都是一句判断**。而 `tablecheck`（第 73 项）只管「列数对不对」：

    E2 COLUMN_MISMATCH  数据行单元格数 ≠ 表头单元格数
    W2 EMPTY_HEADER     表头存在空单元格

它**不看数据行里的空格**。于是一张列数完美对齐、渲染毫无破绽的表格可以长这样：

    | 维度 | 本页讲什么 | 信贷侧讲什么 |
    | --- | --- | --- |
    | 确认口径 | 五步法 | 实际利率法 |
    | 计量基础 | 交易价格分摊 |  |
    | 合同余额 | 合同资产 | 应收利息 |

第三行最后一格是空的。渲染出来是一个干净的空白单元格，**读者分不清是「这里
确实没有对应物」还是「写的时候漏了」**——而这两种情况在文档里的处置完全相反
（前者该写 `—` 或 `N/A` 明说，后者该补内容）。构建绿、全部 127 项巡检绿。

与相邻巡检的分界
----------------
* `tablecheck`：列数与分隔行（结构）；
* `tablesumcheck`：表内数字与正文声称的合计一致（数值）；
* `judgecovercheck`：判据表在不在（覆盖）；
* 本项：**数据行里有没有漏填的格子**（内容完整性）。

判据
----
E0 ROOT_NOT_FOUND    根目录不存在
E1 NO_PAGES          一个 Markdown 都没枚举到（活性：拒绝在空样本上给全绿）
E2 EMPTY_CELL        数据行空单元格，且**该列 80% 以上的行都填了**（个别漏填）
W1 ROW_BLANK         一行里**所有**单元格都空（整行漏写或竖线错位）
W2 DASH_ONLY         单元格只有 `-` `—` `/` `N/A` `无` 这类占位（合法写法，只计数不逐条打印）
W3 COLUMN_HOLE       整列 100% 空（这一列没有存在意义）

口径：被真实语料打回三轮，记在这里防复发
----------------------------------------
**首版**把「数据行空单元格」一律判 `E2`，全库实测 **3,912 条**——绝大多数是打勾矩阵
里合法的空格。

**第二版**改成「该列 ≥ 一半的行有内容就算要填的」，全库降到 **49 条**，但逐条打开后
仍然过半是假阳性，而且假阳性有两种固定形状：

1. **首列分组延续**：同一类别下的多行，第一列只在组首写一次，后续行留空
   （`DB/DatabaseInternals/Executor` 的「类别」列、`Ops/ChangeManagement/Classification`
   的「维度」列）。这是刻意的视觉分行，不是漏填。
2. **可选备注列**：「备注 / 说明 / 注意 / 默认值 / 公式」这类列，本来就只有部分行有值，
   空着就是「没有备注」。

**第三版（现行）**：`E2` 只在「该列 **≥ 80%** 的行都有内容」时报——这时空格只有一个
解释，就是漏填；同时豁免「首列分组延续」（首列为空、上一行同列非空、本行其余列非空）。
另有 `W1`（整行全空）与 `W3`（整列全空）兜住两种结构性漏写。
**合计行豁免**：首列为「合计 / 小计 / 总计 / 平均」的行按排版留空，不是漏填
（`ObjectStorage/Practice` 的费用表、`VectorDatabase/HNSW` 的容量表都是这个形态）。
**版面网格豁免**：表头只有首格有内容（`| 保留关键字 | | | | | | |`）的表格整张跳过——
列没有语义，行末留白是铺排的自然结果（`Backend/DotNet/Basic` 的关键字网格）。

三轮之后全库 `E2=5 / W1=1 / W3=6`，逐条都能对上真实缺陷（其中 4 条是项目侧的「实测」
列整列为空——正好是本库「**实测列不能抄期望值**」那条纪律的违反）。

`W2`（占位符）只计数不逐条打印：本库用 `-` 表示「无」是合法写法，全库 900 多条，
逐条打印会把真缺陷淹掉。

用法
----
    python3 utils/audit/cellgapcheck.py [根目录]
    python3 utils/audit/cellgapcheck.py --selftest

退出码：0 = 无 E 级；1 = 有 E 级；2 = 用法错误。
"""
from __future__ import annotations

import os
import re
import sys
import tempfile

SKIP_DIRS = {"node_modules", ".git", ".vitepress", "dist", ".workbuddy", "assets"}
DELIM_RE = re.compile(r"^:?-+:?$")
FENCE_RE = re.compile(r"^\s{0,8}(`{3,}|~{3,})")
# 合法的「此处无值」写法：这些不算空，只计 W2
DASH_CELLS = {"-", "—", "–", "/", "n/a", "na", "无", "空", "不适用"}
# 合计行的首列：这类行的中间单元格按排版留空，不判漏填
TOTAL_RE = re.compile(r"^\**\s*(合计|小计|总计|共计|平均|total|subtotal)\s*\**$", re.I)


def split_row(line: str) -> list[str]:
    """按未转义的竖线切分单元格（口径与 tablecheck 一致）。"""
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    cells, buf, i = [], [], 0
    while i < len(s):
        ch = s[i]
        if ch == "\\" and i + 1 < len(s):
            buf.append(s[i:i + 2])
            i += 2
            continue
        if ch == "|":
            cells.append("".join(buf).strip())
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    cells.append("".join(buf).strip())
    return cells


def is_delim_row(line: str) -> bool:
    cells = split_row(line)
    return bool(cells) and all(DELIM_RE.match(c.replace(" ", "")) for c in cells if c) \
        and any(c for c in cells)


def iter_tables(lines: list[str]):
    """产出 (表头 cells, [(行号, cells), ...])，跳过围栏内。"""
    in_fence = False
    fence = ""
    i, n = 0, len(lines)
    while i < n:
        line = lines[i]
        m = FENCE_RE.match(line)
        if m:
            tok = m.group(1)
            if not in_fence:
                in_fence, fence = True, tok
            elif tok[0] == fence[0] and len(tok) >= len(fence):
                in_fence, fence = False, ""
            i += 1
            continue
        if in_fence:
            i += 1
            continue
        if line.strip().startswith("|") and i + 1 < n and is_delim_row(lines[i + 1]):
            header = split_row(line)
            rows = []
            j = i + 2
            while j < n and lines[j].strip().startswith("|"):
                rows.append((j + 1, split_row(lines[j])))
                j += 1
            yield header, rows
            i = j
            continue
        i += 1


def classify_cell(cell: str) -> str:
    """返回 empty / dash / filled。

    只剥「整体包裹」的定界符（成对反引号、成对加粗），**不做字符集剥离**：
    早版本用 `cell.strip("*_`")` 剥字符，把 `**` 这种单元格剥成了空串，
    于是 `| 15 | `**` | 幂运算 |` 被判成漏填（全库唯一的假阳性来自这里）。
    """
    t = cell.strip()
    if not t:
        return "empty"
    if len(t) >= 2 and t[0] == "`" and t[-1] == "`":
        t = t[1:-1].strip()
    if len(t) >= 4 and t.startswith("**") and t.endswith("**"):
        t = t[2:-2].strip()
    if not t:
        return "empty"
    if t.lower() in DASH_CELLS:
        return "dash"
    return "filled"


def scan_table(header: list[str], rows: list[tuple[int, list[str]]], path: str, out: list):
    if not rows:
        return
    # 版面网格：表头只有首格有内容，其余全空——列本身没有语义，
    # 这张表只是把一组长条目铺成多列（如 DotNet 的保留关键字网格），
    # 行末留白是铺排的自然结果，不是漏填。
    if all(not h.strip() for h in header[1:]):
        return
    ncol = len(header)
    col_state = []
    for c in range(ncol):
        kinds = [classify_cell(r[1][c]) if c < len(r[1]) else "empty" for r in rows]
        col_state.append(kinds)
    # 这一列是不是「几乎每行都要填」：80% 的行有内容
    col_must_fill = []
    for c in range(ncol):
        kinds = col_state[c]
        filled = sum(1 for k in kinds if k == "filled")
        col_must_fill.append(filled >= 0.8 * len(kinds))
        if filled == 0 and all(k == "empty" for k in kinds):
            out.append(("W3", path, rows[0][0],
                        f"第 {c + 1} 列（{header[c] or '空表头'}）整列空"))
    prev_head_cell = ""
    for ln, cells in rows:
        kinds = [classify_cell(x) for x in cells]
        # 合计行（小计 / 总计 / 平均）中间几格本来就空着：这是排版，不是漏填
        if cells and TOTAL_RE.search(cells[0]):
            prev_head_cell = ""
            continue
        if kinds and all(k == "empty" for k in kinds):
            out.append(("W1", path, ln, f"整行 {len(kinds)} 格全空（漏写或竖线错位）"))
            prev_head_cell = ""
            continue
        for c, kind in enumerate(kinds):
            if c == 0:
                # 首列分组延续：首列为空、上一行首列非空、本行其余列有内容
                if kind == "empty" and prev_head_cell and any(
                        k != "empty" for k in kinds[1:]):
                    continue
            if kind != "empty" or c >= ncol or not col_must_fill[c]:
                continue
            out.append(("E2", path, ln,
                        f"第 {c + 1} 列（{header[c]}）空单元格"))
        if kinds:
            prev_head_cell = cells[0].strip() or prev_head_cell
    for ln, cells in rows:
        for c, cell in enumerate(cells):
            if classify_cell(cell) == "dash":
                head = header[c] if c < len(header) else ""
                out.append(("W2", path, ln, f"第 {c + 1} 列（{head}）用占位符 `{cell}`"))


def scan_file(path: str) -> list[tuple[str, str, int, str]]:
    try:
        lines = open(path, encoding="utf-8").read().split("\n")
    except (OSError, UnicodeDecodeError):
        return []
    out: list[tuple[str, str, int, str]] = []
    for header, rows in iter_tables(lines):
        scan_table(header, rows, path, out)
    return out


def iter_markdown(root: str):
    for base in ("docs", "project"):
        top = os.path.join(root, base)
        if not os.path.isdir(top):
            continue
        for dirpath, dirnames, filenames in os.walk(top):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for fn in sorted(filenames):
                if fn.endswith(".md"):
                    yield os.path.join(dirpath, fn)


def run(root: str) -> int:
    if not os.path.isdir(root):
        print(f"E0 ROOT_NOT_FOUND {root}")
        return 1
    pages = list(iter_markdown(root))
    if not pages:
        print("E1 NO_PAGES")
        return 1
    e = w = n2 = 0
    for p in pages:
        for judge, path, ln, msg in scan_file(p):
            if judge == "W2":
                n2 += 1
                continue
            rel = os.path.relpath(path, root)
            print(f"{judge} {rel}:{ln} {msg}")
            if judge.startswith("E"):
                e += 1
            else:
                w += 1
    print(f"pages={len(pages)} E={e} W={w} W2_DASH={n2}")
    return 0 if e == 0 else 1


GOOD = (
    "# t\n\n"
    "| 维度 | A | B |\n| --- | --- | --- |\n| 一 | x | y |\n| 二 | p | q |\n\n"
    # 打勾矩阵：列稀疏，空格合法
    "| 能力 | 甲 | 乙 | 丙 |\n| --- | --- | --- | --- |\n"
    "| 读 | ✓ |  |  |\n| 写 |  | ✓ |  |\n| 删 |  |  | ✓ |\n\n"
    # 占位符是合法写法，只计 W2 不算 E
    "| 维度 | A | B |\n| --- | --- | --- |\n| 三 | — | y |\n| 四 | z | w |\n\n"
    # 围栏内的表格不扫
    "```md\n| a | b |\n| --- | --- |\n| 1 |  |\n```\n"
)

BAD = (
    "# t\n\n"
    # E2 两处：这两列 4/5 的行都有内容
    "| 维度 | 本页 | 信贷侧 |\n| --- | --- | --- |\n"
    "| 口径 | 五步法 | 实际利率法 |\n| 计量 | 分摊 | 成本 |\n"
    "| 余额 |  | 应收利息 |\n| 披露 | 收入分解 |  |\n| 收尾 | 结项 | 归档 |\n\n"
    # W3 整列空
    "| A | B | C |\n| --- | --- | --- |\n| 1 |  | 3 |\n| 2 |  | 4 |\n\n"
    # W1 整行全空（竖线错位）
    "| A | B | C |\n| --- | --- | --- |\n| 1 | 2 | 3 |\n|  |  |  |\n"
)


def selftest() -> int:
    with tempfile.TemporaryDirectory() as d:
        g, b = os.path.join(d, "good.md"), os.path.join(d, "bad.md")
        open(g, "w", encoding="utf-8").write(GOOD)
        open(b, "w", encoding="utf-8").write(BAD)
        good, bad = scan_file(g), scan_file(b)

    checks: list[tuple[str, bool]] = []
    checks.append(("good 无 E2/W1/W3",
                   not [x for x in good if x[0] in ("E2", "W1", "W3")]))
    checks.append(("good 占位符恰好 1 条 W2",
                   len([x for x in good if x[0] == "W2"]) == 1))
    checks.append(("good 打勾矩阵不报（稀疏列合法）",
                   not [x for x in good if x[0] == "E2"]))
    got = {x[0] for x in bad}
    checks.append(("bad 报 E2", "E2" in got))
    checks.append(("bad 报 W1（整行全空）", "W1" in got))
    checks.append(("bad 报 W3（整列全空）", "W3" in got))
    checks.append(("bad E2 恰好 2 条",
                   len([x for x in bad if x[0] == "E2"]) == 2))

    # 合计行豁免与版面网格豁免各一条
    with tempfile.TemporaryDirectory() as d:
        t1 = os.path.join(d, "total.md")
        open(t1, "w", encoding="utf-8").write(
            "# t\n\n| 项 | 计算 | 结果 |\n| --- | --- | --- |\n"
            "| a | 1+1 | 2 |\n| b | 2+2 | 4 |\n| **合计** |  | 6 |\n")
        checks.append(("合计行中间空格不报",
                       not [x for x in scan_file(t1) if x[0] == "E2"]))
        t2 = os.path.join(d, "grid.md")
        open(t2, "w", encoding="utf-8").write(
            "# t\n\n| 关键字 |  |  |\n| --- | --- | --- |\n"
            "| a | b | c |\n| d |  |  |\n")
        checks.append(("版面网格整张跳过", not scan_file(t2)))

    ok = all(ok_ for _, ok_ in checks)
    for name, ok_ in checks:
        if not ok_:
            print("FAIL:", name)
    print(f"selftest {sum(1 for _, o in checks if o)}/{len(checks)}", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--selftest" in args:
        sys.exit(selftest())
    if len(args) > 1:
        print("usage: cellgapcheck.py [root] | --selftest")
        sys.exit(2)
    sys.exit(run(args[0] if args else "."))
