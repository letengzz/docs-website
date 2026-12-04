#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""跨页关键读数漂移巡检（第 154 项，第 283 天新立并结清）

动机：本库关于「数字」已有 countclaimcheck(条数) / tablesumcheck(合计) /
ratiocheck(a/b=p%) / arithclaimcheck(算式) / figureclaimcheck(图⇄同页正文)，
但没有任何一道门问「同一专题里同一个口径读数，在不同页面是否写得一样」。
读数是抄的：目录页抄一遍、总览页 danger 抄一遍、对账页表格抄一遍、
FAQ 再抄一遍；改口径时只改两处，构建不报错、链接有效、
figureclaimcheck 逐页全绿，专题内部却自相矛盾。

判据：
  E0 ROOT_NOT_FOUND / E1 NO_PAGES / E2 READ_FAIL（活性，拒绝空集全绿）
  E3 LABEL_DRIFT   同一专题内同一「口径标签」后跟两个不同数值
  W1 NEAR_NUMBER   同标签的两个金额仅末 1~2 分不同（疑似抄错末位）
  W2 NO_CONTEXT    标签出现但右侧 60 字符内无数字（只聚合计数，不逐条输出）

只报不改：改哪个页面是内容判断，脚本不替作者决定。
"""
import argparse, os, re, sys, tempfile, shutil
from collections import defaultdict

FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
LABELS = [
    "净额", "双向绝对", "双向差", "应收合计", "实收合计",
    "表计脉冲", "人工抄表", "计费用量", "账单金额",
    "估抄率", "错位比例", "暴露比例",
    "多收", "少收", "多付", "分时反而省", "比一口价省", "比一口价贵",
]
# 同时认 ASCII 减号与 U+2212 减号（文档正文常用后者）
NUM = re.compile(r"[-−]?\d{1,3}(?:,\d{3})+(?:\.\d+)?|[-−]?\d+\.\d+%?|[-−]?\d+%")
WINDOW = 18
CONNECT = re.compile(r"^[\s为是达到达至占约只、，,（(：:的\\$−\\-]*")

def norm(s):
    """归一：U+2212→ASCII 减号、去千分位、数值统一 6 位，保留 % 后缀"""
    t = s.replace("−", "-").replace(",", "")
    pct = t.endswith("%")
    if pct: t = t[:-1]
    try:
        v = float(t)
    except ValueError:
        return s
    return f"{v:.6f}" + ("%" if pct else "")

def kind_of(s):
    """量纲分型：百分数 / 金额(含千分位或两位小数) / 计数。不同类型不互相比对。"""
    if s.endswith("%"): return "pct"
    if "," in s or "." in s: return "money"
    return "count"

def topic_of(path, root):
    rel = os.path.relpath(path, root).replace(os.sep, "/")
    parts = rel.split("/")
    if len(parts) < 3:
        return None
    return parts[0] + "/" + parts[1]

def extract(path):
    """返回 (pairs, no_context)；跳过围栏，行内代码里的数字读数保留"""
    pairs, noctx = [], 0
    infence = False
    try:
        lines = open(path, encoding="utf-8").read().splitlines()
    except Exception:
        return None, 0
    for ln in lines:
        if FENCE.match(ln):
            infence = not infence
            continue
        if infence or not ln.strip():
            continue
        txt = re.sub(r"\]\([^)]*\)", "]", ln)   # 去掉链接 URL，保留文字
        for label in LABELS:
            start = 0
            while True:
                i = txt.find(label, start)
                if i < 0: break
                tail = txt[i+len(label): i+len(label)+WINDOW]
                # 只允许连接词/标点前缀，防止「净额只暴露 34.74%」「净额 −93,572.39（−0.772%）」混抓
                lead = CONNECT.match(tail)
                rest = tail[lead.end():] if lead else tail
                m = NUM.match(rest)
                if m:
                    pairs.append((label, m.group(0)))
                else:
                    noctx += 1
                start = i + len(label)
    return pairs, noctx

def near(a, b):
    """两个金额仅末 1~2 分不同：同为千分位两位小数、整数部分相同"""
    if "," not in a or "," not in b or "." not in a or "." not in b:
        return False
    na, nb = norm(a), norm(b)
    if na.endswith("%") or nb.endswith("%"):
        return False
    try:
        va, vb = float(na), float(nb)
    except ValueError:
        return False
    diff = abs(va - vb)
    if diff < 1e-9 or diff > 0.09:
        return False
    return int(abs(va)) == int(abs(vb))

def scan(root):
    findings = []
    if not os.path.isdir(root):
        return ["E0 ROOT_NOT_FOUND: " + root], {}
    pages = []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in ("node_modules", ".git", ".vitepress")]
        for f in fn:
            if f.endswith(".md"):
                pages.append(os.path.join(dp, f))
    if not pages:
        return ["E1 NO_PAGES: 范围内没有 md 页面"], {}
    by_topic = defaultdict(lambda: defaultdict(set))
    nread = noctx = 0
    for p in pages:
        pairs, nc = extract(p)
        if pairs is None:
            findings.append("E2 READ_FAIL: " + p)
            continue
        nread += 1
        noctx += nc
        t = topic_of(p, root)
        if not t:
            continue
        for label, num in pairs:
            key = label + "|" + kind_of(num)
            by_topic[t][key].add((num, os.path.relpath(p, root)))
    stats = dict(pages=len(pages), read=nread, topics=len(by_topic), no_context=noctx)
    for topic, labels in sorted(by_topic.items()):
        for key, pairs in sorted(labels.items()):
            label = key.split("|")[0]
            vals = defaultdict(set)
            for num, page in pairs:
                vals[norm(num)].add(page)
            if len(vals) > 1:
                detail = "; ".join(
                    f"{v} @ {','.join(sorted(ps)[:3])}" for v, ps in sorted(vals.items())
                )
                findings.append(f"E3 LABEL_DRIFT: {topic} 标签「{label}」出现多个值 -> {detail}")
            if key in ("净额|money", "应收合计|money", "实收合计|money", "双向绝对|money"):
                nums = [n for n, _ in pairs]
                for i in range(len(nums)):
                    for j in range(i+1, len(nums)):
                        if near(nums[i], nums[j]):
                            findings.append(f"W1 NEAR_NUMBER: {topic} 「{label}」{nums[i]} 与 {nums[j]} 仅末位不同")
    return findings, stats

def selftest():
    cases = [
        ("干净样本", lambda d: put(d,"docs/B/Top/index.md","# T\n\n净额 −93,572.39 元。\n"),
         lambda f,s: not f and s["pages"]==1),
        ("跨页漂移", lambda d: (put(d,"docs/B/Top/index.md","# T\n\n净额 −93,572.39 元。\n"),
                                put(d,"docs/B/Top/Recon/index.md","# R\n\n净额 −93,572.93 元。\n")),
         lambda f,s: any("E3 LABEL_DRIFT" in x for x in f)),
        ("同值跨页不报", lambda d: (put(d,"docs/B/Top/index.md","# T\n\n净额 −93,572.39 元。\n"),
                                   put(d,"docs/B/Top/Recon/index.md","# R\n\n净额 −93,572.39 元。\n")),
         lambda f,s: not f),
        ("围栏内不计", lambda d: (put(d,"docs/B/Top/index.md","# T\n\n净额 −93,572.39 元。\n"),
                                 put(d,"docs/B/Top/Recon/index.md","# R\n\n```text\n净额 −93,572.93 元。\n```\n")),
         lambda f,s: not f),
        ("标签无数字", lambda d: put(d,"docs/B/Top/index.md","# T\n\n净额是多少这里没写。\n"),
         lambda f,s: not f and s["no_context"]>=1),
        ("不同标签同数字", lambda d: (put(d,"docs/B/Top/index.md","# T\n\n人工抄表 659,357.99 吨。\n"),
                                     put(d,"docs/B/Top/Recon/index.md","# R\n\n计费用量 659,357.99 吨。\n")),
         lambda f,s: not f),
        ("不同专题同标签不报", lambda d: (put(d,"docs/B/Top/index.md","# T\n\n净额 −93,572.39 元。\n"),
                                         put(d,"docs/C/Other/index.md","# O\n\n净额 −93,572.93 元。\n")),
         lambda f,s: not f),
        ("U+2212与ASCII负号归一", lambda d: (put(d,"docs/B/Top/index.md","# T\n\n净额 −93,572.39 元。\n"),
                                             put(d,"docs/B/Top/Recon/index.md","# R\n\n净额 -93,572.39 元。\n")),
         lambda f,s: not f),
        ("空目录活性", lambda d: os.makedirs(os.path.join(d,"empty"),exist_ok=True),
         lambda f,s: any("E1 NO_PAGES" in x for x in f)),
        ("不存在根活性", lambda d: None,
         lambda f,s: any("E0 ROOT_NOT_FOUND" in x for x in f)),
        ("百分数标签配对", lambda d: put(d,"docs/B/Top/index.md","# T\n\n暴露比例 34.74% 的问题金额。\n"),
         lambda f,s: not f),
        ("末位近值W1", lambda d: (put(d,"docs/B/Top/index.md","# T\n\n应收合计 12,127,833.53 元。\n"),
                                 put(d,"docs/B/Top/Recon/index.md","# R\n\n应收合计 12,127,833.51 元。\n")),
         lambda f,s: any("W1 NEAR_NUMBER" in x for x in f)),
    ]
    def put(root, rel, txt):
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w", encoding="utf-8").write(txt)
    npass = 0
    for name, setup, judge in cases:
        d = tempfile.mkdtemp()
        try:
            setup(d)
            f, s = scan(os.path.join(d, "nope") if name == "不存在根活性" else d)
            ok = judge(f, s)
            npass += 1 if ok else 0
            if not ok:
                print(f"  case {name}: FAIL  findings={f[:3]} stats={s}")
        finally:
            shutil.rmtree(d)
    print(f"--selftest {npass}/{len(cases)} PASS")
    return 0 if npass == len(cases) else 1

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default="docs")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    findings, stats = scan(args.root)
    for x in findings:
        print(x)
    E = sum(1 for x in findings if x.startswith("E"))
    W = sum(1 for x in findings if x.startswith("W"))
    print(f"pages={stats.get('pages',0)} topics={stats.get('topics',0)} "
          f"no_context={stats.get('no_context',0)} E={E} W={W}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
