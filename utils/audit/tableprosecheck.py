#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""tableprosecheck.py —— 「同一页表格与正文的同一口径数字是否一致」巡检（第 155 项，第 284 天新立并结清）

动机
----
本库关于数字已有完整的门：countclaimcheck（条数）、tablesumcheck（表格合计）、
arithclaimcheck（手写算式）、ratiocheck（a/b=p%）、statsclaimcheck（采样口径）、
figureclaimcheck（图⇄正文）、crossclaimcheck（同专题跨页）。
但没有任何一道门问「**同一页里，表格里的数和正文里的数是不是同一个数**」。

这正是最常见的一种静默漂移：先写正文「净额 2,913」，再补表格时按旧稿填了
「2,910」；或者反过来改了表格、正文没跟上。页面渲染正常、链接有效、
跨页 crossclaimcheck 也全绿（因为它比的是不同页），读者在同一屏里就能看到两个数。

判据
----
  E0 ROOT_NOT_FOUND   根目录不存在
  E1 NO_PAGES         扫不到任何 Markdown（防解析器失效导致全绿）
  E2 READ_FAIL        文件读不出来
  W1 TABLE_PROSE_DRIFT 同一页同一行标签，表格数字与正文数字不一致
  N1~N3               文件数 / 表格数 / 已比对标签数

口径
----
1. 只认表格**首列**作标签，长度 2~24，且不是纯数字；
2. 正文里取「标签之后 20 字符内的**第一个**数字」，其余数字属于别的口径，不比；
3. 围栏内不算（那是示例），行内代码算（本库读数习惯用反引号包裹）；
4. 百分号数字跳过（比率口径归 ratiocheck）；
5. 千分位、Unicode 负号 − 与 ASCII - 按同一数值归一，保留两位小数；
6. 只报不改：改表格还是改正文是内容判断，脚本不替作者决定。
"""
import argparse, os, re, sys, tempfile, shutil

FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
SEP = re.compile(r"^\s*\|?[\s:\-|]+\|?\s*$")
NUM = re.compile(r"(?<![\w.])[-−+]?\d[\d,]*(?:\.\d+)?")
HEAD = re.compile(r"^#{1,6}\s")
CONTAINER = re.compile(r"^\s*:{3,}")
JUDGE = re.compile(r"^[A-Z]{2,5}-[A-H]$")
NUMERIC_HEADER = re.compile(r"读数|数值|金额|数量|条数|分钟|占比|比例|样本|计数|成本|时长|价格|倍|率|秒|元|℃|%|均值|峰值")


def strip_fences(lines):
    """把围栏整体换成等长空行，保留行号；行内代码只去反引号。"""
    out, inside = [], False
    for ln in lines:
        if FENCE.match(ln):
            inside = not inside
            out.append("")
            continue
        out.append("" if inside else ln.replace("`", ""))
    return out


def clean_label(cell):
    s = cell.strip()
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"[*_]", "", s).strip()
    s = re.sub(r"<[^>]+>", "", s).strip()
    return s


def norm_number(raw):
    if raw is None:
        return None
    t = raw.replace(",", "").replace("−", "-")
    try:
        return round(float(t), 2)
    except ValueError:
        return None


def first_number(text, limit=20):
    m = NUM.search(text[:limit])
    if not m:
        return None, None
    raw = m.group(0)
    # 百分数交给 ratiocheck
    tail = text[m.end():m.end() + 2]
    if tail.startswith("%") or tail.startswith("％"):
        return None, None
    return norm_number(raw), raw


def parse_tables(lines):
    """返回 {标签: set(数值)} 与表格数。"""
    table_labels, tables = {}, 0
    i, n = 0, len(lines)
    while i < n:
        if not lines[i].lstrip().startswith("|"):
            i += 1
            continue
        block = []
        while i < n and lines[i].lstrip().startswith("|"):
            block.append(lines[i])
            i += 1
        if len(block) < 3 or not SEP.match(block[1]):
            continue
        tables += 1
        header = [c.strip() for c in block[0].strip().strip("|").split("|")]
        for row in block[2:]:
            cells = [c.strip() for c in row.strip().strip("|").split("|")]
            if not cells or len(cells) != len(header):
                continue
            label = clean_label(cells[0])
            if not (2 <= len(label) <= 24) or NUM.fullmatch(label) or JUDGE.match(label):
                continue
            if label in ("合计", "小计", "总计", "平均", "说明", "备注"):
                continue
            vals = set()
            for idx, cell in enumerate(cells[1:], 1):
                if idx >= len(header) or not NUMERIC_HEADER.search(header[idx]):
                    continue
                v, _ = first_number(cell, len(cell))
                if v is not None:
                    vals.add(v)
            if vals:
                table_labels.setdefault(label, set()).update(vals)
    return table_labels, tables


def check_text(text, rel):
    lines = text.splitlines()
    clean = strip_fences(lines)
    labels, tables = parse_tables(clean)
    issues, compared = [], 0
    prose_idx = [i for i, ln in enumerate(clean)
                 if ln.strip().startswith("|") is False
                 and not HEAD.match(ln) and not CONTAINER.match(ln)]
    for label, vals in labels.items():
        for i in prose_idx:
            start = 0
            while True:
                pos = clean[i].find(label, start)
                if pos < 0:
                    break
                start = pos + len(label)
                gap = clean[i][pos + len(label):]
                m_adj = re.match(r"^[\s是为达约：:=]{0,3}", gap)
                if not m_adj or (gap and gap[0] not in " \t是为达约：:="):
                    continue
                v, raw = first_number(gap[m_adj.end():], 12)
                if v is None:
                    continue
                compared += 1
                if v not in vals:
                    issues.append((rel, i + 1, label, raw, sorted(vals)))
    return issues, tables, compared


def run(root):
    if not os.path.isdir(root):
        return 2, f"E0 ROOT_NOT_FOUND {root}"
    files, n_tables, n_cmp, issues = 0, 0, 0, []
    for base, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in ("node_modules", ".git", ".vitepress")]
        for name in names:
            if not name.endswith(".md"):
                continue
            p = os.path.join(base, name)
            try:
                text = open(p, encoding="utf-8").read()
            except Exception as e:
                return 2, f"E2 READ_FAIL {p}: {e}"
            files += 1
            iss, tb, cmp_ = check_text(text, os.path.relpath(p, root))
            issues.extend(iss)
            n_tables += tb
            n_cmp += cmp_
    if files == 0:
        return 2, f"E1 NO_PAGES {root}"
    out = []
    for rel, line, label, raw, vals in issues:
        out.append(f"W1 TABLE_PROSE_DRIFT {rel}:{line} label={label} prose={raw} table={vals}")
    out.append(f"files={files} tables={n_tables} compared={n_cmp} "
               f"W1={len(issues)} RESULT={'OK' if not issues else 'WARN'}")
    print("\n".join(out))
    return 0, "\n".join(out)


def selftest():
    passed = failed = 0

    def case(name, fn, expect_code, expect_token=None):
        nonlocal passed, failed
        d = tempfile.mkdtemp(prefix="tpcheck_")
        try:
            code, msg = fn(d)
            ok = code == expect_code and (expect_token is None or expect_token in msg)
            print(f"{'PASS' if ok else 'FAIL'} {name}: code={code} msg={msg.strip()}")
            if ok:
                passed += 1
            else:
                failed += 1
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def write(d, body, name="a.md"):
        with open(os.path.join(d, name), "w", encoding="utf-8") as f:
            f.write(body)

    case("E0 missing root", lambda d: run(os.path.join(d, "nope")), 2, "E0")
    case("E1 empty dir", lambda d: run(d), 2, "E1")
    case("matching", lambda d: (write(d, "| 口径 | 读数 |\n| --- | --- |\n| 净额 | 2,913.00 |\n\n净额是 2,913.00 元。\n"), run(d))[1], 0, "W1=0")
    case("drift", lambda d: (write(d, "| 口径 | 读数 |\n| --- | --- |\n| 净额 | 2,910.00 |\n\n净额是 2,913.00 元。\n"), run(d))[1], 0, "W1=1")
    case("fence ignored", lambda d: (write(d, "```text\n| 口径 | 读数 |\n| --- | --- |\n| 净额 | 2,910 |\n```\n"), run(d))[1], 0, "W1=0")
    case("inline code counted", lambda d: (write(d, "| 口径 | 读数 |\n| --- | --- |\n| 净额 | 2,913 |\n\n净额是 `2,913` 元。\n"), run(d))[1], 0, "W1=0")
    case("thousands equal", lambda d: (write(d, "| 口径 | 读数 |\n| --- | --- |\n| 金额 | 1,234.50 |\n\n金额 1234.5 元。\n"), run(d))[1], 0, "W1=0")
    case("unicode minus equal", lambda d: (write(d, "| 口径 | 读数 |\n| --- | --- |\n| 净额 | −93,572.39 |\n\n净额 −93,572.39 元。\n"), run(d))[1], 0, "W1=0")
    case("percent skipped", lambda d: (write(d, "| 口径 | 占比 |\n| --- | --- |\n| 争议 | 37.29% |\n\n争议占 37.30%。\n"), run(d))[1], 0, "W1=0")
    case("first number only", lambda d: (write(d, "| 口径 | 读数 |\n| --- | --- |\n| 净额 | 2,913 |\n\n净额 2,913 元，双向 190 元。\n"), run(d))[1], 0, "W1=0")
    case("total row skipped", lambda d: (write(d, "| 口径 | 读数 |\n| --- | --- |\n| 合计 | 999 |\n\n合计 1 元。\n"), run(d))[1], 0, "W1=0")
    def two_pages(d):
        write(d, "| 口径 | 读数 |\n| --- | --- |\n| 净额 | 10 |\n")
        write(d, "净额 11。", "b.md")
        return run(d)
    case("two pages", two_pages, 0, "W1=0")
    print(f"--selftest {passed}/{passed + failed} {'PASS' if failed == 0 else 'FAIL'}")
    return 0 if failed == 0 else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=".")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    code, msg = run(a.root)
    return code


if __name__ == "__main__":
    sys.exit(main())
