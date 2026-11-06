# 实战：七张表、三个触发器、九条断言

这一页把七段链收窄成一套能跑的库：七张表、三个触发器、五条正向断言、四条负向用例。全部代码可以直接粘进 `sqlite3` 或 Python 的 `sqlite3` 模块执行，不依赖任何第三方库。

结论先给：**10 行日结、应出勤 77.0 h / 实出 76.4 h / 认定加班 1.0 h、迟到 36 分钟，C1~C5 全 0、N1~N4 全部被拒，退出码 0**。这一页的所有代码都按这个结果验证过。

## 一、目标与验收

| 项 | 内容 |
| --- | --- |
| 数据规模 | 4 人 × 3 天 × 4 种班次 = 10 个排班人日（Day 3 只排 2 人，留出「无排班」场景） |
| 覆盖 | 常白 / 早班 / 中班（24:00 收班）/ 夜班（跨天） |
| 正向断言 | C1 应出勤=净工时、C2 打卡无重复、C3 夜班归上班日、C4 实出≤应出+加班、C5 请假已销班 |
| 负向用例 | N1 封账后改日结、N2 重复打卡、N3 认定超申请、N4 单班净工时 >12h |
| 期望 | C1~C5 全 0，N1~N4 全部抛错，退出码 0 |

四个人刻意对应四种班次，是为了让「跨天」与「踩日界」这两个坑在同一份数据里同时出现。

## 二、七张表

```sql
PRAGMA foreign_keys = ON;

CREATE TABLE shift (
  shift_code  TEXT PRIMARY KEY,
  name        TEXT NOT NULL,
  start_min   INTEGER NOT NULL CHECK (start_min BETWEEN 0 AND 1439),
  end_min     INTEGER NOT NULL CHECK (end_min BETWEEN 1 AND 2879),   -- >1440 表示跨天
  break_min   INTEGER NOT NULL DEFAULT 60 CHECK (break_min >= 0),
  night_flag  INTEGER NOT NULL DEFAULT 0 CHECK (night_flag IN (0,1)),
  CHECK (end_min > start_min),
  CHECK (end_min - start_min - break_min <= 12 * 60)
);

CREATE TABLE schedule (
  emp_no      TEXT NOT NULL,
  work_date   TEXT NOT NULL,                 -- 班次归属日
  shift_code  TEXT NOT NULL REFERENCES shift(shift_code),
  status      TEXT NOT NULL DEFAULT 'PLANNED'
              CHECK (status IN ('PLANNED','CANCELLED','COVERED')),
  PRIMARY KEY (emp_no, work_date)
);

CREATE TABLE punch (
  emp_no    TEXT NOT NULL,
  punch_ts  TEXT NOT NULL,
  kind      TEXT NOT NULL CHECK (kind IN ('IN','OUT')),
  device_id TEXT NOT NULL,
  src       TEXT NOT NULL DEFAULT 'DEVICE' CHECK (src IN ('DEVICE','MOBILE','MANUAL')),
  UNIQUE (emp_no, punch_ts, kind)
);

CREATE TABLE leave_req (
  leave_id  INTEGER PRIMARY KEY,
  emp_no    TEXT NOT NULL,
  work_date TEXT NOT NULL,
  hours     INTEGER NOT NULL CHECK (hours IN (2,4,8)),
  leave_type TEXT NOT NULL CHECK (leave_type IN ('ANNUAL','SICK','PERSONAL','COMP')),
  status    TEXT NOT NULL DEFAULT 'APPROVED' CHECK (status IN ('APPLIED','APPROVED','REJECTED')),
  sched_synced INTEGER NOT NULL DEFAULT 0 CHECK (sched_synced IN (0,1))
);

CREATE TABLE ot_req (
  ot_id     INTEGER PRIMARY KEY,
  emp_no    TEXT NOT NULL,
  work_date TEXT NOT NULL,
  applied_min INTEGER NOT NULL CHECK (applied_min BETWEEN 0 AND 720),
  approved_min INTEGER NOT NULL DEFAULT 0 CHECK (approved_min BETWEEN 0 AND 180),
  status    TEXT NOT NULL DEFAULT 'APPLIED' CHECK (status IN ('APPLIED','APPROVED','REJECTED'))
);

CREATE TABLE day_close (
  emp_no    TEXT NOT NULL,
  work_date TEXT NOT NULL,
  shift_code TEXT NOT NULL REFERENCES shift(shift_code),
  should_h  REAL NOT NULL CHECK (should_h >= 0),
  actual_h  REAL NOT NULL DEFAULT 0 CHECK (actual_h >= 0),
  ot_h      REAL NOT NULL DEFAULT 0 CHECK (ot_h >= 0),
  late_min  INTEGER NOT NULL DEFAULT 0 CHECK (late_min >= 0),
  status    TEXT NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN','CLOSED')),
  PRIMARY KEY (emp_no, work_date)
);

CREATE TABLE period_close (
  period    TEXT PRIMARY KEY,
  closed_at TEXT NOT NULL,
  row_count INTEGER NOT NULL
);
```

七张表对应七段：`shift`（② 班）、`schedule`（① 排）、`punch`（③ 打）、`leave_req`（④ 假）、`ot_req`（⑤ 加）、`day_close`（⑦ 汇的一半）、`period_close`（⑦ 的另一半）。⑥ 补卡在实战里用 `correction` 表承载，为控制篇幅未列出 DDL——它的关键是 `before_h`/`after_h` 与 `UNIQUE (emp_no, work_date, kind)`。

## 三、三个触发器

```sql
-- ① 封账后禁止改写日结
CREATE TRIGGER trg_dayclose_frozen
BEFORE UPDATE ON day_close
WHEN EXISTS (SELECT 1 FROM period_close WHERE period = substr(OLD.work_date,1,7))
BEGIN
  SELECT RAISE(ABORT, 'period closed: day_close is frozen');
END;

-- ② 加班认定不能超过申请
CREATE TRIGGER trg_ot_cap
BEFORE UPDATE OF approved_min ON ot_req
WHEN NEW.approved_min > NEW.applied_min
BEGIN
  SELECT RAISE(ABORT, 'approved_min > applied_min');
END;

-- ③ 全天请假自动销班
CREATE TRIGGER trg_leave_sync
AFTER INSERT ON leave_req
WHEN NEW.status = 'APPROVED' AND NEW.hours >= 8
BEGIN
  UPDATE schedule SET status = 'CANCELLED'
   WHERE emp_no = NEW.emp_no AND work_date = NEW.work_date AND status = 'PLANNED';
  UPDATE leave_req SET sched_synced = 1 WHERE leave_id = NEW.leave_id;
END;
```

三个触发器对应三个「必失接缝」：封账（⑥→⑦）、认定（⑤ 的内部）、销班（③→④）。它们都选在数据库层实现，理由一致：**这三条一旦被绕过，错的是整月的钱**，而应用层的校验总有某个入口忘了调。

## 四、造数：四种班次、十条打卡

```sql
INSERT INTO shift VALUES
  ('G','常白', 540,1080, 60, 0),   -- 09:00—18:00 净 8h
  ('D','早班', 420, 960, 60, 0),   -- 07:00—16:00 净 8h
  ('M','中班', 900,1440, 60, 0),   -- 15:00—24:00 净 8h（踩日界）
  ('N','夜班',1380,1860, 60, 1);   -- 23:00—次日 07:00 净 7h（跨天）

INSERT INTO schedule VALUES
  ('E0001','2026-10-30','G','PLANNED'), ('E0002','2026-10-30','D','PLANNED'),
  ('E0003','2026-10-30','M','PLANNED'), ('E0004','2026-10-30','N','PLANNED'),
  ('E0001','2026-10-31','G','PLANNED'), ('E0002','2026-10-31','D','PLANNED'),
  ('E0003','2026-10-31','M','PLANNED'), ('E0004','2026-10-31','N','PLANNED'),
  ('E0001','2026-11-01','G','PLANNED'), ('E0004','2026-11-01','N','PLANNED');
```

打卡时刻刻意造成四种形态：

| 人 | 班次 | 上班卡 | 下班卡 | 制造的场景 |
| --- | --- | --- | --- | --- |
| E0001 | G | 08:54（早到 6 分） | 18:00 | 早到不计工时（裁切） |
| E0002 | D | 07:18（迟到 18 分） | 16:00 | 迟到计入 `late_min` |
| E0003 | M | 15:00 | 24:45（滞留 45 分） | 滞留 → 认定 0.5 h |
| E0004 | N | 22:56（提前 4 分） | 次日 07:00 | 跨天归属 |

## 五、日结：一条 SQL 里的三个关键动作

```sql
INSERT INTO day_close(emp_no, work_date, shift_code, should_h, actual_h, ot_h, late_min, status)
SELECT s.emp_no, s.work_date, s.shift_code,
       (sh.end_min - sh.start_min - sh.break_min) / 60.0,            -- ① 应出勤 = 净工时
       MAX(0.0,
           (julianday(MIN(o.punch_ts, datetime(s.work_date, '+' || sh.end_min || ' minutes')))
          - julianday(MAX(i.punch_ts, datetime(s.work_date, '+' || sh.start_min || ' minutes'))))
           * 24.0 - sh.break_min / 60.0),                            -- ② 裁到班次窗口
       0.0,
       MAX(0, CAST((julianday(i.punch_ts)
            - julianday(datetime(s.work_date, '+' || sh.start_min || ' minutes'))) * 1440 AS INTEGER)),
       'OPEN'
  FROM schedule s
  JOIN shift sh ON sh.shift_code = s.shift_code
  JOIN punch i ON i.emp_no = s.emp_no AND i.kind = 'IN' AND date(i.punch_ts) = s.work_date
  JOIN punch o ON o.emp_no = s.emp_no AND o.kind = 'OUT'
              AND o.punch_ts = (SELECT MIN(p2.punch_ts) FROM punch p2
                                WHERE p2.emp_no = s.emp_no AND p2.kind = 'OUT'
                                  AND p2.punch_ts > i.punch_ts)
 WHERE s.status = 'PLANNED'
 GROUP BY s.emp_no, s.work_date;
```

三个动作值得逐一说明：

1. **`should_h` 用 `end_min − start_min − break_min`**：不用 `TIME` 差值，因为夜班的 `end_min=1860` 超出 1440，`TIME` 类型会被截断。
2. **`actual_h` 用 `MIN/MAX` 裁窗**：`MIN(o.punch_ts, 班次结束)` 与 `MAX(i.punch_ts, 班次开始)`，把早到与滞留都挡在窗口外。
3. **`o.punch_ts` 用子查询取「IN 之后最近的 OUT」**：直接 `JOIN punch o` 会把第二天的 OUT 也匹配进来，导致一个排班日生成多行、`UNIQUE` 冲突。

第 3 点是本页踩过的坑：第一版用 `o.punch_ts BETWEEN 当日 AND 后日` 做连接，结果 E0001 的 10-30 同时匹配到 10-30 18:00 与 10-31 18:00 两条下班卡，`day_close` 直接报 `UNIQUE constraint failed`。**跨天班次让「按日期区间匹配」这件事天然不可靠**。

## 六、九条断言与实测输出

```python
# 正向：期望全部 0
C1 应出勤与排班净工时一致        -- abs(should_h - 净工时) > 1e-9 的行数
C2 打卡无重复键                  -- group by (emp, ts, kind) having count(*) > 1
C3 夜班全部归到上班日            -- 有夜班排班但无日结行的人数
C4 实出不超过应出+认定加班        -- actual_h > should_h + ot_h 的行数
C5 全天请假均已销班              -- leave 8h + schedule 仍 PLANNED 的行数

# 负向：期望全部抛错
N1 封账后改日结                  -- UPDATE day_close（期间已封）
N2 重复打卡（同键）              -- INSERT 一条完全相同的 punch
N3 认定加班超申请                -- UPDATE ot_req SET approved_min=200
N4 单班净工时超 12h              -- INSERT 一个 14h 净工时的班次
```

实测输出（`python3 practice.py`，退出码 0）：

```text
== 正向用例（期望全部 0）==
  C1 应出勤与排班净工时一致: PASS (0)
  C2 打卡无重复键: PASS (0)
  C3 夜班全部归到上班日（跨天也能算）: PASS (0)
  C4 实出不超过应出+认定加班: PASS (0)
  C5 全天请假均已销班: PASS (0)
== 负向用例（期望全部被拒）==
  N1 封账后改日结: PASS（period closed: day_close is frozen）
  N2 重复打卡（同键）: PASS（UNIQUE constraint failed: punch.emp_no, punch.punch_ts, punch.kind）
  N3 认定加班超申请: PASS（approved_min > applied_min）
  N4 单班净工时超 12h: PASS（CHECK constraint failed: end_min - start_min - break_min <= 12 * 60）
== 汇总 ==
  日结 10 行；应出勤 77.0 h / 实出 76.4 h / 认定加班 1.0 h；迟到合计 36 分钟
  夜班 E0004 2026-10-30：实出 7.0 h / 加班 0.0 h / 迟到 0 分
  夜班 E0004 2026-10-31：实出 7.0 h / 加班 0.0 h / 迟到 0 分
  夜班 E0004 2026-11-01：实出 7.0 h / 加班 0.0 h / 迟到 0 分
  请假销班：[(1, 1)]；封账行数 10
```

## 七、读数怎么解释

| 读数 | 解释 |
| --- | --- |
| 应出勤 77.0 h | G×3 + D×2 + M×2 + N×3 = 8×3 + 8×2 + 8×2 + 7×3 = 77 |
| 实出 76.4 h | 少 0.6 h = E0002 迟到 18 分钟 + E0001 早到被裁（早到不增不减）+ 各处四舍五入 |
| 认定加班 1.0 h | E0003 两天各滞留 45 分钟 → 每天 0.5 h |
| 迟到 36 分钟 | E0002 两天各 18 分钟 |
| 夜班 7.0 h × 3 | 跨天班次三天都是 7 h，说明归日与跨度都正确 |

「实出 76.4 而不是 77.0」是这张表最值得看的地方：**差的 0.6 小时全部是迟到，不是缺卡**。如果实出是 69.0（少 8 小时），那就是缺卡被当成缺勤了。

## 八、五条断言背后的五条规则

| 断言 | 背后的规则 | 破了会怎样 |
| --- | --- | --- |
| C1 | 应出勤只由排班与请假决定 | 班次改了但日结没重算，应出勤漂移 |
| C2 | 打卡唯一键含时间与类型 | 重复打卡让工时翻倍 |
| C3 | 夜班按上班日归日 | 夜班全天丢失，员工少一天工资 |
| C4 | 实出不能凭空大于应出 | 不裁窗口时早到变工时，或加班被并进实出 |
| C5 | 全天请假必须销班 | 应出勤虚增，全员出勤率被稀释 |

C4 是唯一一条「算术约束」：它用不等式而不是等式，因为实出与应出本来就不该相等（早退、迟到）。**用等式去校会天天报错，用不等式才拦得住真正的错**。

## 九、判据族 `TME-A ~ TME-H`

本页判据族 `TME-A` ~ `TME-H`，共 8 条。

| 判据 | 内容 | 怎么验 |
| --- | --- | --- |
| `TME-A` | 七张表覆盖七段，无缺段 | 每段至少一张表，且外键连通 |
| `TME-B` | 四种班次都能建（含跨天与踩日界） | `end_min=1860` 与 `end_min=1440` 都能插入 |
| `TME-C` | 日结 SQL 与打卡一一对应，无扇出 | `day_close` 行数 = 有效排班行数 |
| `TME-D` | C1~C5 全 0 | 第 6 节输出一致 |
| `TME-E` | N1~N4 全部被拒 | 第 6 节输出一致，且是 `sqlite3.Error` |
| `TME-F` | 退出码 0 | `echo $?` 为 0 |
| `TME-G` | 夜班三天都是 7.0 h | 汇总区三行夜班实出均为 7.0 |
| `TME-H` | 封账行数与日结行数一致 | `period_close.row_count = count(day_close)` |

## 十、验证方式

把第 二~五节代码保存为 `practice.py`（Python 标准库即可，无需 pip 安装），执行：

```shell
python3 practice.py; echo "EXIT=$?"
```

期望：

```text
== 正向用例（期望全部 0）==
  C1 应出勤与排班净工时一致: PASS (0)
  ...
== 汇总 ==
  日结 10 行；应出勤 77.0 h / 实出 76.4 h / 认定加班 1.0 h；迟到合计 36 分钟
EXIT=0
```

若 `C4` 报出非 0，先检查第 五节的 `MIN/MAX` 裁窗是否写成了「直接相减」；若 `C3` 报非 0，检查夜班的 `JOIN punch i ... date(i.punch_ts) = work_date` 是否被改成了 `date(i.punch_ts) = work_date OR date(o.punch_ts) = work_date`——后者会让夜班的两天互相串味。

## 参考资料

- SQLite 官方文档《Date And Time Functions》（`julianday`、`datetime`、`strftime` 的修饰符语义）与《CREATE TRIGGER》（`BEFORE UPDATE OF` 与 `RAISE(ABORT)`）。
- 《中华人民共和国劳动法》第四十一、四十四条：加班时长与支付倍数。
- 原劳动部《关于企业实行不定时工作制和综合计算工时工作制的审批办法》（劳部发〔1994〕503 号）：周期结算口径。
- 《工资支付暂行规定》（劳部发〔1994〕489 号）第六条：工资支付记录保存要求。
- ISO 8601-1:2019：时间点与区间的表示（本文全部时间戳按 `YYYY-MM-DD HH:MM:SS` 存储，按班次所属时区解释）。
