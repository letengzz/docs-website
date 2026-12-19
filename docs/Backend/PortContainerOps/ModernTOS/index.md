# ModernTOS：TOS 系统代（当前主线）

> **版本状态：当前主线 · 维护中。** 新项目从这里开始。旧版见 [LegacyTally](../LegacyTally/index.md)（仅存量项目使用 · 已停止新增）。

这一页讲当前主线的 **TOS（Terminal Operating System，码头操作系统）代**：四口径各自落库、靠箱号串联、差异逐条归因。它和旧版用的是**同一套判据**、**不同的证据形态**。

![版本组织：两代并存](../assets/pc-legacy.svg)

::: info 适用版本与维护状态
- **代际**：TOS + EDI 舱单 + OCR 闸口 + 堆场系统
- **状态**：当前主线 · 维护中
- **判据**：`PCO`~`PCF` 十条族，与 [LegacyTally](../LegacyTally/index.md) 完全一致
- **差异**：四口径系统落库、箱号串联、批/流式对账
:::

## 一、当前主线的四口径证据链

TOS 代把旧版的「四栏纸表」变成四张各自独立的表，用 ISO 6346 箱号串联：

| 口径 | 落库表 | 串联键 | 对账方式 |
| --- | --- | --- | --- |
| 舱单 | `manifest` | `box_id` | 与理货 `EXISTS` 比对 |
| 理货 | `tally` | `box_id` | 与堆场 `EXISTS` 比对 |
| 堆场 | `yard_slot` | `box_id` | 与闸口 `EXISTS` 比对 |
| 闸口 | `gate_event` | `box_id` + `req_hash` | 幂等去重 |
| 差异 | `recon_diff` | `box_id` + `shape` | 五形状归因 |

关键设计：**四张表互不继承**。理货不读舱单来「核对」，堆场不读理货来「确认」——和旧版一样各自独立，但落库后可以用箱号自动对账，不再靠人眼。

## 二、升级不改判据

**这是版本目录的核心结论**：从旧版升到新版，改的是证据落库方式，判据一字不动。

| 判据 | 旧版怎么验 | 新版怎么验 |
| --- | --- | --- |
| `PCO-B` 四口径分列 | 四栏纸表 | 四张数据库表 |
| `PCL-D` 对账不用 inner join 找差异 | 人工核四栏 | `EXISTS` 查询 |
| `PCG-C` 校验位=10 禁止 | 人工看箱号 | 触发器 `trg_iso_check` |
| `PCR-B` 净额与双向差并列 | 班长手算（常漏） | `net`/`gross` 两列 |

所以「升级」不是重写判据，是**把同一套判据从人的脑子搬进系统**。

::: danger 升级时最容易踩的坑
1. **把旧版判据按新版重写一遍**——判据编号漂移，跨页 `judgeidcheck` 撞号。
   - 正确做法：两代共用 `PCO`~`PCF` 十条族，判据定义不改写。
2. **旧版页被新版内容覆盖**——存量项目失去依据。
   - 正确做法：旧版目录独立保留，页顶标「已停止新增」，不删除。
3. **把小版本当大代际建目录**——TOS 小版本迭代也建一个目录，目录爆炸。
   - 正确做法：小版本在页内用 `:::info` 说明，只有「同判据、两套证据写法」才建新版本目录。
:::

## 三、四口径落库的字段纪律

新版把纸表的四栏变成四张表时，守住了三条字段纪律——这三条正是旧版纸表时代就立下、新版不能丢的东西：

| 纪律 | 旧版纸表 | 新版落地 | 破戒后果 |
| --- | --- | --- | --- |
| 四栏互不抄写 | 四栏分开填 | 四表互不继承（`EXISTS` 比对） | 用 inner join 找差异会漏掉 MISSING 形状 |
| 每行可追溯 | 填表人签字 | `shift`/`tally_ts`/`ocr_ok` 字段 | 出错找不到是谁、哪个班次 |
| 箱号唯一 | 人工看箱号 | `iso_no` UNIQUE + 校验位触发器 | 四证齐全也可能张冠李戴 |

### 一页一坑：把 EDI 换代当成判据换代

升级 EDI 报文格式（如从 EDIFACT 换到 XML/API）时，最容易犯的错是**连判据一起重写**。正确做法是：解析器换掉、`manifest.declared` 字段不变、「舱单 ≠ 理货」的判据不动。判据是业务事实，报文是传输格式——两者不能绑在一起。这与 [航空 GDS 换 NDC](../../AirlineOperations/index.md) 的口径完全一致：协议换了，四个「完成」的判据没换。

## 四、当前主线的落库骨架

```sql [modern_tos_core.sql]
-- 四口径各自落库（细节见各章与 Practice 页）
CREATE TABLE manifest(box_id INTEGER PRIMARY KEY, declared INTEGER, manifest_no TEXT);
CREATE TABLE tally(box_id INTEGER PRIMARY KEY, counted INTEGER, shift TEXT, tally_ts REAL);
CREATE TABLE yard_slot(slot_id TEXT PRIMARY KEY, block INTEGER, bay INTEGER, tier INTEGER,
                       box_id INTEGER UNIQUE);
CREATE TABLE gate_event(event_id INTEGER PRIMARY KEY, box_id INTEGER, direction TEXT,
                        ocr_ok INTEGER, req_hash TEXT, UNIQUE(box_id, direction, req_hash));
CREATE TABLE recon_diff(diff_id INTEGER PRIMARY KEY, box_id INTEGER, shape TEXT,
                        net REAL, gross REAL);
-- 箱号串联：四张表都以 box_id 关联，不互相继承结论
```

完整的 9 表 + 3 触发器 + 1 部分唯一索引见 [实战页](../Practice/index.md)。

## 五、版本判定：什么情况才算「大版本」

本主题采用和全库一致的判定标准——**只有同时满足下面两条才建版本目录**：

1. **判据不变**：核心判据（这里是「四个完成互不相等」）在两代都成立；
2. **证据形态不兼容**：旧版与新版的证据载体、对账方式互不兼容（纸单 vs 系统落库）。

TOS 的小版本升级（如 TOS 从一个 release 升到下一个）不满足第 2 条——证据形态没变，只是字段增减，所以不建目录。

## 六、验证方式

1. 打开 [LegacyTally](../LegacyTally/index.md)，确认两页判据族编号一致、状态标记相反（旧「已停止新增」/ 新「维护中」）。
2. 对照 [总览](../index.md) 版本组织表，确认两代入口都在且描述准确。
3. 跑一次 `versionstatuscheck`（如已配置），确认两页状态标注符合纪律。

## 七、下一步

- 四口径怎么在装卸环节诞生 → [装卸与理货](../LoadDischarge/index.md)。
- 差异怎么进对账 → [对账：净额陷阱](../Reconciliation/index.md)。
- 从零落地 → [实战页](../Practice/index.md)。

## 参考资料

- [航空 GDS 与 NDC](../../AirlineOperations/index.md)——同判据两代协议的先例
- [Spring5 与 Spring6](../../Java/Frame/Spring/Spring5/index.md)——版本目录先例
