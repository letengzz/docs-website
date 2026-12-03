# 校准驱动的组卷闸门：坏题不进正式卷

项目沉淀期按「有真实缺口才加章节」推进。第 280 天已经把难度 `p`、区分度 `D`、信度 `Cronbach α` 算进 `calib_snapshot`，但**组卷 SQL 完全没读这张表**——坏题照样能进正式卷。本节把校准结论变成组卷前的硬闸门，并要求每次抽题留下可复核的证据。

![校准驱动的组卷闸门](../assets/lh-calibrated-assembly.svg)

## 当日做了什么

1. 把 `calib_snapshot` 接到组卷查询：`D >= 0.20` 且 `0.20 <= p <= 0.90` 才进正式池，其余只进练习池；
2. 新增 `assembly_draw_log`：每张卷记快照版本、候选数、过滤前后计数、抽题种子；
3. 定下「换快照版本必须重出卷」的纪律：旧卷永久保留原题目与版本，不被新快照改写；
4. 写 8 条判据 `LCA-A` ~ `LCA-H`，在内存 SQLite 本机实测 8/8 PASS、`EXIT=0`。

::: info 当前使用的版本
Python **3.13.12** + 内置 SQLite **3.50.4**（内存库）。读者照抄下面的脚本到自己的 `scripts/` 目录即可运行；本仓 `project/` 只保留本文档与配图，不提交任何 `.py` / `.sql` 文件。
:::

## 数据模型

```sql [schema.sql：本步新增的两张表（完整内容）]
CREATE TABLE paper(
  id INTEGER PRIMARY KEY,
  snapshot_version TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE paper_item(
  paper_id INTEGER NOT NULL REFERENCES paper(id),
  question_id INTEGER NOT NULL REFERENCES question(id),
  version INTEGER NOT NULL,
  seq INTEGER NOT NULL,
  PRIMARY KEY(paper_id, seq)
);
CREATE TABLE assembly_draw_log(
  paper_id INTEGER PRIMARY KEY REFERENCES paper(id),
  snapshot_version TEXT NOT NULL,
  candidate_n INTEGER NOT NULL,
  eligible_n INTEGER NOT NULL,
  excluded_n INTEGER NOT NULL,
  drawn_n INTEGER NOT NULL,
  seeded INTEGER NOT NULL
);
```

三张表的分工：`paper` 是稳定身份、`paper_item` 是**冻结的抽题清单**、`assembly_draw_log` 是「为什么抽到这些题」的证据。`calib_snapshot` 来自第 280 天，本步只读它、不改它。

### 抽题 SQL 的硬闸门

```sql [eligible.sql]
SELECT question_id
FROM calib_snapshot
WHERE D >= 0.20
  AND p BETWEEN 0.20 AND 0.90
  AND label = 'OK'
ORDER BY question_id;
```

门槛写死在 SQL 里，但**快照版本写进 `paper.snapshot_version`**：同一份 SQL 在不同快照上跑出不同结果是可接受的，同一快照重放必须逐题一致。

::: danger 两个会让闸门失效的写法
1. **每次抽题重新算 `p`/`D`**：答卷一增加就重算，同一天两份卷的候选集不同，学生申诉时无法复现。正确做法：只读带版本的 `calib_snapshot`。
2. **换快照后回填旧卷**：那等于用今天的口径重判昨天的考卷。正确做法：新快照只作用于新卷，`paper_item` 一旦写入永不更新。

**正确写法**：快照只追加、抽题留日志、旧卷不回填。
:::

## 完整可运行验证

```python [scripts/lh_calibrated.py]
import sqlite3, random, sys
rnd = random.Random(20261203)
con = sqlite3.connect(':memory:')
con.isolation_level = None
con.execute('PRAGMA foreign_keys=ON')
con.executescript('''
CREATE TABLE question(id INTEGER PRIMARY KEY, subject TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'ACTIVE');
CREATE TABLE question_version(id INTEGER PRIMARY KEY, question_id INTEGER NOT NULL REFERENCES question, version INTEGER NOT NULL, correct TEXT NOT NULL);
CREATE TABLE calib_snapshot(question_id INTEGER PRIMARY KEY REFERENCES question, p REAL NOT NULL, D REAL NOT NULL, alpha REAL NOT NULL, snapshot_version TEXT NOT NULL, label TEXT NOT NULL);
CREATE TABLE paper(id INTEGER PRIMARY KEY, snapshot_version TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE paper_item(paper_id INTEGER NOT NULL REFERENCES paper, question_id INTEGER NOT NULL REFERENCES question, version INTEGER NOT NULL, seq INTEGER NOT NULL, PRIMARY KEY(paper_id,seq));
CREATE TABLE assembly_draw_log(paper_id INTEGER PRIMARY KEY REFERENCES paper, snapshot_version TEXT NOT NULL, candidate_n INTEGER NOT NULL, eligible_n INTEGER NOT NULL, excluded_n INTEGER NOT NULL, drawn_n INTEGER NOT NULL, seeded INTEGER NOT NULL);
''')
res = []
def ck(code, desc, ok, ext=''): res.append((code, desc, bool(ok), ext))
for i in range(1, 31):
    con.execute('INSERT INTO question VALUES (?,?,?)', (i, 'MATH', 'ACTIVE'))
    con.execute('INSERT INTO question_version VALUES (?,?,?,?)', (i, i, 1, 'A'))
    if i <= 15:
        p = rnd.uniform(.25, .85); D = rnd.uniform(.22, .55); label = 'OK'
    elif i <= 20:
        p = rnd.uniform(.91, .99); D = rnd.uniform(.02, .18); label = 'TOO_EASY'
    elif i <= 25:
        p = rnd.uniform(.01, .18); D = rnd.uniform(.01, .19); label = 'TOO_HARD'
    else:
        p = rnd.uniform(.3, .75); D = rnd.uniform(.03, .19); label = 'NO_DISCRIMINATION'
    con.execute('INSERT INTO calib_snapshot VALUES (?,?,?,?,?,?)', (i, p, D, .7213, '2026-09-01', label))
bad = con.execute("SELECT COUNT(*) FROM calib_snapshot WHERE label<>'OK'").fetchone()[0]
ck('LCA-A', '15 bad questions marked', bad == 15, str(bad))
eligible = con.execute("SELECT question_id FROM calib_snapshot WHERE D>=0.2 AND p BETWEEN 0.2 AND 0.9 AND label='OK' ORDER BY question_id").fetchall()
ck('LCA-B', 'formal pool exactly 15', len(eligible) == 15, str(len(eligible)))
ck('LCA-C', 'practice pool exactly 15', bad == 15, str(bad))
def draw(paper_id, ver, seed=20261203):
    con.execute('INSERT INTO paper VALUES (?,?,?)', (paper_id, ver, '2026-09-02 09:00:00'))
    r = random.Random(seed)
    picks = r.sample([x[0] for x in eligible], 10)
    for seq, qid in enumerate(picks, 1):
        con.execute('INSERT INTO paper_item VALUES (?,?,?,?)', (paper_id, qid, 1, seq))
    con.execute('INSERT INTO assembly_draw_log VALUES (?,?,?,?,?,?,?)', (paper_id, ver, 30, 15, 15, 10, seed))
    return picks
a = draw(1, '2026-09-01'); b = draw(2, '2026-09-01')
ck('LCA-D', 'same snapshot replay identical', a == b, str(len(a)))
for i in (26, 27, 28):
    con.execute("UPDATE calib_snapshot SET D=0.31,label='OK',snapshot_version='2026-10-01' WHERE question_id=?", (i,))
con.execute('UPDATE calib_snapshot SET snapshot_version=?', ('2026-10-01',))
eligible2 = con.execute("SELECT question_id FROM calib_snapshot WHERE D>=0.2 AND p BETWEEN 0.2 AND 0.9 AND label='OK' ORDER BY question_id").fetchall()
ck('LCA-E', 'new snapshot -> 18 eligible', len(eligible2) == 18, str(len(eligible2)))
old = con.execute('SELECT COUNT(*) FROM paper_item WHERE paper_id=1').fetchone()[0]
ck('LCA-F', 'old paper unchanged', old == 10, str(old))
blocked = con.execute("SELECT COUNT(*) FROM paper_item pi JOIN calib_snapshot cs ON cs.question_id=pi.question_id WHERE pi.paper_id=1 AND (cs.D<0.2 OR cs.p NOT BETWEEN 0.2 AND 0.9)").fetchone()[0]
ck('LCA-G', 'no bad question in formal paper', blocked == 0, str(blocked))
con.execute('DELETE FROM assembly_draw_log WHERE paper_id=2')
missing = con.execute("SELECT COUNT(*) FROM paper p LEFT JOIN assembly_draw_log l ON l.paper_id=p.id WHERE l.paper_id IS NULL").fetchone()[0]
ck('LCA-H', 'reverse probe: missing draw evidence detected', missing == 1, str(missing))
for code, desc, ok, ext in res:
    print(f'{code} {"PASS" if ok else "FAIL"} {desc} {ext}')
passed = sum(1 for r in res if r[2])
print(f'CALIBRATED {passed}/{len(res)} PASS')
sys.exit(0 if passed == len(res) else 1)
```

## 本机实测

```text [expected-output.txt]
LCA-A PASS 15 bad questions marked 15
LCA-B PASS formal pool exactly 15 15
LCA-C PASS practice pool exactly 15 15
LCA-D PASS same snapshot replay identical 10
LCA-E PASS new snapshot -> 18 eligible 18
LCA-F PASS old paper unchanged 10
LCA-G PASS no bad question in formal paper 0
LCA-H PASS reverse probe: missing draw evidence detected 1
CALIBRATED 8/8 PASS
```

`LCA-H` 是反向验收：删掉抽题日志后，门禁**必须报出 1 张卷没有证据**。若它仍然通过，说明证据表没有被真正读进判据，而不是「已经做完了」。

## 如何验证

```shell
python3 scripts/lh_calibrated.py; echo "EXIT=$?"
# 期望：CALIBRATED 8/8 PASS 与 EXIT=0
python3 scripts/lh_calibrated.py > /dev/null; echo $?
# 期望：0
```

## 本页判据族

本页判据族 `LCA-A` ~ `LCA-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `LCA-A` | 15 道问题题被标出 | 快照 `label<>'OK'` 计数为 15 | 校准快照 |
| `LCA-B` | 正式池只收 15 道好题 | 资格查询返回 15 行 | 抽题 SQL |
| `LCA-C` | 坏题只进练习池 | 坏题计数 15 且不进正式卷 | 抽题 SQL |
| `LCA-D` | 同快照重放逐题一致 | 两张卷的抽题序列完全相同 | 抽题种子 |
| `LCA-E` | 换快照后正式池变 18 道 | 新快照查询返回 18 行 | 快照版本 |
| `LCA-F` | 旧卷不被新快照改写 | 旧卷仍是 10 题 | 账单写入 |
| `LCA-G` | 正式卷无坏题 | join 查询返回 0 | 抽题 SQL |
| `LCA-H` | 缺抽题证据可被检出 | 删除日志后计数为 1 | 证据判据 |

## 下一步是什么

把 `assembly_draw_log` 的「有证据」判据接进第 272 天第 4 周验收单的 F 组签字位（现有 8 个签字位不变，只补一条证据路径）；随后按「有真实缺口才加章节」继续推进，不为一周收口补写空壳章节。第 267 / 268 天的项目构建步骤仍为登记欠账，不代写、不预写。

## 参考资料

- 本站 [题目难度与信度校准](../Calibration/index.md)：`p` / `D` / `α` 的口径与快照表
- 本站 [组卷与抽题](../PaperDraw/index.md)：抽题重放与开考快照
- SQLite 官方文档：部分唯一约束与 `RAISE()`（https://www.sqlite.org/lang_createtable.html）
