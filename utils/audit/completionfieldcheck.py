#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""completionfieldcheck.py — 「多口径完成状态是否落独立字段」巡检 · 第 278 天新立

## 为什么立这一项

本库已有的结构门里，`nullguardcheck` 管 NULL 陷阱、`triggercolrefcheck` 管触发器
列引用、`ddlrefcheck` 管表是否建过、`colsetdriftcheck` 管列集合漂移。但没有任何一道
门问一个业务建模层面的问题：

    **当一页同时声明三个及以上的「完成」口径时，它们到底落在几个字段上？**

第 278 天写 `docs/Backend/FoodDelivery` 时，这个空白暴露得很清楚：一张外卖订单有
「商家出餐 / 骑手送达 / 用户确认 / 平台判有效」四个完成，如果只用 `state='DELIVERED'`
一个字段表示，最后一次写入会覆盖前三次，四个口径塌成一个，任何对账都无解。

## 判据

对每一页 Markdown：

- **E1 MULTI_STATE_SINGLE_FIELD**：散文中出现 ≥3 个「X 完成 / X 确认 / X 判定」句式，
  但全页 SQL 围栏里 `state` 类字段只有 1 个、且没有 `*_at` 时间字段配套。
- **W1 ONLY_STATE**：出现 ≥2 个口径但只用一个 `state` 字段（可能是刻意简化，记 W）。
- **W2 NO_TIME_FIELD**：声明了多口径，但没有给出任何 `_at` 时间字段。
- **W3 NO_DENOMINATOR**：给出多个口径读数却没有分母说明（本库的老毛病）。

只报 E/W，不改正文。围栏内的教学示例同样计入（因为读者会照抄）。

## 自测

    python3 utils/audit/completionfieldcheck.py --selftest

## 用法

    python3 utils/audit/completionfieldcheck.py [--repo PATH] [--path PREFIX]
"""
import os, re, sys, argparse

SELF_TEST = []
def _case(name, text, expected):
    SELF_TEST.append((name, text, set(expected)))

# 自测用例
_case("四口径各自独立字段",
      "四个完成：商家出餐、骑手送达、用户确认、平台判有效。\n"
      "```sql\nCREATE TABLE o(ready_at TEXT, delivered_at TEXT, confirmed_at TEXT, valid_delivery INT);\n```\n"
      "分母：全部 8000 单。",
      [])
_case("三口径塌成一个 state",
      "商家出餐、骑手送达、用户确认三个口径，全部 8000 单。\n"
      "```sql\nCREATE TABLE o(state TEXT);\nUPDATE o SET state='DELIVERED';\n```",
      ["E1_MULTI_STATE_SINGLE_FIELD", "W2_NO_TIME_FIELD"])
_case("双口径一个 state（W1）",
      "商家出餐、骑手送达两个口径，全部 8000 单。\n"
      "```sql\nCREATE TABLE o(state TEXT);\n```",
      ["W1_ONLY_STATE", "W2_NO_TIME_FIELD"])
_case("三口径无分母（W3）",
      "商家出餐、骑手送达、用户确认三个口径，读数 7420/7600/6820。\n"
      "```sql\nCREATE TABLE o(ready_at TEXT, delivered_at TEXT, confirmed_at TEXT);\n```",
      ["W3_NO_DENOMINATOR"])
_case("无完成口径不报",
      "这是一篇讲菜单版本的文档，只有 price 与 effective_to。\n"
      "```sql\nCREATE TABLE m(version INT, effective_to TEXT);\n```",
      [])
_case("围栏内教学示例也算",
      "用户确认、骑手送达两个口径，全部 8000 单。\n"
      "```sql\n-- 教学：state='DELIVERED' 表示完成\nCREATE TABLE o(state TEXT);\n```",
      ["W1_ONLY_STATE", "W2_NO_TIME_FIELD"])

COMPLETION_RE = re.compile(
    r"(商家|骑手|用户|平台|商户|客户|系统|服务端|客户端)\s*(出餐|送达|确认|判定|完成|签收|验收)")

def strip_fences(text):
    """返回 (散文, 围栏内容列表)。"""
    prose, fences = [], []
    in_fence = False
    buf = []
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            if in_fence:
                fences.append("\n".join(buf)); buf = []; in_fence = False
            else:
                in_fence = True
            continue
        (buf if in_fence else prose).append(line)
    return "\n".join(prose), fences

def check_text(text):
    prose, fences = strip_fences(text)
    all_content = prose + "\n" + "\n".join(fences)
    hits = set(COMPLETION_RE.findall(prose))
    # 去重：只按「主语」计数，同一主语多种动词算一个口径
    subjects = {h[0] for h in hits}
    n = len(subjects)
    if n < 2:
        return []
    sql = "\n".join(fences)
    has_state = bool(re.search(r"\bstate\s+(?:TEXT|VARCHAR|STRING)", sql, re.I))
    at_fields = re.findall(r"\b(\w+_at)\b", sql)
    has_multi_at = len(set(at_fields)) >= 2
    has_denominator = bool(re.search(r"分母|全部\s*[\d,]+|口径.*?[（(]\s*[\d,]+", prose))
    out = []
    if n >= 3 and has_state and not has_multi_at:
        out.append("E1_MULTI_STATE_SINGLE_FIELD")
    elif n == 2 and has_state and not has_multi_at:
        out.append("W1_ONLY_STATE")
    if not has_multi_at:
        out.append("W2_NO_TIME_FIELD")
    if n >= 2 and not has_denominator:
        out.append("W3_NO_DENOMINATOR")
    return out

def run_selftest():
    ok, fail = 0, 0
    for name, text, expected in SELF_TEST:
        got = set(check_text(text))
        if got == expected:
            ok += 1
        else:
            fail += 1
            print(f"FAIL {name}: expected {sorted(expected)}, got {sorted(got)}")
    print(f"selftest {ok}/{ok+fail}")
    return 0 if fail == 0 else 1

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--path", default="")
    args = ap.parse_args()
    if args.selftest:
        return run_selftest()
    root = args.repo
    docs = []
    for dirpath, _, files in os.walk(root):
        if "node_modules" in dirpath or ".git" in dirpath:
            continue
        for fn in files:
            if fn.endswith(".md"):
                p = os.path.join(dirpath, fn)
                if args.path and args.path not in p:
                    continue
                docs.append(p)
    counts = {}
    bad = 0
    for p in sorted(docs):
        s = open(p, encoding="utf-8", errors="ignore").read()
        for code in check_text(s):
            counts[code] = counts.get(code, 0) + 1
            if code.startswith("E"):
                bad += 1
                print(f"{code} {p}")
    print(f"pages={len(docs)} " + " ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    print("RESULT", "OK" if bad == 0 else f"E={bad}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
