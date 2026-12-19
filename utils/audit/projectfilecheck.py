#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""projectfilecheck.py — 「project/ 只放 Markdown 与配图」巡检（第 292 天新立并结清，第一百六十三项）

## 动机

AGENTS.md 第 9 节是硬约束：`project/` 只放项目实战文档（Markdown + 配图），不放任何项目代码——
不提交源码、脚本、SQL、构建文件、配置与构建产物。

本库关于「文档内容对不对」已有几十道门（链接、判据、图、读数），关于「文档之外多放了什么」
却一道都没有：`orphanassetcheck` 问「图有没有被引用」，`assetsizecheck` 问「文件有多大」，
**没有一项问「project/ 下有没有混进不该存在的文件」**。把 `demo.py`、`schema.sql`、
`package.json` 放进 `project/` 的任一章节，构建全绿、巡检全绿，而硬约束已经破了；
读者 clone 之后还会真的去安装、去运行这个「只是资料」的目录。

## 判据（E = 必须修，W = 提示）

    E0 ROOT_NOT_FOUND   仓库根找不到（没有 project/）
    E1 NO_FILES         一个文件都没扫到（活性：拒绝空集全绿）
    E2 READ_FAIL        目录不可读
    E3 FORBIDDEN_FILE   project/ 下出现 md / svg / png / jpg / jpeg 之外的文件
    W1 HIDDEN_FILE      以点开头的隐藏文件（.DS_Store 等，多为本机残留）

## 口径

  * 白名单扩展名不区分大小写：`.md` `.svg` `.png` `.jpg` `.jpeg`；
  * 只看「有没有这个文件」，**不读内容**——`.md` 里写代码片段算文档，不归本项管；
  * 空目录不报；退出码 0 = 无 E，1 = 有 E 或活性失败，2 = 用法错误。

用法：
    python3 utils/audit/projectfilecheck.py
    python3 utils/audit/projectfilecheck.py --root . --rel project
    python3 utils/audit/projectfilecheck.py --selftest
"""

import argparse
import os
import sys
import tempfile

ALLOWED = {".md", ".svg", ".png", ".jpg", ".jpeg"}
IMAGES = {".svg", ".png", ".jpg", ".jpeg"}


def scan(root, rel="project"):
    """返回 (files, findings)：findings 为 (code, name, path) 三元组。"""
    base = os.path.join(root, rel)
    if not os.path.isdir(base):
        return 0, [("E0", "ROOT_NOT_FOUND", rel)]
    findings = []
    files = 0
    for dp, _dn, fn in os.walk(base):
        for name in sorted(fn):
            try:
                open(os.path.join(dp, name), "rb").close()
            except OSError:
                findings.append(("E2", "READ_FAIL", os.path.relpath(os.path.join(dp, name), root)))
                continue
            files += 1
            p = os.path.relpath(os.path.join(dp, name), root)
            ext = os.path.splitext(name)[1].lower()
            if name.startswith("."):
                findings.append(("W1", "HIDDEN_FILE", p))
            elif ext not in ALLOWED:
                findings.append(("E3", "FORBIDDEN_FILE", p))
    if files == 0:
        findings.append(("E1", "NO_FILES", rel))
    return files, findings

def selftest():
    tmp = tempfile.mkdtemp(prefix="pfc_")
    pj = os.path.join(tmp, "project")
    os.makedirs(os.path.join(pj, "Guide"), exist_ok=True)
    open(os.path.join(pj, "index.md"), "w").close()
    open(os.path.join(pj, "Guide", "index.md"), "w").close()
    open(os.path.join(pj, "Guide", "fig.svg"), "w").close()
    open(os.path.join(pj, "Guide", "shot.PNG"), "w").close()
    _, f = scan(tmp)
    case1 = (not f)
    open(os.path.join(pj, "Guide", "demo.py"), "w").close()
    _, f = scan(tmp)
    case2 = [c for c, _n, _p in f] == ["E3"]
    os.remove(os.path.join(pj, "Guide", "demo.py"))
    open(os.path.join(pj, "Guide", "schema.sql"), "w").close()
    _, f = scan(tmp)
    case3 = [c for c, _n, _p in f] == ["E3"]
    os.remove(os.path.join(pj, "Guide", "schema.sql"))
    open(os.path.join(pj, "Guide", ".DS_Store"), "w").close()
    _, f = scan(tmp)
    case4 = [c for c, _n, _p in f] == ["W1"]
    os.remove(os.path.join(pj, "Guide", ".DS_Store"))
    empty = tempfile.mkdtemp(prefix="pfc_empty_")
    os.makedirs(os.path.join(empty, "project"))
    _, f = scan(empty)
    case5 = [c for c, _n, _p in f] == ["E1"]
    _, f = scan(tempfile.mkdtemp(prefix="pfc_none_"))
    case6 = [c for c, _n, _p in f] == ["E0"]
    ok = [case1, case2, case3, case4, case5, case6]
    for i, v in enumerate(ok, 1):
        print(("PASS " if v else "FAIL ") + "selftest-%d" % i)
    print("selftest: %d/%d" % (sum(ok), len(ok)))
    return 0 if all(ok) else 1

def main():
    ap = argparse.ArgumentParser(description="project/ 只放 Markdown 与配图")
    ap.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    ap.add_argument("--rel", default="project")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    files, findings = scan(args.root, args.rel)
    counts = {}
    for code, name, path in findings:
        counts[(code, name)] = counts.get((code, name), 0) + 1
        print("%s %s %s" % (code, name, path))
    bad = [c for c, _n, _p in findings if c.startswith("E")]
    print("files=%d E=%d W=%d" % (files, len(bad), len(findings) - len(bad)))
    print("E 分布: %s" % {("%s %s" % k): v for k, v in counts.items() if k[0].startswith("E")})
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
