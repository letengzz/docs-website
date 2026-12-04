# 双门出卷闸门：抽题证据 + 卷内无近重复

**周期 9 第 283 天 · 联调测试里程碑（已收口）**。这一步把第 281 天的「校准结果接入组卷」（坏题不进正式卷、抽题必须落证据）与第 282 天的「题库近似题检测」（入库算相似度、卷内查近重复）接成**出卷前两道并列门**：两门都过才放行 8 个签字位。**当天做了什么、如何验证、下一步是什么**三节在文末。

::: info 当前使用的版本
- Python **3.13.12** / SQLite **3.50.4**（应用进程版本，非命令行 sqlite3）
- 运行时数据：13 道题、3 张卷（1 含近重复、2 干净、3 无抽题证据）、seed=`20261204`
- 实测脚本在仓库外运行，判据输出 `RESULT: PASS / EXIT=0`；`project/` 只写文档、不写工程代码
:::

## 一、需求设计：为什么是「两道并列门」而不是「一串检查」

第 281 天的 `LCA` 闸门守的是「**这道题该不该进正式卷**」：题目自己的难度 `p`、区分度 `D`，以及抽题动作有没有落 `assembly_draw_log`。第 282 天的 `LAD` 闸门守的是「**这道题和卷里另一道题是不是同一道**」：两题之间的相似度。

两者回答的是不同问题，失败形态也不同：

| 门 | 守什么 | 失败时的现象 | 只靠另一道门能否发现 |
| --- | --- | --- | --- |
| G1 抽题证据 | 每张卷的每道题都有抽题日志 | 坏题混进正式卷，却没人能说清从哪个候选集抽的 | 不能：近重复检测看不出「有没有证据」 |
| G2 卷内无近重复 | 卷内任意两题不相似 | 卷子合法但两道题几乎一样，考生白做一遍 | 不能：抽题证据齐全不保证题不重复 |

**结论：两道门必须并列，任一失败都不放行签字。** 历史上把它们串成一条流水线时，G1 通过就跳过 G2——读者会以为「有证据 = 没重复」，而这是两个独立命题。

![双门出卷闸门：抽题证据 + 卷内无近重复](./assets/lh-dual-gate.svg)

## 二、核心编码：gate() 与 seal() 的责任边界

### 2.1 两张新表

```sql [gate_schema.sql]
CREATE TABLE gate_result(
  paper_id INTEGER NOT NULL,
  gate TEXT NOT NULL,          -- 'G1_EVIDENCE' / 'G2_NODUP'
  passed INTEGER NOT NULL CHECK(passed IN(0,1)),
  detail TEXT,
  PRIMARY KEY(paper_id, gate)
);
-- dup_pair 是第 282 天已建的表，本步只读它
CREATE TABLE dup_pair(
  a INTEGER NOT NULL, b INTEGER NOT NULL, sim REAL NOT NULL,
  PRIMARY KEY(a,b), CHECK(a < b)   -- 一对题只存一行
);
```

`gate_result` 是**门禁的账本**：每张卷、每道门各一行，`passed` 与 `detail` 并存。它让「为什么这张卷没签字」变成一条可查的记录，而不是散落在日志里的一句话。

### 2.2 判定函数

```python [gate.py]
def gate(paper_id):
    res = {}
    n_items = con.execute(
        "SELECT count(*) FROM paper_item WHERE paper_id=?", (paper_id,)).fetchone()[0]
    n_draw = con.execute(
        "SELECT count(DISTINCT qid) FROM assembly_draw_log "
        "WHERE paper_id=? AND snapshot_id='S1'", (paper_id,)).fetchone()[0]
    res['G1_EVIDENCE'] = (n_draw == n_items and n_draw > 0,
                          f'draw={n_draw} items={n_items}')
    pairs = con.execute("""SELECT a,b,sim FROM dup_pair
        WHERE a IN (SELECT qid FROM paper_item WHERE paper_id=?)
          AND b IN (SELECT qid FROM paper_item WHERE paper_id=?)""",
        (paper_id, paper_id)).fetchall()
    res['G2_NODUP'] = (len(pairs) == 0, f'pairs={pairs}')
    return res

def seal(paper_id):
    res = gate(paper_id)
    ok = all(v[0] for v in res.values())       # 两门并列，任一失败即拒
    for g, (p, d) in res.items():
        con.execute("INSERT OR REPLACE INTO gate_result VALUES(?,?,?,?)",
                    (paper_id, g, 1 if p else 0, d))
    if ok:
        for i in range(8):                      # 8 个签字位不变
            con.execute("INSERT OR REPLACE INTO signoff VALUES(?,?,1)",
                        (paper_id, f'SLOT{i+1}'))
        con.execute("UPDATE paper SET state='SEALED', sealed_at=datetime('now') "
                    "WHERE paper_id=?", (paper_id,))
    con.commit()
    return ok, res
```

**三条实现纪律**：

1. `gate()` **只读**，不改状态；`seal()` 才写 `gate_result` / `signoff` / `paper.state`。职责混在一起会让「预检」变成「预 committing」。
2. 两门的判定结果都写进 `gate_result`，**失败的门也写**（`passed=0`）。只记通过的门，等于掩盖失败原因。
3. 8 个签字位只在 `ok=True` 时一次性写入，不做「部分签字」——签字位数量是验收契约，不能随门数变化。

## 三、联调测试：三张卷的实测输出

```text [assertions.txt]
=== LearningHub 双门出卷闸门 第 283 天 ===
LAG-A PASS pairs=[(1, 11, 1.0)]
LAG-B PASS state=DRAFT sig=0
LAG-C PASS {'G1_EVIDENCE': (True, 'draw=10 items=10'), 'G2_NODUP': (True, 'pairs=[]')}
LAG-D PASS state=SEALED sig=8
LAG-E PASS draw=0 items=10
LAG-F PASS gate_result rows=2
LAG-G PASS sim=1.0
LAG-H PASS dup_pair rows=0 jaccard=0.050
LAG-I_REVERSE PASS after delete dup_pair: state=SEALED

RESULT: PASS / EXIT=0
```

| 卷 | 内容 | G1 | G2 | 结果 |
| --- | --- | --- | --- | --- |
| 卷 1 | 含题 1 与题 11（一字不差，`sim=1.0`） | 通过（draw=10 / items=10） | **拒**（pairs=[(1,11,1.0)]） | `DRAFT` / 签字位 0 |
| 卷 2 | 10 道互不相同的题 | 通过（draw=10 / items=10） | 通过（pairs=[]） | `SEALED` / 签字位 8 |
| 卷 3 | 含题 1 与题 11，但**无抽题日志** | **拒**（draw=0 / items=10） | 也会拒 | `DRAFT` / 签字位 0 |

**最反直觉的读数**：第 282 天文档写「短题改写让 3-gram Jaccard 掉到 0.61」，本步把两道题先做归一化（`什么→啥`、`中→里`、去空白）再算 shingle，实际 `jaccard=0.050`——比 0.61 低得多。原因是归一化把两道题改得几乎不剩共同 3-gram；这**不是更好**，而是说明「归一化 + 模糊匹配」这条组合对短题更不敏感。`LAG-H` 如实记录「短题改写不入 `dup_pair`」，与第 282 天 `LAD-G` 的「短题改写会漏检」是同一结论的两种量法。

::: danger 两个易错点
1. **只记通过的门**：`gate_result` 里没有 `passed=0` 的行，读者无法回答「这张卷为什么签不了」。正确：两门都写，失败也写。
2. **反向探针写成「删表后报错」**：正确的反向验收是**删掉 `dup_pair` 后卷 1 必须能封**（`state=SEALED`）——它证明「拦住卷 1 的确实是 `dup_pair`，不是别处」。若删表后仍拦，说明门没真正接上（`LAG-I_REVERSE`）。
:::

## 四、部署验收：验收清单

| 项 | 验收动作 | 预期 |
| --- | --- | --- |
| V1 | 执行 `/tmp/lh_gate.py` 的等价脚本 | 9 条断言全 PASS、`EXIT=0` |
| V2 | 查卷 1 的 `paper.state` 与 `signoff` 行数 | `DRAFT` / 0 |
| V3 | 查卷 2 的 `paper.state` 与 `signoff` 行数 | `SEALED` / 8 |
| V4 | 查 `gate_result WHERE paper_id=1` | 2 行（两门各一行） |
| V5 | 删 `dup_pair` 后重跑卷 1 | `SEALED`（反向探针成立） |

## 五、本页判据族

本页判据族 `LAG-A` ~ `LAG-H`，共 8 条（另有 1 条反向探针 `LAG-I_REVERSE` 计入验证、不占签字位）。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `LAG-A` | 卷内近重复被 G2 拒 | `pairs=[(1,11,1.0)]` | `gate()` 的 G2 查询 |
| `LAG-B` | 被拒卷不封卷不签字 | `state=DRAFT sig=0` | `seal()` 的 `ok` 分支 |
| `LAG-C` | 干净卷两门都过 | G1/G2 均 True | 判定函数 |
| `LAG-D` | 放行卷 8 签字位 | `SEALED sig=8` | `seal()` 签字循环 |
| `LAG-E` | 无抽题证据被 G1 拒 | `draw=0 items=10` | `assembly_draw_log` 查询 |
| `LAG-F` | 两门结果都落账本 | `gate_result rows=2` | `gate_result` 写入 |
| `LAG-G` | 精确重复 `sim=1.0` 入表 | `sim=1.0` | `dup_pair` 写入 |
| `LAG-H` | 短题改写漏检被如实记录 | `dup_pair rows=0, jaccard=0.050` | 归一化与阈值 |

## 六、当天做了什么

把第 281 天 `LCA`（抽题证据）与第 282 天 `LAD`（近重复）接成出卷前两道并列门；新增 `gate_result` 账本表；实现只读 `gate()` 与写状态的 `seal()`；三张卷（含近重复 / 干净 / 无证据）实测 9 条断言全 PASS；反向探针证明是 `dup_pair` 在拦。

## 七、如何验证

按「四、部署验收」的 V1~V5 逐条执行。脚本内容已完整写在上文「二、核心编码」与三张卷的构造说明里，读者在**自己的工程**里创建后运行，仓库不提供可执行副本。

## 八、下一步是什么

第 267 / 268 天的项目构建步骤仍按「登记不造页」口径列为欠账，不代写、不预写。下一步按周期 9 的联调测试里程碑，把两道门的读数接进第 3 周验收单，与既有门禁并列——不新开重复章节，在既有验收页内更新。

## 参考资料

- 本站 [校准驱动的组卷闸门](../CalibratedAssembly/index.md)：`LCA` 族，坏题不进正式卷
- 本站 [题库近似题检测](../DuplicateAudit/index.md)：`LAD` 族，`dup_pair` 相似度
- 本站 [题目版本与修订传播](../QuestionVersioning/index.md)：快照版本口径
- SQLite 3.50.4 文档：`INSERT OR REPLACE`、`CHECK` 约束
