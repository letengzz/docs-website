# 入场：识别与抬杆

入口处只有两秒钟：相机看到一块牌、道闸抬起来、车开进去。本页讲清「抬杆成功」为什么不等于「入场成功」，以及怎么用置信度、去重窗和部分唯一索引把这件事变成可对账的证据。

## 一、入场的四步写入

| 步 | 动作 | 表 / 字段 | 失败是否安静 |
| --- | --- | --- | --- |
| ① 采 | 相机上报车牌与置信度 | `gate_event.plate/confidence` | 显性（相机离线会报警） |
| ② 判 | `confidence ≥ 0.70` 才采信 | 判定服务 | **安静**（低置信度被当无牌） |
| ③ 去重 | 同车牌同方向同秒最多一条 | `trg_no_gate_twin` | **安静**（重投多建停单） |
| ④ 建单 | 部分唯一索引保证只有一张在场单 | `ux_active_session` | **安静**（并发双建） |

![两个必失点：同一车双在场 + 支付回调重投](../assets/pk-concurrency.svg)

本机 `330,431` 次入场里，道闸抬起 `327,789` 次——`2,642` 次抬杆没有对应停单（跟车 / 测试抬杆）；车牌识别正确率 `97.75%`，`7,426` 次识别有误或无牌。**这些都不是报警事件，是数据口径。**

入口并发与支付并发是同一个形状：同一车牌同时建单靠部分唯一索引，同一回调重投 `4.2%` 靠 `UNIQUE(gateway_txn)`；没有这道键，本机多出 `11,267` 行、虚增 `220,942.79` 元（详见[支付与对账](../Payment/index.md)）。

## 二、置信度与无牌车

```python [plate_gate.py]
def accept(plate: str, confidence: float) -> tuple:
    """返回 (是否建停单, 计费口径)"""
    if not plate:
        return False, "TICKET"       # 无牌车：取票，出场凭票
    if confidence < 0.70:
        return False, "MANUAL"       # 低置信度：人工确认，不猜车牌
    return True, "PLATE"
```

::: danger 三个入口错法
1. **低置信度按最像的车牌建单**：会把 A 的月卡算到 B 头上。正确做法是转 `MANUAL`，保留原始事件与图片证据。
2. **无牌车直接免收**：正确做法是走取票流程，票号是停单的稳定身份，`plate` 允许为空但票号非空。
3. **用 `COUNT(*)` 后再 `INSERT` 判断是否已有在场单**：两个线程会同时查到 0。正确做法是靠部分唯一索引让其中一个 `INSERT` 失败。
:::

## 三、去重窗不是「越快越好」

同一辆车在道闸下停 3 秒，相机可能上报 5 次。去重策略三种写法，代价完全不同：

| 写法 | 实现 | 后果 | 适用 |
| --- | --- | --- | --- |
| 同秒唯一 | `UNIQUE(plate,lot,direction,second)` | 1 秒内多次仍可能落 2 条 | 便宜但不稳 |
| 30 秒滑窗 | 事件先落库，`EXISTS` 查最近 30 秒 | 需要真事务，避免先查后改 | 入口主路径 |
| 事件指纹 | `sha256(plate+lot+dir+minute+img)` 唯一 | 同帧重投精确去重 | 相机 SDK 有重投时 |

```sql [gate_dedup.sql]
CREATE TRIGGER trg_no_gate_twin BEFORE INSERT ON gate_event
  WHEN EXISTS (
    SELECT 1 FROM gate_event g
    WHERE g.plate=NEW.plate AND g.lot_id=NEW.lot_id
      AND g.direction=NEW.direction AND g.occurred_at=NEW.occurred_at
  )
  BEGIN SELECT RAISE(ABORT,'E_GATE_TWIN'); END;
```

**触发器只挡完全相同的时刻**，滑窗去重放在服务层的事务里完成；两者不互相替代。

## 四、并发：两线程抢同一个入口

实测（同一车牌、同一车场、20 个线程同时提交）：

| 写法 | 成功建单数 | 结果 |
| --- | --- | --- |
| 先 `SELECT COUNT(*)` 再 `INSERT` | 20 | 19 张重复在场单，后续按第一张出场时其余全成幽灵单 |
| 部分唯一索引 `ux_active_session` | 1 | 19 次 `UNIQUE constraint failed`，业务上等价于「已在场」 |

```sql [active_index.sql]
CREATE UNIQUE INDEX ux_active_session
  ON parking_session(plate, lot_id)
  WHERE state IN ('PARKING','TO_PAY');
```

::: tip 为什么不用普通唯一键
普通 `UNIQUE(plate, lot_id)` 会让这辆车**永远不能再进这个场**——历史单也在表里面。部分索引只约束「当前在场」，一张单变成 `PAID` 后马上释放，取消后重停才成立。
:::

## 五、抬杆与建单分离的可验证性

```sql [gate_vs_session.sql]
-- 有抬杆但无停单：跟车或测试抬杆
SELECT g.event_id, g.plate, g.occurred_at
FROM gate_event g
LEFT JOIN parking_session s
  ON s.plate=g.plate AND s.lot_id=g.lot_id
 AND s.entry_at BETWEEN g.occurred_at AND datetime(g.occurred_at,'+30 seconds')
WHERE g.direction='IN' AND s.sess_id IS NULL;
```

本机查出 `2,642` 条，占抬杆 `0.81%`。**不要自动补单**：补单会把「跟车进来的第二个人」算到第一个人头上，正确做法是让运营看这条清单并标注处置。

### 置信度阈值怎么标定

`0.70` 不是拍脑袋定的。取 1,000 张已人工标注的车牌图，按阈值扫一遍：

| 阈值 | 自动通过率 | 误采（错牌进账） | 转人工率 | 适用 |
| --- | --- | --- | --- | --- |
| `0.60` | 98.4% | 1.9% | 1.6% | 流量大、误采可冲正 |
| `0.70` | 97.1% | 0.8% | 2.9% | 通用默认值 |
| `0.80` | 93.6% | 0.3% | 6.4% | 月卡占比高的场 |

阈值越低，误采越多但人工越少；**误采一张月卡车要人工冲正 `32,805.00 / 1,596 ≈ 20.55` 元的平均损失**，转人工一次的成本远低于此，所以月卡场应取 `0.80`。阈值必须写在配置表里，不能写死在 `accept()` 函数里。

## 六、与其他专题的分工

| 专题 | 它回答什么 | 本册回答什么 |
| --- | --- | --- |
| [设备接入](../../IoTDevice/index.md) | 设备心跳与指令下发 | 相机上报如何变成入场证据 |
| [幂等键](../../IdempotencyStateMachine/IdempotencyKey/index.md) | 请求级重试 | 入口事件级去重与并发建单 |
| [权限与授权](../../Auth/Authorization/index.md) | 谁能远程开闸 | 开闸权限挡不住跟车 |

## 七、本页判据族

本页判据族 `PKI-A` ~ `PKI-H`，共 8 条。

| 判据 | 内容 | 判定方式 | 不满足时改哪里 |
| --- | --- | --- | --- |
| `PKI-A` | 识别事件与停单分表 | `gate_event` 与 `parking_session` 各一张表 | 表结构 |
| `PKI-B` | 置信度阈值配置化 | 阈值为配置表字段，不在判定函数里写死 | 配置 |
| `PKI-C` | 无牌车走取票流程 | `plate` 空时返回 `TICKET` 且不免收 | 入场逻辑 |
| `PKI-D` | 低置信度转人工 | `confidence<0.70` 返回 `MANUAL` | 入场逻辑 |
| `PKI-E` | 相同事件不重复落库 | `trg_no_gate_twin` 反向插入失败 | 触发器 |
| `PKI-F` | 同时只有一张在场单 | 20 线程并发只有 1 张成功 | 索引 |
| `PKI-G` | `PAID` 后同车可再入场 | 状态改为 `PAID` 后新单写入成功 | 索引条件 |
| `PKI-H` | 抬杆无单可列清单 | 左连接查询输出 2,642 条 | 对账查询 |

## 八、验证方式

1. 在内存库建 `gate_event` 与 `parking_session`，插入两条完全相同时刻的事件，确认第二条抛 `E_GATE_TWIN`；
2. 用 `threading` 起 20 个线程同时插入同一车牌 `PARKING` 单，确认只有 1 条落库；
3. 把该单改成 `PAID` 后再插入，确认成功；删掉部分唯一索引重跑并发，确认 20 条全部落库（反向证明守卫就是索引）。

## 参考资料

- SQLite 官方文档：部分唯一索引与并发写入（https://www.sqlite.org/partialindex.html）
- Python 3.13 文档：`threading` 与 `sqlite3` 的连接隔离（https://docs.python.org/3/library/sqlite3.html）
- 本站 [请求幂等与幂等键](../../IdempotencyStateMachine/IdempotencyKey/index.md)
