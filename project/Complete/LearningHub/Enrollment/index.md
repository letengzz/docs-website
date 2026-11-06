# 报名接口：一次「先查后改」换来 38 个超额名额

第 2 周开始写代码。第一天只做一件事：`POST /v1/enrollments`。它是整个项目里第一个「**有并发、有容量、有唯一性**」的接口，也是把第 1 周四条契约兑现成真实约束的第一处。

![报名接口的四步写入与三种写法实测](../assets/lh-enroll.svg)

::: tip 今天的判据
同一个接口，用「先查后改」写，240 并发抢 100 个名额会落 138 行；用「条件更新」写，落 100 行。差的 38 个名额不是性能问题，是**你要么多开了 38 个座位，要么把 38 个学员退款**。
:::

## 一、当日做了什么

| # | 产出 | 文件/位置 | 状态 |
| --- | --- | --- | --- |
| 1 | 报名接口契约（1 条路径、3 个错误码） | 本章第二节 | 定稿 |
| 2 | 四步写入的顺序与事务边界 | 本章第三节 | 定稿 |
| 3 | 三种写法的并发实测（240 并发 / 100 名额） | 本章第四节 | 实测 3 轮 |
| 4 | 部分唯一索引 `WHERE state='ACTIVE'` 与「取消后重报」 | 本章第五节 | 实测通过 |
| 5 | 幂等键 `Idempotency-Key` + `req_hash` | 本章第六节 | 实测通过 |

## 二、接口契约

```text
POST /v1/enrollments
Headers: Idempotency-Key: <uuid>          # 必填，24 小时内有效
Body:    { "learner_id": "L0001", "course_id": "C-001" }

201 Created   { "enroll_id": "E-000123", "state": "ACTIVE", "enrolled": 87, "cap": 100 }
200 OK        { "enroll_id": "E-000123", ... }        # 幂等重放，返回首次结果
409 CAPACITY_FULL
409 ALREADY_ENROLLED
409 IDEMPOTENCY_KEY_REUSED                            # 同 key 不同 body
404 COURSE_NOT_FOUND
```

三条 409 的语义必须分开，前端才能给出不同的提示：

| 错误码 | 触发 | 前端该做什么 |
| --- | --- | --- |
| `CAPACITY_FULL` | 名额已满 | 提示「已满，可加入候补」 |
| `ALREADY_ENROLLED` | 该学员已有有效报名 | 直接跳到课程页（当作成功） |
| `IDEMPOTENCY_KEY_REUSED` | 同 key 但 body 不同 | 提示「请求异常，请重试」并换 key |

::: danger 三种 409 混成一个，会引发两类事故
把 `ALREADY_ENROLLED` 报成 `CAPACITY_FULL`，用户会以为课满了，实际是他自己已经报过；把 `IDEMPOTENCY_KEY_REUSED` 报成 `ALREADY_ENROLLED`，客户端会以为成功，而实际什么都没写。**错误码不是给日志看的，是给分支用的。**
:::

## 三、四步写入与事务边界

一次报名要写四张表，顺序不能换：

| 步 | 写什么 | 失败时的语义 |
| --- | --- | --- |
| ① | `idem(idem_key, req_hash, enroll_id)` | 已存在同 key 同 body → 直接返回首次结果 |
| ② | `UPDATE course SET enrolled = enrolled + 1 WHERE course_id = ? AND enrolled < cap` | `rowcount = 0` → `CAPACITY_FULL` |
| ③ | `INSERT INTO enrollment(...)` | 唯一索引冲突 → `ALREADY_ENROLLED`，并**回滚 ②** |
| ④ | `INSERT INTO progress(...)` 一行 `NOT_STARTED` | 失败 → 整笔回滚（否则报了名却没有进度行） |

第二步和第三步必须在**同一个事务**里。分两个事务写，会出现「名额扣了但报名没进」——这种数据在报表上表现为「占用率虚高」，而且永远不会自己恢复。

```sql
BEGIN IMMEDIATE;
  INSERT INTO idem(idem_key, req_hash, enroll_id, created_at) VALUES (?,?,?,?);
  UPDATE course SET enrolled = enrolled + 1
   WHERE course_id = ? AND enrolled < (SELECT cap FROM course WHERE course_id = ?);
  -- 若 rowcount = 0 → ROLLBACK，返 409 CAPACITY_FULL
  INSERT INTO enrollment(enroll_id, learner_id, course_id, state, created_at)
    VALUES (?,?,?,'ACTIVE',?);
  INSERT INTO progress(enroll_id, learner_id, course_id, state, lesson_done, updated_at)
    VALUES (?,?,?,'NOT_STARTED',0,?);
COMMIT;
```

::: warning `BEGIN IMMEDIATE` 不是可有可无的
SQLite 默认的 `BEGIN` 是 `DEFERRED`：先读后写时，两个事务可以同时读到「还有名额」，然后一个写成功、另一个写时才发现锁冲突。用 `IMMEDIATE` 让事务在开始时就拿写锁，把「判断 + 扣减」放进同一个临界区。PostgreSQL 上对应的是 `SELECT ... FOR UPDATE` 或 `SERIALIZABLE`。
:::

## 四、三种写法的实测

240 个线程同时抢 100 个名额（SQLite WAL + `busy_timeout=8000`，Python 3.13.12 / SQLite 3.50.4）：

| 写法 | 落库行数 | 超发 | 耗时 | 问题 |
| --- | --- | --- | --- | --- |
| 先查后改 | **138** | **+38** | 0.40 s | 判断与写入之间有窗口 |
| 条件更新 | **100** | 0 | 0.88 s | 无 |
| 条件插入 | **100** | 0 | 1.30 s | 无，但慢 0.42 s |

「先查后改」三次实测分别落 149 / 136 / 138 行，超发 **49 / 36 / 38**。它不稳定，但**每次都会超**——因为窗口真实存在。

```python
# 危险写法：看着最像人话
cnt = conn.execute("SELECT COUNT(*) FROM enrollment WHERE course_id=? AND state='ACTIVE'", (cid,)).fetchone()[0]
if cnt < cap:                       # ← 两个线程可能同时到这里
    conn.execute("INSERT INTO enrollment(...) VALUES(...)")
```

```python
# 条件更新：把「判断」和「占用」压成一条语句
cur = conn.execute("UPDATE course SET enrolled=enrolled+1 WHERE course_id=? AND enrolled<?", (cid, cap))
if cur.rowcount == 1:
    conn.execute("INSERT INTO enrollment(...) VALUES(...)")
```

::: tip 为什么条件插入更慢却更稳
条件插入把 `COUNT(*) < cap` 塞进 `INSERT ... SELECT ... WHERE`，一条语句完成判断与写入，代价是每次都要数一遍当前行数（100 行不算多，10 万行就慢了）。条件更新只碰 `course` 表的一行，所以更快——**这是「计数表」相对「实时统计」的价值**：把 O(n) 的判断变成 O(1) 的读一行。
:::

## 五、部分唯一索引：取消之后还能重报

本项目的关键约束不在「报名唯一」，而在「**有效报名唯一**」：

```sql
CREATE UNIQUE INDEX uq_enroll_active
  ON enrollment(learner_id, course_id)
  WHERE state = 'ACTIVE';
```

用全表 `UNIQUE(learner_id, course_id)` 会怎样：

| 场景 | 全表 UNIQUE | 部分唯一索引（`WHERE state='ACTIVE'`） |
| --- | --- | --- |
| 连点 3 次 | 1 行 | 1 行 |
| 取消后重报 | **报错，永远报不上** | 新增 1 行，历史保留 |
| 退课后重新报名（第三次） | 报错 | 新增 1 行，三行历史一个 ACTIVE |

实测：连点 3 次，无唯一索引落 3 行，有索引落 1 行；取消后再报，得到 `ACTIVE 1 行 + CANCELLED 1 行`。

::: danger 这条 `WHERE` 是「历史可查」与「状态可回退」的分界线
没有它，学员退课之后就不能再报同一门课——而这个限制在业务上毫无道理。有了它，`enrollment` 自然变成一张**区间表**（每次报名是一段区间），"这个学员这门课报过几次" 变成一条 `COUNT`。这与[组织与任职异动](../../../docs/Backend/OrgPeople/Overview/index.md)里「任职是区间不是字段」是同一个模式。
:::

## 六、幂等键：重放不是重复

```sql
CREATE TABLE idem(
  idem_key   TEXT PRIMARY KEY,
  req_hash   TEXT NOT NULL,
  enroll_id  TEXT NOT NULL,
  created_at TEXT NOT NULL
);
```

三种情况：

| 情况 | 判定 | 返回 |
| --- | --- | --- |
| 新 key | 插入成功 | 走完整流程，201 |
| 同 key + 同 `req_hash` | 主键冲突，读旧记录 | 返回首次结果，200 |
| 同 key + 不同 `req_hash` | 主键冲突且 hash 不同 | **409 `IDEMPOTENCY_KEY_REUSED`** |

第三种情况最容易被漏掉。没有 `req_hash`，客户端复用一个 key 提交了两个不同的课程，系统会返回第一个的结果——用户以为报了 A 课，实际被记成了 B 课。

::: warning 幂等表要过期清理
24 小时窗口意味着这张表会一直长。每天清理 `created_at < now - 24h`，并把「清理前的 key」视为不存在。清理窗口必须大于客户端的最大重试间隔，否则重试会变成新请求。
:::

## 七、容量口径：`ACTIVE` 还是全部

`cap = 100`，`enrolled = 100`。此时如果统计「报名行数」：

| 口径 | 数值 | 结论 |
| --- | --- | --- |
| `state='ACTIVE'` | 100 | 占用率 100.0% |
| 全部行（含 CANCELLED） | 101 | 占用率 101.0%，**看起来超发** |

这就是「同一件事三个分母」的典型：`course.enrolled` 是计数表（只增在有效期内），`COUNT(*)` 是历史行数。**任何一个「占用率」指标都必须写明分母**，否则运营会拿着 101% 去追一个不存在的 bug。

## 八、判据清单（`LNE-A` ~ `LNE-H`）

本页判据族 `LNE-A` ~ `LNE-H`，共 8 条。它们描述「240 并发下有没有多开一个名额」。

| 编号 | 判据 | 判定方式 | 实测 |
| --- | --- | --- | --- |
| `LNE-A` | 240 并发抢 100 名额，`ACTIVE` 行数不超过 100 | `SELECT COUNT(*) ... WHERE state='ACTIVE'` ≤ `cap` | 100 ✅ |
| `LNE-B` | 「先查后改」写法必须被代码评审拦下 | 全库 grep 无「先 COUNT 再 INSERT」模式 | 已替换 ✅ |
| `LNE-C` | 同一学员同一课最多一条 `ACTIVE` | 部分唯一索引 `uq_enroll_active` | 连点 3 次落 1 行 ✅ |
| `LNE-D` | 取消后可重报，且历史保留 | 取消后插入成功，`COUNT(*) = 2` | `ACTIVE 1 + CANCELLED 1` ✅ |
| `LNE-E` | 同 key 同 body 返回首次结果，不新增行 | `idem` 行数与 `enrollment` 行数 1:1 | 5 次重放落 1 行 ✅ |
| `LNE-F` | 同 key 不同 body 返回 409 | 插入冲突被捕获并映射错误码 | ✅ |
| `LNE-G` | 报名成功必有 `progress` 行 | `LEFT JOIN progress ... WHERE NULL` 为 0 | ✅ |
| `LNE-H` | 容量口径写明分母（`ACTIVE`） | 接口返回 `enrolled` 取自 `course.enrolled`，非 `COUNT(*)` | ✅ |

## 九、如何验证

本页所有读数来自同一段可重跑脚本（不入库）：

```shell
cd /tmp && python3 lh_w2s1.py
```

预期前 6 行：

```text
=== 1. 三种写法抢 100 个名额（240 并发）===
先查后改    : 落库 138 行 / 成功 138 / 超发 +38 / 耗时 0.40s
条件更新    : 落库 100 行 / 成功 100 / 超发 +0 / 耗时 0.88s

=== 2. 部分唯一索引 + 条件插入（第三种写法）===
条件插入: 落库 100 行 / 成功 100 / 超发 +0 / 耗时 1.30s
```

接口层验证（服务起来之后）：

```shell
# 名额满：第 101 次应返 409 CAPACITY_FULL
curl -s -o /dev/null -w '%{http_code}\n' -X POST http://127.0.0.1:8080/v1/enrollments \
  -H 'Idempotency-Key: k-101' -H 'Content-Type: application/json' \
  -d '{"learner_id":"L0101","course_id":"C-001"}'
# 期望 409

# 幂等重放：同 key 同 body 第二次应返 200 且 enroll_id 相同
curl -s -X POST http://127.0.0.1:8080/v1/enrollments \
  -H 'Idempotency-Key: k-001' -H 'Content-Type: application/json' \
  -d '{"learner_id":"L0001","course_id":"C-001"}'
```

::: warning 「先查后改」的超发数每次不同
149 / 136 / 138 是三次实测值，不是固定值——线程调度不同，窗口命中的次数就不同。**不要把这个数字当断言**，断言应该是 `ACTIVE ≤ cap`（`LNE-A`），而不是「落库恰好 138 行」。
:::

## 十、下一步

第 2 周第 2 步：**进度上报接口** `POST /v1/progress`。

三条入口条件（本章留下的）：

1. `progress` 行的 `state` 必须是 `NOT_STARTED` 起步，不能由报名接口写 `IN_PROGRESS`（否则「学过」没有起点）。
2. 进度只能单调递增：`lesson_done` 小于当前值的上报要拒（`409 PROGRESS_REGRESS`），但要允许「同一节课重复上报」——客户端会重试。
3. 必修课全部完成后由**进度服务**推进 `enrollment` 状态，报名接口不碰 `enrollment.state` 的这一位（第 1 周定的单向依赖）。

## 参考资料

- SQLite 官方文档：`BEGIN IMMEDIATE` / `DEFERRED` / `EXCLUSIVE` 的事务语义与 WAL 模式下的并发行为。
- PostgreSQL 官方文档：`SELECT ... FOR UPDATE` 与 `SERIALIZABLE` 隔离级别——本页「条件更新」在生产库上的等价写法。
- 库内[幂等状态机](../../../docs/Backend/IdempotencyStateMachine/IdempotencyKey/index.md)：`Idempotency-Key` 的通用语义与过期策略，本章只做本项目的最小实现。
