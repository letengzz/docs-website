# 对账：四形状差异与净额掩盖

对账不是「总数差多少」，是「哪几笔对不上、属于哪种形状」。这页用四形状把差异摊开，并给出为什么净额会掩盖三分之二的问题金额。

## 一、四个形状

| 形状 | 定义 | 本册条数 | 符号 |
| --- | --- | --- | --- |
| `MISSING` | 应收有、实收无（漏收） | 805 | 正 |
| `DUP` | 实收有、应收无（重收） | 393 | 负 |
| `AMOUNT` | 两边都有但金额不同 | 1,807 | 正负 |
| `PERIOD` | 金额对但归期不同（跨期未入账） | 1,261 | 视归期 |

![对账四形状：净额掩盖了 65.26% 的问题金额](../assets/ub-recon.svg)

## 二、净额 vs 双向绝对差

本机读数：

| 口径 | 金额 |
| --- | --- |
| 应收合计 | `12,127,833.51` 元 |
| 实收合计 | `12,034,261.12` 元 |
| 净额差 | `−93,572.39` 元（`−0.772%`） |
| 双向绝对差合计 | `269,377.75` 元 |

**净额只暴露 `34.74%` 的问题金额**——漏收与重收、跨期未入账互相抵消，剩下的 `65.26%` 藏在账里。只看净额的对账报告，看起来月度差异不到 1%，实际有四千多笔需要人看。

::: danger 对账的三个坑
1. **只报净额**：`sum(delta)` 接近 0 就以为没问题。正确：同时报 `sum(abs(delta))`，并列出四个形状各自的条数。
2. **按实收日归期**：跨期未入账的 1,261 笔被算成漏收。正确：`recon_diff.period` 用账单账期，不用收款日。
3. **差异不分类**：1,807 笔金额差里混着跨期与点位错误，处置动作不同。正确：`shape` 字段强制四选一，处置人按形状分流。
:::

## 三、四形状落库与查询

```sql [recon.sql]
CREATE TABLE recon_diff(
  diff_id INTEGER PRIMARY KEY, hid INTEGER NOT NULL,
  period TEXT NOT NULL,
  shape TEXT NOT NULL CHECK(shape IN('MISSING','DUP','AMOUNT','PERIOD')),
  delta REAL NOT NULL, note TEXT,
  UNIQUE(hid, period, shape)
);
-- 四形状分组统计
SELECT shape, count(*), sum(delta), sum(abs(delta))
FROM recon_diff GROUP BY shape;
-- 净额与双向
SELECT sum(delta) net, sum(abs(delta)) gross FROM recon_diff;
```

## 四、本页判据族

本页判据族 `UBR-A` ~ `UBR-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `UBR-A` | 四形状定义与条数齐全 | 表格四行 | 形状节 |
| `UBR-B` | 应收 / 实收合计 | 两个数 | 读数节 |
| `UBR-C` | 净额与双向两个数 | −93,572.39 / 269,377.75 | 读数节 |
| `UBR-D` | 净额暴露比例 | 34.74% | 读数节 |
| `UBR-E` | 形状字段 CHECK 四值 | DDL 有 CHECK | 表结构 |
| `UBR-F` | 唯一键按 hid+period+shape | UNIQUE 三列 | 表结构 |
| `UBR-G` | 归期用账期不用收款日 | `recon_diff.period` | 表结构 |
| `UBR-H` | 四形状分组 SQL 可运行 | 两条 SELECT | 查询节 |

## 五、验证方式

1. 插入 `MISSING=30.0` 与 `DUP=−30.0` 两行，确认 `sum(delta)=0` 而 `sum(abs(delta))=60.0`；
2. 插入同一 `(hid, period, shape)` 重复行，确认被 `UNIQUE` 拒绝；
3. 按形状分组，确认输出四行。

## 参考资料

- Ledger 对账方法论，见 [Ledger/Reconciliation](../../Ledger/Reconciliation/index.md)。
- SQLite 3.50.4 文档：`CHECK`、`UNIQUE`、`sum(abs())`。
