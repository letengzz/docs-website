# 标识建模：一物多码与全局 ID

这一页回答一个很土但很贵的问题：同一个客户在 CRM 里叫 `C-1001`、在 ERP 里叫 `P-88231`、在 WMS 里叫 `W-447`，系统凭什么知道它们是同一个人？答案是**不能凭，得建一张映射表，并且承认「凭」这件事本身是一次会错的判断**。

## 一、四类键，各管一件事

| 键 | 英文 | 定义 | 能不能对外 | 会不会变 |
| --- | --- | --- | --- | --- |
| 源系统主键 | Source Key | 各业务系统内部的主键，如 `C-1001` | 只在源系统内有效 | 可能（系统迁移、换号） |
| 业务键 / 自然键 | Business Key / Natural Key | 有业务含义、可用于人工核对的标识，如统一社会信用代码、手机号 | **可以** | 可能（换证、换号） |
| 全局 ID | Golden ID / Entity ID | 主数据中心内部发的唯一标识，如 `E001` | **建议不对外** | 永不变 |
| 版本键 | Version Key | `(entity_id, ver)`，标一次改动 | 内部 | 单调递增 |

![一物多码：三个源系统，一个黄金记录](../assets/mdh-identity.svg)

::: warning 为什么全局 ID 不该对外
一旦把 `entity_id` 印在发票、发给第三方、写进对方的数据库，它就变成了**业务键**——对方会拿它做匹配、会写死在脚本里、会要求「换号要提前三个月通知」。全局 ID 的价值恰恰在于「谁都不许改它」，对外等于把这份自由交出去。正确做法：对外给业务键或专门的 `external_ref`，内部映射回 `entity_id`。
:::

## 二、映射表：把「判断」落成可撤回的记录

**一物多码（Multiple Identifiers for One Entity）** 的关键是：源记录到实体的映射不是一条 `UPDATE`，而是一条**带来源与置信度的判断**。

```sql [schema/identity.sql]
-- 源系统记录：一个源键只属于一个源系统
CREATE TABLE md_source_record (
  src_id       TEXT NOT NULL,          -- 'CRM' / 'ERP' / 'WMS'
  src_key      TEXT NOT NULL,          -- 'C-1001'
  entity_id    TEXT NOT NULL REFERENCES md_entity(entity_id),
  payload_json TEXT NOT NULL,
  seen_at      INTEGER NOT NULL,
  match_rule   TEXT NOT NULL,          -- 这次是用哪条规则判成同一个的
  confidence   REAL NOT NULL CHECK (confidence BETWEEN 0 AND 1),
  state        TEXT NOT NULL CHECK (state IN ('ACTIVE','SPLIT','MERGED')),
  PRIMARY KEY (src_id, src_key)
);

-- 全局实体：只有 ID 与状态，不放业务字段
CREATE TABLE md_entity (
  entity_id  TEXT PRIMARY KEY,
  state      TEXT NOT NULL CHECK (state IN ('ACTIVE','DELETED')),
  created_at INTEGER NOT NULL
);

-- 只有 ACTIVE 的映射能被引用；拆分/合并后旧行留着，不删
CREATE UNIQUE INDEX uq_active_source
  ON md_source_record(src_id, src_key) WHERE state = 'ACTIVE';
```

三个字段是刻意的：

- `match_rule`：将来有人问「当初凭什么把这两条并成一个」，要能答出来；
- `confidence`：低于阈值的判断必须先挂起，不能直接生效（见[客户身份归并](../../CustomerIdentity/index.md)的阈值成本曲线）；
- `state`：`SPLIT` / `MERGED` 保留历史，**不删行**——删掉就等于抹掉了「曾经判错过」的证据。

## 三、全局 ID 怎么发

| 方案 | 优点 | 坑 | 适用 |
| --- | --- | --- | --- |
| 数据库自增序列 | 短、可读、有序 | 多主写入会撞号；分库后不全局唯一 | 单数据中心、小规模 |
| UUIDv4 | 无需协调、随时可生成 | 无序，索引局部性差；36 字符太长 | 分布式、量不大 |
| UUIDv7 / ULID | 时间有序 + 分布式 | 依赖时钟，需防回拨 | 推荐 |
| 雪花 ID（Snowflake） | 有序、64 位 | 要管 worker id；时钟回拨会重复 | 大吞吐 |

本机实测的是**并发发号**这一类坑：两个主数据中心实例各自用 `MAX(entity_id)+1` 取号，在没有唯一约束时会发出同一个 ID。正确写法要么用数据库序列，要么用 `INSERT ... ON CONFLICT DO NOTHING` 让唯一键兜底：

```sql [schema/allocate_id.sql]
-- 反例：先查后插，两个事务都读到 1001
-- SELECT 'E' || (MAX(id)+1) FROM md_entity;  -- 两个会话都得到 E1002
-- INSERT INTO md_entity VALUES ('E1002', ...);

-- 正例：让数据库自己发号，唯一键是最后一道闸
INSERT INTO md_entity (entity_id, state, created_at)
VALUES ('E' || lower(hex(randomblob(8))), 'ACTIVE', unixepoch())
ON CONFLICT(entity_id) DO NOTHING;
-- 检查 rowcount，为 0 时重试（概率极低但必须有）
```

## 四、业务键会变，映射不能跟着变

统一社会信用代码换发、手机号过户、物料编码改版——业务键变化时最容易做错的是「把 `entity_id` 也换掉」。正确做法是**新增一条源记录、保留旧映射并标记失效**：

```sql [schema/business_key_change.sql]
BEGIN;
-- 1. 旧业务键标为失效（不删）
UPDATE md_source_record
SET state = 'SPLIT', seen_at = unixepoch()
WHERE src_id = 'CRM' AND src_key = 'C-1001' AND state = 'ACTIVE';

-- 2. 新业务键指向同一个实体，判断来源写清楚
INSERT INTO md_source_record
  (src_id, src_key, entity_id, payload_json, seen_at, match_rule, confidence, state)
VALUES
  ('CRM', 'C-9001', 'E001', '{"name":"甲"}', unixepoch(),
   'MANUAL_VERIFIED', 1.0, 'ACTIVE');
COMMIT;
-- 期望：SELECT entity_id FROM md_source_record WHERE src_key IN ('C-1001','C-9001'); 都返回 E001
```

## 五、易错点

::: danger 五个真会出事的写法
1. **用业务键当主键**：`PRIMARY KEY (tax_no)`，换证那天整张表的外键全部要改。正确写法：主键用 `entity_id`，业务键建唯一索引且允许多个历史值。
2. **删掉旧映射**：并错了直接 `DELETE`，三个月后无法回答「当时为什么把两家供应商合成一家」。正确写法：`state='SPLIT'` 保留，另写一条更正记录。
3. **把 `entity_id` 写进对外报文**：见第二节的警告，正确写法是 `external_ref` 单独一列。
4. **置信度不落库**：自动归并只存结果不存分数，人工复核时无法按分数排序。正确写法：`confidence` 必填且加 `CHECK`。
5. **源记录没有 `seen_at`**：无法回答「这条映射是哪天判的」，也就无法做「按当日口径重述」。正确写法：`seen_at` 用源系统事件时间，不用本地入库时间。
:::

::: tip 一条取舍建议
小团队不必一上来就做自动归并。先把「映射表 + `match_rule` + `confidence` + 不删行」四件套建起来，人工判定也走这张表；等积累了几百条判断，再谈阈值与算法。库里[客户身份归并](../../CustomerIdentity/index.md)的实测显示，阈值调错会让成本呈 U 形变化，而这一切的前提是有判断记录可回放。
:::

## 六、综合案例：三个系统，一次迁移

ERP 迁移，客户主键从 `P-88231` 全量换成 `P-90001`。若直接改映射表主键，历史投递行的 `src_key` 全部对不上，对账会报出一批假「漏单」。正确顺序：

| 步 | 动作 | 验证 |
| --- | --- | --- |
| 1 | 新旧源键都插入 `md_source_record`，同指 `E001` | `SELECT DISTINCT entity_id ...` 返回 1 行 |
| 2 | 旧行 `state='SPLIT'`、新行 `ACTIVE`，都保留 | `COUNT(*)=2` |
| 3 | 分发事件里带 `src_id + src_key + entity_id` 三字段 | 下游能按任一字段回查 |
| 4 | 对账按 `entity_id` 比对，不按 `src_key` | 差异数不因迁移而增加 |

第 4 步是要点：**对账的主语永远是 `entity_id`**。按 `src_key` 对账，系统迁移一次就会凭空产生一批差异。

## 七、本页判据族


本页判据族 `MGD-A` ~ `MGD-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `MGD-A` | 主键是全局 ID，不是业务键 | DDL 里 `md_entity` 主键为 `entity_id` | 表结构 |
| `MGD-B` | 映射带 `match_rule` 与 `confidence` | 两列非空且有 `CHECK` | 映射表 |
| `MGD-C` | 判断记录不删行，只改 `state` | 代码里无 `DELETE FROM md_source_record` | 归并逻辑 |
| `MGD-D` | 业务键变更不动 `entity_id` | 迁移脚本只插新行 | 迁移脚本 |
| `MGD-E` | 全局 ID 不出现在对外报文 | 响应字段白名单无 `entity_id` | 接口契约 |
| `MGD-F` | 只有 ACTIVE 映射可引用 | 部分唯一索引 `WHERE state='ACTIVE'` | 索引 |
| `MGD-G` | 对账以 `entity_id` 为主语 | 对账 SQL 的 `GROUP BY` 含 `entity_id` | 对账查询 |
| `MGD-H` | 发号有唯一键兜底 | `ON CONFLICT DO NOTHING` + rowcount 检查 | 发号逻辑 |

## 八、验证方式

```shell
sqlite3 md.db < schema/identity.sql
sqlite3 md.db < schema/allocate_id.sql
sqlite3 md.db < schema/business_key_change.sql

# 期望 1：新旧业务键指向同一实体
sqlite3 md.db "SELECT DISTINCT entity_id FROM md_source_record WHERE src_key IN ('C-1001','C-9001');"
# 输出：E001（一行）

# 期望 2：旧映射没被删
sqlite3 md.db "SELECT COUNT(*) FROM md_source_record WHERE state='SPLIT';"
# 输出：1

# 期望 3：同一源键不能有两个 ACTIVE 映射（唯一索引生效）
sqlite3 md.db "INSERT INTO md_source_record VALUES ('CRM','C-9001','E002','{}',0,'X',1,'ACTIVE');"
# 输出：UNIQUE constraint failed（这是预期结果）
```

## 参考资料

- ISO/IEC 11179-1:2023 *Information technology — Metadata registries (MDR)*：数据元与标识注册。
- DAMA-DMBOK 2nd ed., Chapter 10「Reference and Master Data」：golden record、标识符与匹配规则。
- UUIDv7：RFC 9562 *Universally Unique IDentifiers (UUIDs)*（2024，取代 RFC 4122），时间有序变体。
- 与本页相邻：[黄金记录](../GoldenRecord/index.md)、[客户身份归并](../../CustomerIdentity/index.md)、[主数据标准](../../../DB/DataGovernance/StandardsMasterData/index.md)。
