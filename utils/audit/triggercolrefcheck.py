#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""triggercolrefcheck.py —— 「触发器里 NEW./OLD. 引用的列到底建过没有」巡检（第 249 天新立，第一百三十一项巡检）

## 动机

本库的 `sql` 围栏里有一类段落，读者会**原样抄进 sqlite3 跑一遍**：`CREATE TABLE` 后面跟
一串 `CREATE TRIGGER`。第 231 天的 `ddlrefcheck`（第 113 项）已经管住了「表名有没有建过」，
但它只看**表名**——触发器体里的 `NEW.col` / `OLD.col` 一个都没看。

这类缺陷的形态很固定：**建表时改了列名，触发器没跟着改**。

```sql
CREATE TABLE alert (id INTEGER PRIMARY KEY, merged_into INTEGER);
CREATE TRIGGER trg_merge AFTER UPDATE OF merged_id ON alert   -- ← 列已改名
BEGIN
  UPDATE alert SET merged_into = NEW.merged_id WHERE id = OLD.id;  -- ← 抄下去必报错
END;
```

`CREATE TRIGGER` 本身**不校验体里的列名**（SQLite 在触发时才解析），所以整个 DDL 块
可以「看起来全对、执行也不报错」，直到那一条 UPDATE 真的发生时才抛
`no such column: NEW.merged_id`——而这通常发生在演练、甚至生产。

本仓已经在这个形态上栽过两次，两次都是**文档里的触发器比表晚写半天**：

  * 第 246 天（信贷专题）`trg_repayment_applies` 挂在 `repayment` 上，而冲抵分录写在
    `allocation`，触发器永远看不到分录，`C13 已还本金` 恒为 0.00；
  * 第 249 天（反洗钱专题）`v_loan_position` 漏了 `sched_paid` 列，视图恒返回 0。

两次都不是「列名写错」，而是「**引用的东西在别处已经变了**」——正是脚本该管的事。

## 判据

| ID | 级别 | 含义 |
| --- | --- | --- |
| `E0` | 致命 | 根目录不存在 |
| `E1` | 致命 | 没有可扫描的文件（活性判据，防止「扫了个空目录也算全绿」） |
| `E2` | 错误 | `CREATE TRIGGER ... ON t`，而 `t` 在本文件的 `sql` 围栏里**建过表但一列都没解析出来**（多半是 DDL 写法超出解析口径，此条防的是「假绿」） |
| `E3` | 错误 | 触发器体里 `NEW.c` / `OLD.c` 的 `c` 不在 `t` 的列里 |
| `W1` | 警告 | `ON t` 的 `t` 在本文件里没有 `CREATE TABLE`（跨页引用，本巡检不判，只记账） |
| `W2` | 警告 | 同一张表里有两列同名（SQLite 直接报 `duplicate column name`） |
| `W3` | 警告 | 一条 `CREATE TRIGGER` 里找不到 `ON <表>`（写法超出解析口径，需人工看一眼） |

严重度分级理由：`E3` 会让读者抄下去就报错，必须为 0；`W1` 在「一页只贴触发器、DDL 在
别页」的写法下是合法的，所以只记账不判错；`W2` 虽然也是硬错，但它与触发器无关，
放在这里是因为**同一段 DDL 里一起被读到**，顺手就报了。

## 用法

```shell
python3 utils/audit/triggercolrefcheck.py --selftest   # 15 条自检
python3 utils/audit/triggercolrefcheck.py              # 全库
python3 utils/audit/triggercolrefcheck.py docs/Backend # 只看一个子树
```

退出码：`0` 全绿、`1` 有 E 级、`2` 自检失败。
"""

import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fenceutil  # noqa: E402

DEFAULT_ROOTS = ["docs", "project"]

SQL_TAGS = ("sql", "sqlite", "sqlite3", "postgres", "postgresql", "mysql", "tsql", "plsql")

RE_CREATE_TABLE = re.compile(
    r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(?:[A-Za-z_][\w$]*\s*\.\s*)?"
    r"([A-Za-z_][\w$]*)\s*",
    re.I,
)
RE_CREATE_TRIGGER = re.compile(
    r"CREATE\s+TRIGGER\s+(?:IF\s+NOT\s+EXISTS\s+)?([A-Za-z_][\w$]*)", re.I
)
RE_ON_TABLE = re.compile(
    r"\bON\s+(?:[A-Za-z_][\w$]*\s*\.\s*)?([A-Za-z_][\w$]*)\s*"
    r"(?=WHEN\b|BEGIN\b|FOR\s+EACH\b|EXECUTE\b|REFERENCING\b|EVERY\b)",
    re.I | re.S,
)
RE_NEW_OLD = re.compile(r"\b(NEW|OLD)\s*\.\s*\"?([A-Za-z_][\w$]*)\"?", re.I)
NO_COLUMN_FORM = re.compile(r"^(?:PARTITION\b|AS\b|LIKE\b|USING\b|INHERITS\b|TABLESPACE\b)", re.I)
RE_IDENT = re.compile(r"^[\"`\[]?([A-Za-z_][\w$]*)[\"`\]]?$")
TABLE_CONSTRAINT = re.compile(
    r"^(CONSTRAINT\b|PRIMARY\s+KEY\b|UNIQUE\b|CHECK\b|FOREIGN\s+KEY\b"
    r"|KEY\b|INDEX\b|FULLTEXT\b|SPATIAL\b|PARTITION\b)", re.I
)


# ---------------------------------------------------------------- 解析

def strip_comments(sql):
    """把 `--` 行注释与 `/* */` 块注释换成空格（保留换行，行号不变）。

    不剥注释会在两种极常见写法上出假绿/假红：列定义后面跟一句中文注释，
    被 `_split_top` 切出来的下一段就以 `--` 开头，列名解析不到。
    """
    out = []
    i, n = 0, len(sql)
    in_s = in_d = in_bt = False
    while i < n:
        ch = sql[i]
        if in_s:
            out.append(ch)
            if ch == "'":
                in_s = False
            i += 1
            continue
        if in_d:
            out.append(ch)
            if ch == '"':
                in_d = False
            i += 1
            continue
        if in_bt:
            out.append(ch)
            if ch == "`":
                in_bt = False
            i += 1
            continue
        if ch == "'":
            in_s = True
        elif ch == '"':
            in_d = True
        elif ch == "`":
            in_bt = True
        elif ch == "-" and i + 1 < n and sql[i + 1] == "-":
            while i < n and sql[i] != "\n":
                i += 1
            continue
        elif ch == "/" and i + 1 < n and sql[i + 1] == "*":
            i += 2
            while i + 1 < n and not (sql[i] == "*" and sql[i + 1] == "/"):
                if sql[i] == "\n":
                    out.append("\n")
                i += 1
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _match_paren(text, start):
    """从 `text[start] == '('` 开始找配对的右括号，返回其下标；找不到返回 -1。"""
    depth, i, n = 0, start, len(text)
    in_s, in_d, in_bt = False, False, False
    while i < n:
        ch = text[i]
        if in_s:
            if ch == "'":
                in_s = False
        elif in_d:
            if ch == '"':
                in_d = False
        elif in_bt:
            if ch == "`":
                in_bt = False
        elif ch == "'":
            in_s = True
        elif ch == '"':
            in_d = True
        elif ch == "`":
            in_bt = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def _split_top(text, sep=","):
    """按顶层分隔符切分（忽略括号内与引号内的分隔符）。"""
    out, buf, depth = [], [], 0
    in_s, in_d, in_bt = False, False, False
    for ch in text:
        if in_s:
            buf.append(ch)
            if ch == "'":
                in_s = False
            continue
        if in_d:
            buf.append(ch)
            if ch == '"':
                in_d = False
            continue
        if in_bt:
            buf.append(ch)
            if ch == "`":
                in_bt = False
            continue
        if ch == "'":
            in_s = True
        elif ch == '"':
            in_d = True
        elif ch == "`":
            in_bt = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == sep and depth == 0:
            out.append("".join(buf))
            buf = []
            continue
        buf.append(ch)
    if buf:
        out.append("".join(buf))
    return out


def parse_tables(sql):
    """返回 {表名小写: {"cols": [...], "dups": [...], "line": n}}"""
    tables = {}
    sql = strip_comments(sql)
    for m in RE_CREATE_TABLE.finditer(sql):
        name = m.group(1)
        open_at = m.end()
        if open_at >= len(sql) or sql[open_at] != "(":
            # PARTITION OF / AS SELECT / LIKE / USING 这几种写法本来就没有列表，
            # 记成「本文件没建这张表」比记成「解析失败」更准确。
            if NO_COLUMN_FORM.match(sql[open_at:open_at + 24]):
                continue
            tables[name.lower()] = {
                "name": name,
                "cols": [],
                "dups": [],
                "line": sql.count("\n", 0, m.start()) + 1,
            }
            continue
        close_at = _match_paren(sql, open_at)
        if close_at < 0:
            continue
        body = sql[open_at + 1:close_at]
        cols, dups = [], []
        for item in _split_top(body):
            item = item.strip()
            if not item or TABLE_CONSTRAINT.match(item):
                continue
            cm = RE_IDENT.match(item.split(None, 1)[0].rstrip(","))
            if not cm:
                continue
            col = cm.group(1)
            low = col.lower()
            if low in [c.lower() for c in cols]:
                if col not in dups:
                    dups.append(col)
                continue
            cols.append(col)
        tables[name.lower()] = {
            "name": name,
            "cols": cols,
            "dups": dups,
            "line": sql.count("\n", 0, m.start()) + 1,
        }
    return tables


def parse_triggers(sql):
    """返回 [(触发器名, 表名 或 None, [(NEW/OLD, 列, 行号)])]"""
    out = []
    sql = strip_comments(sql)
    starts = [m for m in RE_CREATE_TRIGGER.finditer(sql)]
    for idx, m in enumerate(starts):
        end = starts[idx + 1].start() if idx + 1 < len(starts) else len(sql)
        chunk = sql[m.start():end]
        om = RE_ON_TABLE.search(chunk)
        head_end = om.end() if om else len(chunk)
        body = chunk[head_end:]
        refs = []
        for rm in RE_NEW_OLD.finditer(body):
            line = sql.count("\n", 0, m.start() + head_end + rm.start()) + 1
            refs.append((rm.group(1).upper(), rm.group(2), line))
        out.append((m.group(1), om.group(1) if om else None, refs,
                    sql.count("\n", 0, m.start()) + 1))
    return out


def check_text(text, path):
    """扫一份 markdown，返回 (findings, stats)。findings: [(code, line, msg)]"""
    mask, blocks, _ = fenceutil.scan(text)
    lines = text.split("\n")
    sql_chunks = []
    for start, end, info in blocks:
        tag = (info or "").split()[0].lower() if info else ""
        if tag not in SQL_TAGS:
            continue
        body = "\n".join(lines[start + 1:end])
        sql_chunks.append((start + 2, body))  # 1 基、跳过开围栏行
    if not sql_chunks:
        return [], {"tables": 0, "triggers": 0, "refs": 0}

    findings = []
    tables, triggers = {}, []
    for base_line, body in sql_chunks:
        for k, v in parse_tables(body).items():
            v = dict(v, line=v["line"] + base_line - 1)
            tables.setdefault(k, v)
        for tname, tbl, refs, tline in parse_triggers(body):
            triggers.append((tname, tbl, [(a, b, c + base_line - 1) for a, b, c in refs],
                             tline + base_line - 1))

    for k, v in tables.items():
        if v["dups"]:
            findings.append(("W2", v["line"], "表 %s 重复定义列 %s" % (v["name"], ",".join(v["dups"]))))

    for tname, tbl, refs, tline in triggers:
        if not tbl:
            findings.append(("W3", tline, "触发器 %s 找不到 ON <表>" % tname))
            continue
        info = tables.get(tbl.lower())
        if info is None:
            findings.append(("W1", tline,
                             "触发器 %s 的基表 %s 在本文件未建表（跨页引用，不判）" % (tname, tbl)))
            continue
        if not info["cols"]:
            findings.append(("E2", info["line"],
                             "触发器 %s 的基表 %s 有表体却解析不出列（DDL 写法超出解析口径）"
                             % (tname, info["name"])))
            continue
        known = {c.lower() for c in info["cols"]}
        for kind, col, line in refs:
            if col.lower() not in known:
                findings.append(("E3", line, "触发器 %s 引用 %s.%s，而表 %s 的列里没有它"
                                 % (tname, kind, col, info["name"])))

    stats = {
        "tables": len(tables),
        "triggers": len(triggers),
        "refs": sum(len(r) for _, _, r, _l in triggers),
    }
    return findings, stats


# ---------------------------------------------------------------- 扫描

def iter_md(roots):
    for root in roots:
        if not os.path.isdir(root):
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in (".vitepress", "node_modules", "assets")]
            for fn in sorted(filenames):
                if fn.endswith(".md"):
                    yield os.path.join(dirpath, fn)


def run(roots, quiet=False):
    for root in roots:
        if not os.path.isdir(root):
            print("E0 ROOT_NOT_FOUND  %s" % root)
            return 1
    files = list(iter_md(roots))
    if not files:
        print("E1 NO_FILES  扫描范围内没有任何 markdown")
        return 1

    total = {"E2": 0, "E3": 0, "W1": 0, "W2": 0, "W3": 0}
    agg = {"tables": 0, "triggers": 0, "refs": 0}
    for path in files:
        try:
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
        except UnicodeDecodeError:
            continue
        findings, stats = check_text(text, path)
        for k in agg:
            agg[k] += stats[k]
        for code, line, msg in sorted(findings, key=lambda x: (x[1], x[0])):
            total[code] += 1
            if not quiet:
                print("%-3s %s:%d  %s" % (code, path, line, msg))

    errs = total["E2"] + total["E3"]
    warns = total["W1"] + total["W2"] + total["W3"]
    print("\nfiles=%d tables=%d triggers=%d new_old_refs=%d" %
          (len(files), agg["tables"], agg["triggers"], agg["refs"]))
    print("E2=%d E3=%d | W1=%d W2=%d W3=%d" % (total["E2"], total["E3"], total["W1"], total["W2"], total["W3"]))
    print("合计 %d 条：E=%d W=%d" % (errs + warns, errs, warns))
    print("RESULT " + ("OK" if errs == 0 else "FAIL"))
    return 0 if errs == 0 else 1


# ---------------------------------------------------------------- 自检

SELFTEST = [
    ("正常：NEW 引用已建列", """
```sql
CREATE TABLE t (a INTEGER PRIMARY KEY, b TEXT);
CREATE TRIGGER trg AFTER INSERT ON t BEGIN
  UPDATE t SET b = NEW.b WHERE a = NEW.a;
END;
```
""", []),
    ("E3：NEW 引用不存在的列", """
```sql
CREATE TABLE t (a INTEGER, b TEXT);
CREATE TRIGGER trg AFTER INSERT ON t BEGIN
  UPDATE t SET b = NEW.c;
END;
```
""", ["E3"]),
    ("E3：OLD 引用不存在的列", """
```sql
CREATE TABLE t (a INTEGER);
CREATE TRIGGER trg AFTER UPDATE ON t BEGIN
  INSERT INTO log VALUES (OLD.zz);
END;
```
""", ["E3"]),
    ("W1：基表在本文件没建", """
```sql
CREATE TRIGGER trg AFTER INSERT ON other BEGIN
  SELECT NEW.a;
END;
```
""", ["W1"]),
    ("W2：重复列", """
```sql
CREATE TABLE t (a INTEGER, a TEXT);
```
""", ["W2"]),
    ("表级约束不被当列", """
```sql
CREATE TABLE t (a INTEGER, b TEXT, PRIMARY KEY (a, b), UNIQUE (b));
```
""", []),
    ("类型括号内的逗号不切列", """
```sql
CREATE TABLE t (amount DECIMAL(10,2), note VARCHAR(40));
CREATE TRIGGER trg AFTER INSERT ON t BEGIN
  SELECT NEW.amount, NEW.note;
END;
```
""", []),
    ("ON CONFLICT 不误判为触发器", """
```sql
CREATE TABLE t (a INTEGER PRIMARY KEY, b TEXT);
INSERT INTO t (a,b) VALUES (1,'x') ON CONFLICT (a) DO UPDATE SET b = excluded.b;
```
""", []),
    ("WHEN 子句里的 NEW 也要查", """
```sql
CREATE TABLE t (a INTEGER, b INTEGER);
CREATE TRIGGER trg BEFORE UPDATE ON t WHEN NEW.b > OLD.b BEGIN
  SELECT 1;
END;
```
""", []),
    ("WHEN 子句引用坏列", """
```sql
CREATE TABLE t (a INTEGER, b INTEGER);
CREATE TRIGGER trg BEFORE UPDATE ON t WHEN NEW.q > 0 BEGIN
  SELECT 1;
END;
```
""", ["E3"]),
    ("引号列名可解析", """
```sql
CREATE TABLE t ("a" INTEGER, `b` TEXT);
CREATE TRIGGER trg AFTER INSERT ON t BEGIN
  SELECT NEW.a, NEW.b;
END;
```
""", []),
    ("大小写不敏感", """
```sql
CREATE TABLE T (A INTEGER);
CREATE TRIGGER trg AFTER INSERT ON t BEGIN
  SELECT new.a;
END;
```
""", []),
    ("E2：触发器引用的表解析不出列", """
```sql
CREATE TABLE t;
CREATE TRIGGER trg AFTER INSERT ON t BEGIN
  SELECT NEW.a;
END;
```
""", ["E2"]),
    ("PARTITION OF 不当作解析失败", """
```sql
CREATE TABLE m PARTITION OF base FOR VALUES FROM (1) TO (2);
CREATE TRIGGER trg AFTER INSERT ON m BEGIN
  SELECT NEW.a;
END;
```
""", ["W1"]),
    ("Postgres EXECUTE FUNCTION 也认得 ON", """
```sql
CREATE TABLE t (a INTEGER);
CREATE TRIGGER t_audit AFTER INSERT OR UPDATE ON t
FOR EACH ROW EXECUTE FUNCTION audit_fn();
```
""", []),
    ("非 sql 围栏不参与", """
```text
CREATE TABLE t (a INTEGER, a TEXT);
```
""", []),
    ("没有围栏的页面", """
正文里提到 `NEW.x` 不算。
""", []),
]


def selftest():
    ok = 0
    total = 0
    for name, text, expect in SELFTEST:
        total += 1
        findings, _ = check_text(text, "<selftest>")
        got = sorted({c for c, _, _ in findings})
        good = got == sorted(set(expect))
        ok += 1 if good else 0
        print("%-24s %s  got=%s expect=%s" % (name, "PASS" if good else "FAIL", got, sorted(set(expect))))
    print("\nselftest %d/%d" % (ok, total))
    return 0 if ok == total else 2


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="触发器 NEW./OLD. 列引用巡检")
    ap.add_argument("roots", nargs="*", default=None)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        sys.exit(selftest())
    sys.exit(run(args.roots or DEFAULT_ROOTS, args.quiet))
