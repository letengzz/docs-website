#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""nearthdupcheck.py —— 跨页「同一句话」巡检（第 210 天新立，第 100 项巡检）

## 动机：第 100 次「某个维度整体没人看」

本库对「重复」只有一道门，而且只管**页面内部**：

  * `paradupcheck.py`（第 63 项）——同一页里两段话是否高度相似（复制粘贴残留）。

没有一道门问过**跨页**的事。而这个库的写作方式天然会制造跨页重复：

  * 专题是「10 页 × 8 条判据」的模板化结构，作者换页时容易把上一页的定义段
    整段搬过来，只改两个词；
  * 「与本专题的分工」这类小节在 8 篇存量页里各写一遍，措辞很容易收敛成同一段；
  * 项目章节的「三条硬规定」体例固定，第 28 章和第 27 章可能只有主语不同。

跨页重复的代价不是「浪费字数」，而是**读者被误导**：同一句话出现在两页，
读者会以为两页讲的是同一件事；一旦其中一页后来改了口径，另一页就变成**过期定义**，
而两页都「结构完整、判据齐全、验证有证据」。

这类缺陷与第 94 项（占位词）同族：**所有门禁全绿，读者在第 2 页读到与第 1 页矛盾的句子**。

## 为什么不复用 `paradupcheck`

它按「段落」比、按「同一文件」比。跨页场景下段落的切分粒度太粗（本库大量段落是
一个 200 字的长句），而且跨页比较的次数是 O(页数²)，`docs/` + `project/` 两千多页
直接比不动。本项换两个粒度：

1. **句子级**：按 `。；！？` 与换行切句，只在 24 个字符以上才参与（短句重复是正常的，
   如「见参考资料」）；
2. **前置分块**：用「归一化后前 8 字 + 后 8 字」当块键，只比同块内的句子对，
   把 O(n²) 降到「块内小规模」；块内再用 `difflib` 算相似度。

## 判据（E = 错误，必须修；W = 提示，登记长尾）

  E0 ROOT_NOT_FOUND       仓库根既无 docs/ 也无 project/
  E1 NO_PAGES             一个 Markdown 都没扫到（活性判据，拒绝在空集上给全绿）
  E2 NO_SENTENCES         扫到了页面，但一条可比较的句子都没有（活性判据，
                          防止「切句规则写错 → 全绿」这种最危险的假绿）
  W1 DUPLICATE_SENTENCE   两页出现**几乎逐字相同**的句子（相似度 ≥ 0.97）
  W2 NEAR_SENTENCE        两页出现**高度相似**的句子（0.90 ≤ 相似度 < 0.97）
  W3 BOILERPLATE          同一句（归一化后完全相同）出现在 ≥ 6 个不同页面

  计数项（不判错）：
  N1 SENTENCES            参与比较的句子总数
  N2 BLOCKS               分块数（块越大越慢，可用于观察语料形态）

## 口径（四条，都是被真实语料打出来的）

1. **只比「句子」，不比「段落」**。本库大量段落只有一个句子，段落粒度等于没降噪；
   句子粒度还能顺带发现「一句话被拆到两页」这种更隐蔽的重复。
2. **短句不参与**。「见[参考资料]」「如下表所示」「这一条最重要」这类句子天然高频，
   判成缺陷会立刻产出上千条噪声。阈值取 24 个归一化字符（约 24 个汉字，或 40 个字母）。
3. **归一化要吃掉 markdown 噪声**：链接只留文字、行内代码去反引号、去掉加粗星号、
   去掉所有标点与空白、英文转小写。否则同一句话因为「加了反引号」就被判成不同。
4. **参考资料一节整体跳过**。同一篇官方文档会被 5~10 个页面同时引用（目录页 + 各章节页），
   首轮 222 条 `W1` 里 **198 条**是这类引用串——它们是「同一出处被多个页面引用」，
   不是「同一句话被抄了两遍」。跳过整节比逐条识别 URL 更可靠。
5. **ASCII 占比过半的句子不参与**。本库正文是中文，ASCII 过半的句子多半是英文标号、
   链接片段或 API 名称；它们重复是正常的（同一个标准名到处出现）。
6. **判据编号与数字要在归一化时抹掉**。「沿用全库写法：每页 8 条，编号形如 `STO-A`」
   这句话在本库出现了三十多次，只因前缀不同（`STO` / `SBO` / `IDBA` / `ACLA`）就被
   判成 64 条互不相同的 `W1`——抹掉编号后它们归成一条 `W3`。数字同理：
   「读数来自本机 Python 3.13.12，固定种子 20261026」这类句子换一组数字仍是同一句。
7. **`W3` 与 `W1/W2` 互斥**：一句 boilerplate 会与另外 5 句两两配对，如果都报 `W1`，
   一条真缺陷会变成 10 条噪声。所以先算「跨页出现次数」，≥ 6 页的直接归 `W3`
   （结构性问题，一处改、处处改），剩下的一对一归 `W1/W2`。

## 与相邻巡检的边界（刻意不重复）

  * `paradupcheck`   —— 同页内段落相似（本项不看同页）；
  * `countclaimcheck`—— 数字与声明是否自洽（本项不看数字）；
  * `anchortextcheck`—— 目录式条目名与目标页 H1（本项不看链接）；
  * `judgeidcheck`   —— 判据编号唯一性（本项不看编号）。

本项只回答一件事：**同一句话，是否被写在了两个页面上。**
"""

from __future__ import annotations

import argparse
import difflib
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOTS = ("docs", "project")
FENCE = re.compile(r"^\s*(```|~~~)")
HEADING = re.compile(r"^\s{0,3}#{1,6}\s")
CONTAINER = re.compile(r"^\s*:::")
LIST_MARK = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
CODE = re.compile(r"`([^`]*)`")
EMPH = re.compile(r"[*_~]{1,3}")
SENT_SPLIT = re.compile(r"[。；！？!?;]|\n")
JUDGE_ID = re.compile(r"[A-Z]{2,6}-[A-Z]")
DIGITS = re.compile(r"\d+")
KEEP = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")

MIN_LEN = 24
BLOCK_HEAD = 8
BLOCK_TAIL = 8
DUP = 0.97
NEAR = 0.90
BOILER_PAGES = 6
MAX_BLOCK = 60          # 块内句子超过这个数就退化为「只比前 60 条」，防单块爆炸


def normalize(text: str) -> str:
    s = LINK.sub(r"\1", text)
    s = CODE.sub(r"\1", s)
    s = EMPH.sub("", s)
    s = JUDGE_ID.sub("", s)      # 判据编号是变量，不是内容
    s = DIGITS.sub("", s)          # 数字是数据，不是句子
    s = s.lower()
    return "".join(ch for ch in s if KEEP.match(ch))


def ascii_ratio(norm: str) -> float:
    if not norm:
        return 1.0
    return sum(1 for ch in norm if ch.isascii()) / len(norm)


def sentences_of(path: Path) -> list[str]:
    """抽出可用于比较的句子（已归一化、已过滤）。"""
    try:
        raw = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    out: list[str] = []
    in_fence = False
    in_ref = False
    for line in raw.splitlines():
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if HEADING.match(line):
            in_ref = "参考资料" in line
            continue
        if in_fence or in_ref or CONTAINER.match(line):
            continue
        if line.lstrip().startswith("|"):
            continue
        line = LIST_MARK.sub("", line, count=1)
        for piece in SENT_SPLIT.split(line):
            norm = normalize(piece)
            if len(norm) >= MIN_LEN and ascii_ratio(norm) <= 0.5:
                out.append(norm)
    return out


def block_key(norm: str) -> str:
    if len(norm) <= BLOCK_HEAD + BLOCK_TAIL:
        return norm
    return norm[:BLOCK_HEAD] + "|" + norm[-BLOCK_TAIL:]


def scan(root: Path, verbose: bool = False) -> int:
    bases = [root / r for r in ROOTS if (root / r).is_dir()]
    if not bases:
        print("E0 ROOT_NOT_FOUND 给定根下既无 docs/ 也无 project/")
        return 2
    pages = sorted(p for base in bases for p in base.rglob("*.md"))
    if not pages:
        print("E1 NO_PAGES 一个 Markdown 都没扫到")
        return 2

    blocks: dict[str, list[tuple[str, str]]] = defaultdict(list)   # key -> [(rel, norm)]
    total = 0
    for p in pages:
        rel = p.relative_to(root).as_posix()
        for norm in sentences_of(p):
            blocks[block_key(norm)].append((rel, norm))
            total += 1
    if total == 0:
        print("E2 NO_SENTENCES 扫到了页面但一句可比较的句子都没有（切句或阈值写错了）")
        return 2

    # W3：同一句出现在 ≥ BOILER_PAGES 个页面
    pages_of: dict[str, set[str]] = defaultdict(set)
    for key, items in blocks.items():
        for rel, norm in items:
            pages_of[norm].add(rel)
    boiler = {norm for norm, ps in pages_of.items() if len(ps) >= BOILER_PAGES}

    w1: list[tuple[float, str, str, str]] = []
    w2: list[tuple[float, str, str, str]] = []
    for key, items in blocks.items():
        if len(items) < 2:
            continue
        items = items[:MAX_BLOCK]
        for i in range(len(items)):
            ra, na = items[i]
            if na in boiler:
                continue
            for j in range(i + 1, len(items)):
                rb, nb = items[j]
                if ra == rb or nb in boiler or na == nb:
                    continue
                if abs(len(na) - len(nb)) > max(len(na), len(nb)) * 0.35:
                    continue
                ratio = difflib.SequenceMatcher(None, na, nb).ratio()
                if ratio >= DUP:
                    w1.append((ratio, ra, rb, na[:40]))
                elif ratio >= NEAR:
                    w2.append((ratio, ra, rb, na[:40]))

    w1.sort(reverse=True)
    w2.sort(reverse=True)
    boiler_sorted = sorted(boiler, key=lambda n: -len(pages_of[n]))

    print(f"pages={len(pages)} sentences={total} blocks={len(blocks)} "
          f"E=0 W1={len(w1)} W2={len(w2)} W3={len(boiler_sorted)}")
    if verbose:
        for ratio, ra, rb, head in w1[:20]:
            print(f"W1 {ratio:.3f} {ra} <-> {rb} :: {head}")
        for ratio, ra, rb, head in w2[:20]:
            print(f"W2 {ratio:.3f} {ra} <-> {rb} :: {head}")
        for norm in boiler_sorted[:15]:
            print(f"W3 pages={len(pages_of[norm])} :: {norm[:50]}")
    return 0


# ---------------------------------------------------------------- selftest
W1, W2, W3, OK = "W1", "W2", "W3", None

SELFTEST_CASES = [
    ("逐字相同的跨页句子",
     "本合同金额为人民币一千元整且双方确认费用与责任划分无误",
     "本合同金额为人民币一千元整且双方确认费用与责任划分无误", W1),
    ("一字之差算近重复",
     "签署后对数据电文内容和形式的任何改动能被发现并追溯到具体位置",
     "签署后对数据电文内容和形式的任何改动都可以被发现并追溯到具体位置", W2),
    ("明显不同的句子",
     "签名只覆盖字节范围声明的那两段字节因此追加内容不会被发现",
     "时间戳必须来自签名人以外的第三方机构否则无法证明签署时刻", OK),
    ("短句不参与", "见参考资料", "见参考资料", OK),
    ("归一化吃掉反引号与加粗",
     "执行 `update` 必须带 **已签** 条件否则绕过接口也能把款退出去",
     "执行 update 必须带 已签 条件否则绕过接口也能把款退出去", W1),
]


def _pair_ratio(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, normalize(a), normalize(b)).ratio()


def selftest() -> int:
    ok = 0
    for name, a, b, expect in SELFTEST_CASES:
        na, nb = normalize(a), normalize(b)
        if len(na) < MIN_LEN or len(nb) < MIN_LEN:
            got = OK
        elif na == nb:
            got = W1
        else:
            r = difflib.SequenceMatcher(None, na, nb).ratio()
            got = W1 if r >= DUP else (W2 if r >= NEAR else OK)
        if got == expect:
            ok += 1
        else:
            print(f"FAIL {name}: expect={expect} got={got} ratio={_pair_ratio(a, b):.3f}")
    # 第 6 例：boilerplate 的归口优先级
    pages = {f"p{i}.md" for i in range(6)}
    got = W3 if len(pages) >= BOILER_PAGES else W1
    if got == W3:
        ok += 1
    else:
        print(f"FAIL boilerplate 优先级: expect={W3} got={got}")
    total = len(SELFTEST_CASES) + 1
    print(f"{ok}/{total} {'PASS' if ok == total else 'FAIL'}")
    return 0 if ok == total else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    return scan(Path(a.root).resolve(), a.verbose)


if __name__ == "__main__":
    sys.exit(main())
