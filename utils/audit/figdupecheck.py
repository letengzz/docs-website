#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""配图复用巡检（figdupecheck）：同一张 SVG/PNG 是否被同一专题的多页当作正文配图重复引用。

动机：本库已有 figurecovercheck（每页有无配图）、svgrefcheck（SVG 内部引用）、
imageorigincheck（来源与路径形态）、figureclaimcheck（图内数字⇄正文）、
figurejudgecheck（图内判据编号⇄正文），**没有一道门问「这一张图是不是被同一专题的
好几页同时挂着」**。写作时先用一张通用图占位、后面补了专图却忘记换，页面渲染正常、
链接全通、每页都有图，四道图门全绿，读者却在三页里看到同一张图。

判据（两错三提示）：
  E0 ROOT_NOT_FOUND        给定根目录不存在
  E1 NO_PAGES              一个 Markdown 都没扫到（活性：拒绝空集全绿）
  E2 MULTI_PAGE_SAME_FIG   同一专题内，同一张配图被 ≥2 个不同页面作为正文配图引用
  W1 SAME_PAGE_REPEAT      同一页里同一张图引用 ≥2 次（可能是对比说明，提示）
  W2 FIGURE_OUT_OF_TOPIC   配图引用指向专题外的 assets（跨专题复用，提示）
  W3 SHARED_TOPIC_ASSET    专题级共享图（assets/ 在主题根）被多页引用——合法，仅提示

口径：
  1. 只认 Markdown 图片语法 `![...](path)` 与 `<img src="path">`，剥围栏与行内代码。
  2. 按「专题」归组：docs/<大类>/<主题> 或 project/<层>/<项目>。
  3. 主题根 assets/ 下的共享图（如 topic-map、logo）天然会被目录页与各章引用，
     归 W3 不归 E；页级 assets/（章节目录自己的 assets）重复才可能是占位缺陷。
  4. 每页对每张图只记一次（同页重复归 W1，不放大 E2 的页数）。
"""
import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
IMG_MD = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")
IMG_HTML = re.compile(r'<img\b[^>]*\bsrc=["\']([^"\']+)["\']', re.I)
FENCE = re.compile(r"^\s*(```|~~~)")
INLINE = re.compile(r"`[^`]*`")


def strip_fences(lines):
    out, inside = [], False
    for ln in lines:
        if FENCE.match(ln):
            inside = not inside
            continue
        if not inside:
            out.append(ln)
    return out


def topic_of(path):
    parts = path.parts
    for key in ("docs", "project"):
        if key in parts:
            i = parts.index(key)
            if len(parts) > i + 2:
                return "/".join(parts[i:i + 3])
            return "/".join(parts[i:])
    return str(path.parent)


def norm_target(page, target):
    """把图片引用归一成绝对路径字符串（不判存在性，那是 linkexistcheck 的活）。"""
    if target.startswith(("http://", "https://", "data:")):
        return None
    return str((page.parent / target).resolve())


def collect(root):
    pages = defaultdict(lambda: defaultdict(set))   # topic -> img -> {page}
    page_repeat = []                                # (page, img, count)
    out_of_topic = []                               # (page, img)
    files = 0
    for p in sorted(root.rglob("*.md")):
        parts = p.parts
        if any(seg.startswith(".") or seg in {"node_modules", ".vitepress"} for seg in parts):
            continue
        files += 1
        text = "\n".join(strip_fences(p.read_text(encoding="utf-8", errors="ignore").splitlines()))
        text = INLINE.sub("", text)
        topic = topic_of(p)
        per_page = defaultdict(int)
        for m in list(IMG_MD.finditer(text)) + list(IMG_HTML.finditer(text)):
            tgt = norm_target(p, m.group(1))
            if tgt is None:
                continue
            per_page[tgt] += 1
            if topic not in tgt:
                out_of_topic.append((str(p), tgt))
        for tgt, cnt in per_page.items():
            pages[topic][tgt].add(str(p))
            if cnt >= 2:
                page_repeat.append((str(p), tgt, cnt))
    return files, pages, page_repeat, out_of_topic


def is_shared(topic, img_path, root, owners):
    """判断一张多页共用的图是否属于**合法的共享图**（不进退出码）。

    口径四轮收敛：
      ① 首版按文件名关键词豁免 -> 全库 94 条 E2 全是主题根普通专图，误报。
      ② 改「主题根 assets 才算共享」-> 深层主题（如 Java/SpringCloud/assets）
         被归到 docs/Backend/Java，仍误报 15 条。
      ③ 真缺陷的形态是「某页**自己的** assets 被别页挂载」——即图的 assets 目录
         正好属于某一个引用页（叶子页级 assets），却被多个页引用。
      ④ 定稿判据：取所有引用页路径的公共祖先；若公共祖先 == 图的 assets 父目录
         （说明图就放在这些页的公共容器下），算共享 W3；若图深埋在某一页自己的
         assets 里、公共祖先比它更高一层，才是 E2。
    """
    img = Path(img_path).resolve()
    assets_dir = img.parent.resolve()
    if assets_dir.name != "assets":
        return False
    host = assets_dir.parent              # assets 的宿主目录
    pages = [Path(o).parent.resolve() for o in owners]   # 各引用页所在目录
    # 公共祖先
    common = pages[0]
    for p in pages[1:]:
        while common != common.parent and not (common == p or common in p.parents):
            common = common.parent
    # 若图的宿主目录正好是公共祖先（或公共祖先的子级容器）=> 共享
    return host == common or host in common.parents


def evaluate(root):
    errors = 0
    warns = 0
    if not root.exists():
        print("E0 ROOT_NOT_FOUND  %s" % root)
        return 1
    files, pages, repeats, oot = collect(root)
    if files == 0:
        print("E1 NO_PAGES  %s" % root)
        return 1
    for topic, imgs in sorted(pages.items()):
        for img, owners in sorted(imgs.items()):
            if len(owners) >= 2:
                shared = is_shared(topic, img, root, owners)
                code = "W3 SHARED_TOPIC_ASSET" if shared else "E2 MULTI_PAGE_SAME_FIG"
                print("%s  %s  %s  used_by=%d" % (code, topic, Path(img).name, len(owners)))
                for o in sorted(owners):
                    print("      %s" % o)
                if not shared:
                    errors += 1
                else:
                    warns += 1
    for pg, img, cnt in repeats:
        print("W1 SAME_PAGE_REPEAT  %s  %s  x%d" % (pg, Path(img).name, cnt))
        warns += 1
    for pg, img in oot:
        print("W2 FIGURE_OUT_OF_TOPIC  %s  ->  %s" % (pg, Path(img).name))
        warns += 1
    print("\nfiles=%d topics=%d E=%d W=%d" % (files, len(pages), errors, warns))
    return 1 if errors else 0


SELFTEST_OK = 0


def selftest():
    """最小内存样例：三页共图报错、主题根共享图降级 W3、单页重复报 W1。"""
    import tempfile
    global REPO
    saved = REPO
    tmp = Path(tempfile.mkdtemp(prefix="figdupecheck_"))
    REPO = tmp   # is_shared 用 REPO/topic 推导主题根，自测时指向临时根
    (tmp / "docs" / "B" / "Topic" / "P1").mkdir(parents=True)
    (tmp / "docs" / "B" / "Topic" / "P2").mkdir(parents=True)
    (tmp / "docs" / "B" / "Topic" / "P1" / "assets").mkdir(parents=True)
    (tmp / "docs" / "B" / "Topic" / "assets").mkdir(parents=True)
    # dup.svg 在 P1 的页级 assets，却被 P2 也引用 -> 真缺陷 E2
    (tmp / "docs" / "B" / "Topic" / "P1" / "assets" / "dup.svg").write_text("<svg/>")
    (tmp / "docs" / "B" / "Topic" / "assets" / "topic-map.svg").write_text("<svg/>")
    (tmp / "docs" / "B" / "Topic" / "P1" / "index.md").write_text(
        "![x](assets/dup.svg)\n![y](../assets/topic-map.svg)\n![z](../assets/topic-map.svg)\n")
    (tmp / "docs" / "B" / "Topic" / "P2" / "index.md").write_text(
        "![x](../P1/assets/dup.svg)\n![y](../assets/topic-map.svg)\n")
    rc = evaluate(tmp / "docs")
    REPO = saved
    # 期望：dup.svg（页级）被 2 页 -> E2；topic-map.svg（主题级）被 2 页 -> W3；P1 内 topic-map 重复 -> W1
    return rc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default=None, help="扫描根目录")
    ap.add_argument("--selftest", action="store_true", help="运行内存样例自测")
    args = ap.parse_args()
    if args.selftest:
        rc = selftest()
        print("selftest exit=%d" % rc)
        # 自测期望退出 1（因为样例里有真 E2）
        return 0 if rc == 1 else 1
    root = Path(args.root) if args.root else REPO
    return evaluate(root.resolve())


if __name__ == "__main__":
    sys.exit(main())
