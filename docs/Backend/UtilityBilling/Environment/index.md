# 环境与表计基线

这页定死写作本专题示例的运行时、表具口径、账期与价目版本。**先把基线钉住，后面八页的读数才可复算。**

## 一、运行时版本

::: info 当前使用的版本
- Python **3.13.12**（`python3 --version` 实测）
- SQLite **3.50.4**（`sqlite3.sqlite_version` 实测；注意命令行 `sqlite3` 可能是 3.39.5，以应用进程版本为准）
- Node **v22.22.2**（仅用于文档站构建）
- 编码 UTF-8，账期与时间戳一律 UTC 存储、本地时区仅用于展示
:::

本机复现命令：

```shell
python3 --version
python3 -c "import sqlite3;print(sqlite3.sqlite_version)"
```

## 二、三种介质与表具形态

![环境基线：介质 × 表具 × 倍率 × 价目版本](../assets/ub-environment.svg)

| 介质 | 单位 | 常见表具 | 倍率 | 本册示例价目 |
| --- | --- | --- | --- | --- |
| 水 | 吨（m³） | 机械表 / 远传表 / 智能表 | 1（居民） | 12 / 18 吨两档 |
| 电 | kWh | 感应表 / 电子表 / 智能表 | 1（居民）/ CT 倍率（工商业） | 峰 0.72 / 平 0.55 / 谷 0.32 |
| 气 | m³ | 膜式表 / 智能表 | 1（居民） | 30 / 50 m³ 两档 |

**倍率（multiplier）是表具读数到工程单位的乘数**：装了 CT 的工商业电表，表盘走 1 度代表实际 40 度，倍率 = 40。把倍率漏乘，账面上会少收 39/40。

```sql [meter-baseline.sql]
CREATE TABLE household(
  hid INTEGER PRIMARY KEY, name TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN('ACTIVE','CLOSED'))
);
CREATE TABLE meter(
  meter_id TEXT PRIMARY KEY, hid INTEGER NOT NULL REFERENCES household(hid),
  kind TEXT NOT NULL CHECK(kind IN('WATER','ELEC','GAS')),
  install_on TEXT NOT NULL, removed_on TEXT,
  multiplier REAL NOT NULL DEFAULT 1 CHECK(multiplier > 0)
);
-- 一户多表并存是合法的：换表期旧表未拆，两表同时在册
SELECT hid, count(*) FROM meter WHERE removed_on IS NULL GROUP BY hid HAVING count(*) > 1;
```

## 三、价目版本必须带生效期

价目不是常量，是**带生效期的版本**。改价当天，跨期用量要按版本切开，否则新价套旧量。

```sql [tariff-baseline.sql]
CREATE TABLE tariff(
  tariff_id TEXT PRIMARY KEY, kind TEXT NOT NULL,
  tier_upto REAL NOT NULL, price REAL NOT NULL,
  valid_from TEXT NOT NULL, valid_to TEXT,
  UNIQUE(kind, tier_upto, valid_from)
);
-- 取某账期适用价目：生效日 <= 账期日 < 失效日
SELECT tier_upto, price FROM tariff
WHERE kind='WATER' AND valid_from <= '2024-06-15'
  AND (valid_to IS NULL OR valid_to > '2024-06-15')
ORDER BY tier_upto;
```

::: danger 三个基线坑
1. **倍率漏乘**：工商业表 `multiplier=40` 时，用量 = 底数差 × 40，不是底数差。正确：把倍率写进 `meter` 表并在计算时 JOIN。
2. **价目无生效期**：2024-07-01 调价，7 月账单跨 6 月用量，直接套新价 → 少收。正确：`valid_from`/`valid_to` 双列，跨期切段。
3. **用命令行 sqlite3 版本验证应用行为**：命令行 3.39.5 不支持 `json_patch`，而应用进程 3.50.4 支持。正确：判据以应用进程版本为准。
:::

## 四、数据规模与读数来源

| 项 | 值 |
| --- | --- |
| 户数 | `2,400` |
| 账期 | `24`（月） |
| 介质 | `3`（水 / 电 / 气） |
| 表记录 | `172,800` |
| 估抄 | `3,591`（`6.23%`） |
| 经历换表 | `96` 户（`4.0%`） |

所有读数来自仓库外 Python + SQLite 脚本，种子 `20261204`，明标「非生产压测」。仓库只写文档，不提交脚本。

## 五、本页判据族

本页判据族 `UBE-A` ~ `UBE-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `UBE-A` | 运行时版本实测给出 | 三条命令输出与页面一致 | 版本节 |
| `UBE-B` | 户、表分表 | DDL 有 `household` / `meter` | 表结构 |
| `UBE-C` | 倍率非空且为正 | `CHECK(multiplier > 0)` | 表约束 |
| `UBE-D` | 一户多表可并存 | `removed_on` 可空，查询可检出 | 换表模型 |
| `UBE-E` | 价目带生效期 | `valid_from`/`valid_to` 双列 | 价目模型 |
| `UBE-F` | 跨期价目取数有 SQL | 按 `valid_from <= 账期日` 查 | 验证 SQL |
| `UBE-G` | 数据规模分母写明 | 2,400×24×3 三个数齐全 | 读数节 |
| `UBE-H` | 明标非生产 | 页面有「非生产压测」字样 | 页面结构 |

## 六、验证方式

1. 执行 `python3 --version` 与 `python3 -c "import sqlite3;print(sqlite3.sqlite_version)"`，确认 3.13.12 / 3.50.4；
2. 按上文 DDL 在 `sqlite3 :memory:` 建表；
3. 插入 `multiplier=0` 的表具，确认被 `CHECK` 拒绝。

## 参考资料

- SQLite 3.50.4 文档：`CHECK` 约束、`UNIQUE` 约束。
- Python 3.13 文档：`sqlite3` 模块。
