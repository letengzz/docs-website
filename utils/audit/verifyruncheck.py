#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""verifyruncheck.py —— 「验证脚本真的能跑出它写的预期输出」巡检（第 291 天新立并结清，第一百六十二项巡检）

## 动机

本仓从第 121 天起要求每页给出可验证的收尾，这条纪律已经有三道门在守：

  * `tailcheck`（第 107 项）        —— 有没有 `## 验证方式` 与 `## 参考资料`；
  * `expectcheck`（第 114 项）      —— 验证命令有没有写期望值；
  * `verifyevidencecheck`（第 99 项）—— 验证节里的读数是不是「实测」而非「期望」。

**没有一道门把那段 `python3 - << 'PY'` 真的跑一遍**。于是存在一种页面：代码块里写
`print("极差", round(...))`，下面「预期输出」写着一个数——这两个数是否相等，从来没人
核过。本项就是那一遍：**把 shell 围栏里的 Python 片段真的执行，拿 stdout 去比页面上
写的「预期输出」**。

判据（E = 错误，必须修；W = 提示，登记长尾）：

  * E0 `ROOT_NOT_FOUND` 扫描根不存在
  * E1 `NO_PAGES`       没有扫到任何页面
  * E2 `READ_FAIL`      读文件失败
  * W1 `RUN_FAILED`     片段执行报错/超时（非零退出）
  * W2 `NO_EXPECT`      有可执行片段但同页没有「预期输出」（空口验证）
  * W3 `MISMATCH`       预期输出里的某一行在 stdout 里找不到

口径要点：
  * 只跑 `lang=shell` 且正文含 `python3 - << 'PY'` 的片段；其余语言与命令一律不执行。
  * 子进程 `cwd` 指向临时目录、`timeout` 默认 5 s、`PYTHONIOENCODING=utf-8`，不写仓库。
  * 预期块取紧跟其后、间隔 ≤ 4 行的 `text` / 无语言围栏；同时并入「**预期输出**」段落
    里的反引号片段（两者都算作者写下的期望）。
  * 含 `...`（省略号）的预期行视为通配，跳过；纯标点行跳过。
  * 比对前把空白折叠（连续空白→单空格），只做子串匹配——不求格式逐字相同。

用法：
    python3 utils/audit/verifyruncheck.py
    python3 utils/audit/verifyruncheck.py --dir docs/Backend/FuelStationOps
    python3 utils/audit/verifyruncheck.py --selftest
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCAN_ROOTS = ("docs", "project")

HEREDOC = re.compile(r"python3\s+-\s*<<\s*['\"]?([A-Za-z_][A-Za-z0-9_]*)['\"]?\s*\n(.*?)\n\1(?:\s|$)", re.S)
FENCE_OPEN = re.compile(r"^(\s*)```(\S*)\s*$")
FENCE_CLOSE = re.compile(r"^\s*```\s*$")
HEADING = re.compile(r"^\s*#{1,6}\s")


def parse_fences(lines):
    """返回围栏列表：lang / start(1-based) / end(1-based) / body。"""
    fences = []
    i = 0
    while i < len(lines):
        m = FENCE_OPEN.match(lines[i])
        if m:
            lang = m.group(2)
            start = i + 1
            i += 1
            body = []
            while i < len(lines) and not FENCE_CLOSE.match(lines[i]):
                body.append(lines[i])
                i += 1
            fences.append({"lang": lang, "start": start, "end": i + 1, "body": "\n".join(body)})
        i += 1
    return fences


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def expected_lines(lines, fences, idx):
    """围栏 idx 之后的「预期输出」：紧邻 text 围栏 + 「预期输出」段落里的反引号片段。"""
    shell = fences[idx]
    exp = []
    # 1) 紧邻的 text / 无语言围栏（间隔 ≤ 4 行）
    for j in range(idx + 1, len(fences)):
        nxt = fences[j]
        if nxt["start"] - shell["end"] > 5:
            break
        if nxt["lang"] in ("text", "txt", ""):
            exp.extend(nxt["body"].splitlines())
            break
        break
    # 2) 「预期输出」段落里的反引号
    stop = fences[idx + 1]["start"] - 1 if idx + 1 < len(fences) else len(lines)
    para = "\n".join(lines[shell["end"]:min(stop, shell["end"] + 12)])
    for ln in para.splitlines():
        if "预期输出" in ln:
            for span in re.findall(r"`([^`]+)`", ln):
                exp.append(span)
            break
    return [e for e in (x.strip() for x in exp) if e and not set(e) <= set("-|: ")]


def run_snippet(code, timeout):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    with tempfile.TemporaryDirectory(prefix="vrun_") as tmp:
        try:
            p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                               timeout=timeout, cwd=tmp, env=env)
            return p.returncode, p.stdout or "", (p.stderr or "")
        except subprocess.TimeoutExpired:
            return 124, "", "TIMEOUT"


def check_text(path, text, timeout=5.0):
    """对一份文本出结论：[(code, message)]，code ∈ {W1, W2, W3}。"""
    lines = text.splitlines()
    fences = parse_fences(lines)
    out = []
    for i, f in enumerate(fences):
        if f["lang"] != "shell" or "python3 - <<" not in f["body"]:
            continue
        m = HEREDOC.search(f["body"])
        if not m:
            continue
        code = m.group(2)
        exp = expected_lines(lines, fences, i)
        if not exp:
            # 期望若写在围栏内注释或紧随段落里（「期望 / 预期」），不算空口验证
            tail = "\n".join(lines[f["end"]:f["end"] + 12])
            if not re.search(r"预期|期望", f["body"] + "\n" + tail):
                out.append(("W2", f"{path}:{f['start']} NO_EXPECT"))
            continue
        rc, so, se = run_snippet(code, timeout)
        if rc != 0:
            tail = (se.strip().splitlines() or ["(no stderr)"])[-1]
            out.append(("W1", f"{path}:{f['start']} RUN_FAILED rc={rc} {tail[:80]}"))
            continue
        got = norm(so)
        for e in exp:
            if "..." in e or "…" in e:
                continue
            if norm(e) not in got:
                out.append(("W3", f"{path}:{f['start']} MISMATCH expect={norm(e)[:60]}"))
    return out


def iter_pages(root, subdir=None):
    bases = [os.path.join(root, subdir)] if subdir else [os.path.join(root, d) for d in SCAN_ROOTS]
    for base in bases:
        for dp, _dn, fn in os.walk(base):
            for name in sorted(fn):
                if name.endswith(".md"):
                    yield os.path.join(dp, name)


def scan(root, subdir=None, timeout=5.0):
    findings = []
    pages = snippets = 0
    for path in iter_pages(root, subdir):
        pages += 1
        try:
            text = open(path, encoding="utf-8").read()
        except OSError as e:  # E2
            findings.append(("E2", f"{path} READ_FAIL {e}"))
            continue
        if "python3 - <<" not in text:
            continue
        snippets += 1
        rel = os.path.relpath(path, root)
        findings.extend(check_text(rel, text, timeout))
    return pages, snippets, findings


def selftest():
    cases = []

    def case(name, text, want_codes):
        got = [c for c, _ in check_text("fx.md", text, timeout=0.6)]
        ok = got == want_codes
        cases.append(ok)
        print(("PASS " if ok else "FAIL ") + name + f" -> {got} (want {want_codes})")

    good = """## 验证方式

```shell
python3 - << 'PY'
print("极差", 10)
PY
```

**预期输出**：`极差 10`
"""
    case("1 一致", good, [])

    bad = good.replace("`极差 10`", "`极差 11`")
    case("2 预期不符 -> W3", bad, ["W3"])

    err = """```shell
python3 - << 'PY'
raise SystemExit(3)
PY
```

**预期输出**：`x`
"""
    case("3 片段报错 -> W1", err, ["W1"])

    noexp = """```shell
python3 - << 'PY'
print("hi")
PY
```
"""
    case("4 无预期输出 -> W2", noexp, ["W2"])

    ell = """```shell
python3 - << 'PY'
print("a")
PY
```

```text
a
...
```
"""
    case("5 省略号行跳过", ell, [])

    inline = """```shell
python3 - << 'PY'
print("C5 blocked: True | N1 n = 1")
PY
```

**预期输出**：`C5 blocked: True | N1 n = 1`
"""
    case("6 多片段内联预期", inline, [])

    multi = """```shell
python3 - << 'PY'
print("A 1")
PY
```

**预期输出**：`A 1`

```shell
python3 - << 'PY'
print("B 2")
PY
```

```text
B 2
```
"""
    case("7 多片段各带预期", multi, [])

    other = """```shell
echo "not python"
```

**预期输出**：`whatever`
"""
    case("8 非 Python 片段不执行", other, [])

    timeout = """```shell
python3 - << 'PY'
import time
time.sleep(2)
print("late")
PY
```

**预期输出**：`late`
"""
    case("9 超时 -> W1", timeout, ["W1"])

    spike = """```shell
python3 - << 'PY'
print("rate", round(1 / 3 * 100, 1))
PY
```

```text
rate 33.3
```
"""
    case("10 text 围栏逐行匹配", spike, [])

    n = sum(cases)
    print(f"\nSELFTEST {n}/{len(cases)} PASS")
    return 0 if n == len(cases) else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=None, help="只扫某个子目录（相对仓库根）")
    ap.add_argument("--timeout", type=float, default=5.0)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not os.path.isdir(ROOT):
        print("E0 ROOT_NOT_FOUND", ROOT)
        return 1
    pages, snippets, findings = scan(ROOT, a.dir, a.timeout)
    if pages == 0:
        print("E1 NO_PAGES")
        return 1
    e = [x for x in findings if x[0].startswith("E")]
    w1 = [x for x in findings if x[0] == "W1"]
    w2 = [x for x in findings if x[0] == "W2"]
    w3 = [x for x in findings if x[0] == "W3"]
    if a.json:
        print(json.dumps({"pages": pages, "snippets": snippets, "findings": findings}, ensure_ascii=False, indent=2))
    else:
        for c, m in findings:
            print(f"{c} {m}")
        print(f"pages={pages} snippets={snippets} E={len(e)} W1={len(w1)} W2={len(w2)} W3={len(w3)}")
    return 1 if e else 0


if __name__ == "__main__":
    import json  # noqa: E402  (仅 --json 用)
    sys.exit(main())
