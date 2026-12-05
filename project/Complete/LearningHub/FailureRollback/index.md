# 第 4 周第 9 步 · 失败回滚的分钟级 RTO 与三路决策

第 285 天把 `make up` 拆成 S1~S4 四阶段、切流做成 `TRAFFIC_PERCENT=0→100` 三档；但**「切过去之后发现不对，怎么退回来、退回来要多久、退回来丢不丢数据」没有量过**。这一步补上它，与[备份与恢复演练](../BackupRestore/index.md)的 RPO/RTO 口径对齐。

![失败回滚的分钟级 RTO 与三路决策](../assets/lh-failure-rollback.svg)

## 一、今天做了什么

| 交付 | 内容 | 判据 |
| --- | --- | --- |
| 三路回退决策表 | 触发类型 → 回退路径的唯一映射 | `LRB-A`~`LRB-C` |
| RTO 三段计时 | 数据库检测/切换/校验用单调时钟实测；分钟级部分用演练参数 | `LRB-D`~`LRB-E` |
| 数据损失口径 | 切流回退 0 行、全量恢复按 RPO×写入速率 | `LRB-F`~`LRB-G` |
| 反向探针 | 无 CHECK 对照表允许负损失，证明约束来源 | `LRB-H` |
| 双门复核 | 回退后 G1/G2 归零才签字 | `LRB-I` |

**主张**：**RTO 的大头不在数据库操作，在「谁判断、往哪切、谁签字」**。本机实测数据库三段合计只有 **0.073 ms**，而演练口径的 RTO 是 **9.50 分钟**（决策 4.0 + 传播 2.5 + 签字 3.0 + DB 0.000001）。把 0.073 ms 当 RTO 写进验收单，是自欺；把 30 分钟预算当 RTO 不拆解，是浪费。

## 二、三路回退：触发类型唯一决定路径

| 触发 | 判据信号 | 回退路径 | 数据损失 | 为什么 |
| --- | --- | --- | --- | --- |
| `ERROR_RATE` / `LATENCY` | 新版本错误率/延迟超阈值，但 Schema 兼容、证据齐全 | **TRAFFIC_BACK**（切流回退） | 0 行 | 数据与结构都可复用，只需把流量切回旧槽位 |
| `SCHEMA` | 新版本 Schema 不兼容，旧版读不了新数据 | **FULL_RESTORE**（全量恢复） | 最坏 200 行 | 必须恢复到 5 分钟前的快照，按 RPO 丢数据 |
| `EVIDENCE` | 双门证据缺失/为红，但功能本身无错 | **FEATURE_OFF**（关特性保留流量） | 0 行 | 关掉新特性即可，流量不必动 |

**落库约束**：`rollback_event.decision` 用 `CHECK (decision IN ('TRAFFIC_BACK','FEATURE_OFF','FULL_RESTORE'))` 固定三路，不允许临场发明第四种写法——回退路径必须是可枚举、可演练的。

## 三、RTO 拆解：数据库毫秒 vs 分钟级判断

RTO（Recovery Time Objective）= 从发现故障到恢复可用。实测把三段分开量：

| 段 | 耗时 | 测量方式 | 归属 |
| --- | ---: | --- | --- |
| 检测（扫 1,000 条错误日志计数） | 0.071 ms | `time.perf_counter()` 单调时钟，7 次取中位数 | 本机实测 |
| 切换（条件更新 `traffic_pct 50→0`） | 0.001 ms | 同上 | 本机实测 |
| 校验（读回槽位版本与流量） | 0.002 ms | 同上 | 本机实测 |
| 决策确认 | 4.0 min | 演练参数（值班判定退哪一路） | 演练输入 |
| 配置传播 | 2.5 min | 演练参数（50% 灰度切回 0 的 LB p95） | 演练输入 |
| 双门复核 + 签字 | 3.0 min | 演练参数（G1/G2 归零后签字） | 演练输入 |
| **RTO 合计** | **9.50 min** | 三段 DB + 三段演练参数 | 对齐 30 min 预算，余量 68.3% |

::: danger 一个必须写清的口径
**0.073 ms 不是 RTO，是 RTO 中可自动化的那一小段。** [备份与恢复演练](../BackupRestore/index.md)已写「3.4 ms 文件复制不是 RTO」，本页沿用同一纪律：分钟级 RTO 的压缩空间在「决策」和「签字」——把回退路径做成三路可枚举的决策表（本页第二节），正是为了把 4.0 min 的决策时间压下来。
:::

## 四、数据损失：0 行 vs 200 行

本机演练负载 40 行/分钟写入，RPO = 5 分钟：

- **切流回退 / 关特性**：`data_loss_rows = 0`——数据都在，只是流量或开关变了。
- **全量恢复**：最坏丢 `40 × 5 = 200` 行——这是 RPO 的直接代价，必须业务确认。

`data_loss_rows` 有 `CHECK (>= 0)`：负数不成立（丢行数不能为负）。反向探针用无 CHECK 对照表插入 -5 成功，证明拦截确实来自 CHECK 而不是 `NOT NULL`。

## 五、本机验证（10 条断言）

```shell
# 把本页脚本保存为 /tmp/lh_rollback.py 后执行
python3 /tmp/lh_rollback.py; echo "EXIT=$?"
```

实测输出：

```text
PASS LRB-A 错误率触发→切流回退
PASS LRB-B Schema 不兼容→全量恢复
PASS LRB-C 证据缺失→关特性保留流量
[RTO 拆解] 数据库三段 0.071 + 0.001 + 0.002 ms = 0.073 ms
           演练参数 决策 4.0 + 传播 2.5 + 签字 3.0 min
           RTO 合计 9.50 min（预算 30 min，余量 68.3%）
PASS LRB-D 单调时钟三段合计可复算
PASS LRB-E 数据库操作是 RTO 零头
PASS LRB-F 切流回退零数据损失
PASS LRB-G 全量恢复最坏丢行数 = 200
PASS LRB-H 反向探针：无 CHECK 对照表允许负损失
PASS LRB-H' 正式表负损失行数被 CHECK 拦
PASS LRB-I 回退后双门归零
LRB 10/10 PASS / RTO_MIN=9.50 / WORST_LOSS_ROWS=200 / RESULT=PASS
EXIT=0
```

## 六、本页判据族

本页判据族 `LRB-A` ~ `LRB-I`（HLB 系列第 10 条为反向探针），共 10 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `LRB-A` | 错误率→切流回退 | 决策表唯一映射 | 二、节 |
| `LRB-B` | Schema→全量恢复 | 决策表唯一映射 | 二、节 |
| `LRB-C` | 证据→关特性 | 决策表唯一映射 | 二、节 |
| `LRB-D` | 单调时钟三段可复算 | `perf_counter` 三段求和 | 三、节 |
| `LRB-E` | DB 是 RTO 零头 | 9.50 min 拆解 | 三、节 |
| `LRB-F` | 切流回退 0 损失 | `data_loss_rows=0` | 四、节 |
| `LRB-G` | 全量恢复 200 行 | RPO×速率 | 四、节 |
| `LRB-H` | 反向探针证明 CHECK 来源 | 无 CHECK 表插入成功 | 四、五节 |
| `LRB-I` | 回退后双门归零 | `gate_reading SUM=0` | 五、节 |

## 七、如何验证今天这一步

```shell
# 1. 三路决策与 RTO 全套断言
python3 /tmp/lh_rollback.py; echo "EXIT=$?"   # 10/10 PASS, EXIT=0

# 2. 与第 285 天部署闸门衔接（两页脚本独立可跑）
python3 /tmp/lh_rollback.py | grep -E 'RTO 合计|LRB 10/10'
# 期望：RTO 合计 9.50 min / LRB 10/10 PASS
```

## 八、下一步是什么

1. 把三路回退的 `rollback_event` 接进[上线验收单](../ReleaseAcceptance/index.md)的**证据路径清单**，8 个签字位不变、只加一条「回退演练已过」的证据。
2. `decision` 三路目前按触发类型静态映射，下一步做**组合触发**（错误率 + Schema 同时红）的仲裁规则，仍保持可枚举。
3. 第 267 / 268 天的项目构建步骤仍为登记欠账，按「登记不造页」口径不代写、不预写。

## 参考资料

- [部署基线：一键编排、密钥注入与可回滚](../DeployBaseline/index.md)
- [备份、恢复与误删演练：RPO/RTO 口径（LLD-A~LLD-H）](../BackupRestore/index.md)
- [一键部署与双门读数接入（LLG-A~LLG-H）](../Week4DeployGate/index.md)
- Python `time.perf_counter()`（单调时钟）：https://docs.python.org/3/library/time.html
- SQLite `CHECK` 约束：https://sqlite.org/lang_createtable.html
