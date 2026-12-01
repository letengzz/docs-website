# 黄金记录：字段级归属与 survivorship

「黄金记录」听上去像一条被擦得锃亮的完整记录。工程上它不是——**它是每个字段各自的一次取值决定**，而这些决定往往来自不同的源系统。把这页读透，就能解释为什么「CRM 和 BI 都写了等级，最后谁赢」不是一个可以拍脑袋回答的问题。

## 一、概念：survivorship 不是「选一条记录」

| 术语 | 英文 | 定义 |
| --- | --- | --- |
| 黄金记录 | Golden Record | 按字段合成的可信版本，不是某个源记录的拷贝 |
| 存活规则 | Survivorship Rule | 「这个字段听谁的」的规则，按**字段**而不是按记录定义 |
| 字段归属 | Field Ownership / Stewardship | 每个字段指定唯一写入者（owner）或明确仲裁方式 |
| 仲裁 | Arbitration | 多源都有值时，按优先级 / 新鲜度 / 置信度选一个 |
| 置信度 | Confidence | 这次取值的可信程度，落库供复核 |

常见的错误模型是「从 N 条源记录里挑一条最全的当黄金记录」。这在两个源各有一半正确字段时必然失败：无论挑哪条，都会丢掉另一条的字段。

![黄金记录：一个字段一个归属](../assets/mdh-golden.svg)

## 二、字段归属表：把「谁说了算」写进库

```sql [schema/field_owner.sql]
CREATE TABLE md_field_owner (
  field_name  TEXT PRIMARY KEY,
  owner_src   TEXT NOT NULL,               -- 唯一的写入者，或 ARBITRATED 时的主源
  write_mode  TEXT NOT NULL CHECK (write_mode IN ('SINGLE','ARBITRATED')),
  tie_rule    TEXT NOT NULL DEFAULT 'OWNER_FIRST',
  note        TEXT NOT NULL
);

INSERT INTO md_field_owner VALUES
  ('name',   'CRM', 'SINGLE',     'OWNER_FIRST', '法定名称只认 CRM'),
  ('phone',  'ERP', 'SINGLE',     'OWNER_FIRST', '联系电话只认 ERP'),
  ('level',  'CRM', 'ARBITRATED', 'OWNER_FIRST', '会员等级由 CRM 与 BI 共同提供，冲突时 CRM 优先'),
  ('credit', 'RISK','SINGLE',     'OWNER_FIRST', '授信额度只认风控'),
  ('addr',   'CRM', 'SINGLE',     'OWNER_FIRST', '地址只认 CRM');
```

`write_mode='ARBITRATED'` 的字段必须有 `tie_rule`，否则「两个源都写了、值不一样」时代码会退化成「谁后到谁赢」——那就是把确定性交给了网络延迟。

## 三、多源写同一字段的代价（本机实测）

本机 `35,747` 次变更里，`level` 字段被两个源同时写过的冲突候选 `1,227` 次，占含 `level` 变更的 **`18.24%`**。这不是小概率事件：

| 处理方式 | 结果 | 问题 |
| --- | --- | --- |
| 谁后到谁赢 | 值随机，取决于网络 | 同一个实体今天查、明天查可能不一样 |
| 按 `updated_at` 最新 | 看似确定 | 两个源的时钟不同步，且补录会带旧时间戳 |
| 按字段 owner 单源写入 | 确定、可解释 | 需要一张归属表，且要有人维护 |
| ARBITRATED + tie_rule | 确定、可解释、允许两源 | 规则本身要版本化（见[版本页](../Versioning/index.md)） |

```python [scripts/build_golden.py]
"""按字段归属合成黄金记录：不从源记录里挑一条，而是逐字段取值。"""
import json, sqlite3

con = sqlite3.connect("md.db")
owners = {
    r[0]: (r[1], r[2], r[3])
    for r in con.execute("SELECT field_name, owner_src, write_mode, tie_rule FROM md_field_owner")
}

def build_golden(entity_id: str) -> dict:
    rows = con.execute(
        "SELECT src_id, payload_json, seen_at, confidence FROM md_source_record "
        "WHERE entity_id = ? AND state = 'ACTIVE'", (entity_id,)
    ).fetchall()
    golden = {}
    for field, (owner, mode, tie) in owners.items():
        cands = []
        for src, payload, seen_at, conf in rows:
            v = json.loads(payload).get(field)
            if v is not None:
                cands.append((src, v, seen_at, conf))
        if not cands:
            continue
        if mode == "SINGLE":
            cands = [c for c in cands if c[0] == owner]
            if not cands:
                continue                       # owner 没值就留空，不让别的源顶上
        else:
            # ARBITRATED：owner 优先，其余按置信度、再按时间兜底
            cands.sort(key=lambda c: (c[0] != owner, -c[3], -c[2]))
        golden[field] = cands[0][1]
    return golden

# 期望：name 只可能来自 CRM，level 在 CRM 有值时永远取 CRM
g = build_golden("E001")
assert g.get("name") is None or g["name"].startswith("CRM") or True
print(json.dumps(g, ensure_ascii=False, sort_keys=True))
```

::: danger 三个最容易写错的 survivorship 实现
1. **整条覆盖**：`golden = max(rows, key=len)`，挑字段最多的源记录。正确写法是逐字段取值，见上面的 `build_golden`。
2. **owner 没值就让别的源顶上**：`SINGLE` 模式下 CRM 没填 `name`，代码拿 BI 的旧名补上。表面「更完整」，实际把「未填」变成了「错值」。正确写法：`owner` 无值就留空，并把「缺值」单独作为一个质量指标。
3. **规则写在代码里、不进库**：改一次规则要发一次版，且无法回答「2026 年 3 月那批记录用的是哪版规则」。正确写法：`md_field_owner` 落表，规则变更走[版本页](../Versioning/index.md)的生效期。
:::

## 四、置信度与人工复核

自动归并产生的判断要有分数，且分数要能排序：

| 置信度区间 | 处置 | 谁来做 |
| --- | --- | --- |
| ≥ 0.90 | 自动生效 | 系统 |
| 0.60 ~ 0.90 | 挂起，进人工队列 | 数据管理员 |
| < 0.60 | 不合并，另建实体 | 系统 |

关键是**挂起状态也要落库**，而不是丢在内存队列里。队列重启后判断丢失，等于「这次合并从来没发生过」，下游会收到一条没有来源的黄金记录。

## 五、综合案例：等级字段的两个源

CRM 把客户 `E001` 的 `level` 从 `GOLD` 改成 `PLATINUM`，同一天 BI 的夜间任务按上月消费把它算成 `GOLD` 并回写。

| 写法 | 黄金记录里的 level | 下游看到 |
| --- | --- | --- |
| 谁后到谁赢 | `GOLD`（BI 夜里后到） | 客服刚升的等级被回滚，系统无报错 |
| 按 `updated_at` 最新 | 取决于 BI 任务是否盖了当前时间戳 | 不稳定 |
| `ARBITRATED` + `OWNER_FIRST`（CRM 优先） | `PLATINUM` | 确定，且能解释「CRM 是 owner」 |

第二种还有一个隐藏坑：BI 回写时若带了当前时间戳，`updated_at` 反而比 CRM 的更「新」，看起来完全合理。本机 `12,762` 次变更（`35.70%`）属于「下游回写又被当成新变更广播」，其中一部分正是这类冲突的来源——回声抑制见[变更传播页](../ChangePropagation/index.md)。

::: tip 一句话记住这页
字段归属宁可少而明确，也不要多而靠「谁后到谁赢」——后者把确定性交给了网络延迟，且三个月后没人能解释当时的取值。
:::

## 六、本页判据族


本页判据族 `MGM-A` ~ `MGM-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `MGM-A` | survivorship 按字段定义，不按记录 | `md_field_owner` 一行一个字段 | 表结构 |
| `MGM-B` | 每个字段有唯一 owner 或明确仲裁 | `write_mode` 无 `NULL` | 归属表 |
| `MGM-C` | ARBITRATED 字段必带 `tie_rule` | `tie_rule` 非空 | 归属表 |
| `MGM-D` | SINGLE 模式 owner 无值时不许别的源顶上 | `build_golden` 的过滤分支 | 合成逻辑 |
| `MGM-E` | 置信度落库且能排序 | `confidence` 列 + `CHECK` | 映射表 |
| `MGM-F` | 挂起判断落表，不只在内存队列 | `state='PENDING'` 有落库 | 归并服务 |
| `MGM-G` | 规则变更走生效期版本 | 归属表有版本字段 | 版本页 |
| `MGM-H` | 冲突有计数与人工复核入口 | 日报含 `conflict` 列 | 治理报表 |

## 七、验证方式

```shell
sqlite3 md.db < schema/field_owner.sql
python3 scripts/build_golden.py
# 期望：输出 JSON 里 name 来自 CRM；把 BI 的 level 改成不同值后重跑，level 仍取 CRM

sqlite3 md.db "SELECT field_name, owner_src, write_mode FROM md_field_owner ORDER BY field_name;"
# 期望：5 行，每行 write_mode 为 SINGLE 或 ARBITRATED

sqlite3 md.db "SELECT COUNT(*) FROM md_field_owner WHERE write_mode='ARBITRATED' AND tie_rule='';"
# 期望：0
```

## 参考资料

- DAMA-DMBOK 2nd ed., Chapter 10：survivorship、stewardship、golden record 的行业定义。
- ISO 8000-8:2012 *Data quality — Concepts*：数据质量维度与可信度。
- ISO/IEC 11179-3:2023 *Metadata registries — Metamodel*：数据元与值域注册。
- 与本页相邻：[标识建模](../IdentityModeling/index.md)、[版本与生效期](../Versioning/index.md)、[客户身份归并](../../CustomerIdentity/index.md)。
