#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ratiocheck —— 「a / b（p%）」的百分数是否与分数自洽（第 142 项巡检）

本库最常见的定量句式是「429/500（85.80%）」「1,059/7,700（13.75%）」。
百分数是手写的，分数是抄的，两者对不上时**渲染后完全看不出来**：
读者不会拿计算器去验，而错的那一位小数会被下游引用好几轮。

判据：
  E0 ROOT_NOT_FOUND   根目录不存在
  E1 NO_CLAIMS        扫描范围内一条「a/b（p%）」都没有（口径失效的信号）
  E2 RATIO_MISMATCH   百分数与 a/b 的差超过容差（真错）
  E3 INVERTED         百分数等于 b/a 而不是 a/b（分子分母抄反了）
  W1 RATIO_ROUND      差在「一个末位单位」以内，但又不是正确四舍五入的结果
                      （多半是截断、或按别的位数舍入后再抄）
  W2 COMPLEMENT       百分数恰好等于 100 − a/b（写成了补数，需人工确认）
  W3 DIV_ZERO         分母为 0，分数无定义

判定顺序（顺序即优先级）：
  W3 分母为 0 → 跳过（真错）→ W2 补数 → E3 颠倒 → W1 一个末位单位 → E2

  「跳过」的容差是半个末位单位（0.5 ULP）：声明 13.75% 时 13.7532% 算对，
  因为 13.7532 正确舍入到两位小数就是 13.75。
  「W1」的容差是一个末位单位（1 ULP）：声明 25.01% 而实算 25.00% 时，
  差 0.01 正好一个 ULP，属「位数抄错」而非「数算错」，降级为警告。
  「E3」先于 E2 判：171/159（92.98%）里 92.98% 其实是 159/171，
  直接报「差 14.57」不如报「分子分母颠倒」有用。

用法：
  python3 utils/audit/ratiocheck.py                 # 全库
  python3 utils/audit/ratiocheck.py docs/Backend    # 指定目录
  python3 utils/audit/ratiocheck.py --selftest      # 自测
"""
import os
import re
import sys

ROOT_DEFAULT = "."
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
INLINE = re.compile(r"`[^`]*`")
# a / b（p%）—— 分隔符必须存在，否则 "3.98 / 4.04%" 这类区间会被误当成分数
CLAIM = re.compile(
    r"(?<![\d.])(\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"\s*/\s*"
    r"(\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"\s*[（(=＝]\s*"
    r"(\d{1,3}(?:\.\d+)?)\s*%"
)


def num(s):
    return float(s.replace(",", ""))


def ulp_of(declared_text):
    """声明值的一个末位单位（最小可分辨步长）"""
    d = len(declared_text.split(".")[1]) if "." in declared_text else 0
    return 10 ** -d


def tol_of(declared_text):
    """按声明的小数位数给容差：0.5 个末位单位（= 正确舍入的边界）"""
    return 0.5 * ulp_of(declared_text)


def strip_lines(text):
    """剥掉围栏代码块与行内代码，返回 [(行号, 文本)]"""
    out, in_fence = [], False
    for i, line in enumerate(text.splitlines(), 1):
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        out.append((i, INLINE.sub(lambda m: " " * len(m.group(0)), line)))
    return out


def check_text(text):
    """返回 ([(行号, 级别, 说明, 原文片段)], 扫到的断言条数)"""
    found = []
    nclaims = 0
    for lineno, line in strip_lines(text):
        for m in CLAIM.finditer(line):
            nclaims += 1
            a, b, p_txt = m.group(1), m.group(2), m.group(3)
            av, bv, pv = num(a), num(b), float(p_txt)
            snippet = m.group(0).strip()
            if bv == 0:
                found.append((lineno, "W3", "分母为 0", snippet))
                continue
            calc = av / bv * 100
            diff = abs(calc - pv)
            tol = tol_of(p_txt)
            ulp = ulp_of(p_txt)
            if diff <= tol + 1e-9:
                continue
            # 顺序决定分级：补数 > 颠倒 > 一个末位单位 > 真错
            if abs((100 - calc) - pv) <= tol + 1e-9:
                found.append((lineno, "W2", f"实算 {calc:.4f}%，声明像是补数 {pv}%", snippet))
            elif av and abs(bv / av * 100 - pv) <= tol + 1e-9:
                found.append((lineno, "E3", f"分子分母疑似颠倒：实算 {av}/{bv}={calc:.4f}%，倒过来 {bv}/{av}={bv / av * 100:.4f}% 才对", snippet))
            elif diff <= ulp + 1e-9:
                found.append((lineno, "W1", f"实算 {calc:.4f}% vs 声明 {pv}%（差 {diff:.4f}，一个末位单位内）", snippet))
            else:
                found.append((lineno, "E2", f"实算 {calc:.4f}% vs 声明 {pv}%（差 {diff:.4f}）", snippet))
    return found, nclaims


def iter_md(root):
    if os.path.isfile(root):
        yield root
        return
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in {".git", "node_modules", ".vitepress", ".workbuddy"}]
        for fn in filenames:
            if fn.endswith(".md"):
                yield os.path.join(dirpath, fn)


def run(root):
    if not os.path.exists(root):
        print(f"E0 ROOT_NOT_FOUND {root}")
        return 1
    pages = hits = nclaims = 0
    stat = {"E2": 0, "E3": 0, "W1": 0, "W2": 0, "W3": 0}
    for path in iter_md(root):
        with open(path, encoding="utf-8") as f:
            text = f.read()
        rows, nc = check_text(text)
        pages += 1
        nclaims += nc
        if rows:
            hits += 1
        for lineno, level, msg, snippet in rows:
            stat[level] = stat.get(level, 0) + 1
            print(f"{level} {path}:{lineno} {msg} :: {snippet}")
    print(f"pages={pages} claims={nclaims} hit_pages={hits} E2={stat['E2']} E3={stat['E3']} "
          f"W1={stat['W1']} W2={stat['W2']} W3={stat['W3']}")
    if pages and nclaims == 0:
        print("E1 NO_CLAIMS 一条都没扫到，口径可能失效")
        return 1
    return 0 if stat["E2"] == 0 and stat["E3"] == 0 else 2


CASES = [
    # (文本, 期望级别 或 None 表示不报)
    ("429/500（85.80%）", None),
    ("1,059/7,700（13.75%）", None),
    ("429/500（85.8%）", None),
    ("429/500（86.00%）", "E2"),
    ("1,059/7,700（13.751%）", "E2"),
    ("3,105/100,000（96.89%）", "W2"),
    ("100/0（50%）", "W3"),
    ("```\n429/500（1.00%）\n```", None),
    ("`429/500（1.00%）` 是行内代码", None),
    ("12/48（25.00%）", None),
    ("12/48（25.01%）", "W1"),
    ("7/2,199（0.32%）", None),
    ("5/3（166.67%）", None),
    ("583/3,000（19.43%）", None),
    ("583/3,000（19.4%）", None),
    ("583/3,000（19.5%）", "W1"),
    # 新增：颠倒 / 非断言区间
    ("171/159（92.98%）", "E3"),
    ("3.98 / 4.04% 之间", None),
    ("区间 5.06 / 3.65% 波动", None),
    ("0/48（0.00%）", None),
]


def selftest():
    ok = 0
    for text, expect in CASES:
        rows, _ = check_text(text)
        levels = [r[1] for r in rows]
        if expect is None:
            passed = not rows
        else:
            passed = expect in levels
        if passed:
            ok += 1
        else:
            print(f"FAIL case={text!r} expect={expect} got={levels}")
    print(f"selftest {ok}/{len(CASES)} PASS")
    return 0 if ok == len(CASES) else 1


if __name__ == "__main__":
    args = [a for a in sys.argv[1:]]
    if "--selftest" in args:
        sys.exit(selftest())
    target = args[0] if args else ROOT_DEFAULT
    sys.exit(run(target))
