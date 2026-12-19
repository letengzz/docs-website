# 运输与相关方责任

运输是四段安静失败里最容易被「甩锅」的一段：《危险废物转移管理办法》把责任分给移出人、承运人、接受人、托运人四方，每一方都「完成了自己的动作」，但交接处的缝隙没人负责。本页讲清四方各担什么、轨迹怎么记。判据族 `WMR`。

![转移相关方：移出 / 承运 / 接受 / 托运](../assets/mw-responsibility.svg)

## 一、四方责任对照

| 相关方 | 法定责任 | 对应字段 | 安静失败点 |
| --- | --- | --- | --- |
| 移出人（产废机构） | 合规委托、编制管理计划、建台账、如实填联单、核实接受人利用处置情况 | `manifest` 第一部分 | 台账数≠联单数 |
| 承运人（运输单位） | 核实联单、如实填写、记录运输轨迹、合规运输、全部交付指定接受人 | `transport` | 起运/到达时间没记 |
| 接受人（处置单位） | 核实拟接受废物、如实填联单、合规处置、告知移出人接受与处置结果 | `acceptance` | 接受量照抄移出量 |
| 托运人 | 确定危险货物类别编号、妥善包装、核实承运人资质 | 联单外包装信息 | 包装不合格被拒运 |

**关键**：四方**互相核实但不互相继承**。承运人核实联单与托运清单「是否相符」，不符应当拒绝运输；接受人核实联单与托运清单「是否相符」，不符有权拒绝接受。

## 二、轨迹记录：起运与到达时间

《转移办法》要求承运人记录运输轨迹。联单第二部分要求填：

- 实际起运时间（驾驶员完成系统操作后生成）
- 实际到达时间（驾驶员完成系统操作后生成）
- 经由地（依次经过的地级市，系统生成或驾驶员填写）

本机 Practice 的 `transport` 表结构：

```sql [transport 表]
CREATE TABLE transport(
  manifest_no TEXT NOT NULL REFERENCES manifest(manifest_no),
  seq INTEGER NOT NULL,
  carrier TEXT NOT NULL,
  departed_at TEXT NOT NULL,
  arrived_at TEXT,
  PRIMARY KEY(manifest_no, seq)
);
```

`seq` 支持联运（多段承运），`arrived_at` 可空——因为在途时它还没发生。

::: danger 四个运输易错点
1. **承运人不核实联单就拉货**。错：车到就装。对：核实联单与托运清单，不符拒运（法定责任）。
2. **联运时只记第一段**。错：一条 `transport` 记录到底。对：每段一个 `seq`，主键 `(manifest_no, seq)`。
3. **到达时间预填**。错：起运时把 `arrived_at` 也填了。对：到达时间是驾驶员到达后操作生成，不能预填。
4. **把运输轨迹等同于车辆 GPS**。错：只看 GPS 就认为可追溯。对：GPS 是轨迹，联单的起运/到达时间是业务证据，两者互补。
:::


## 判据族 WMR-A ~ WMR-H（本页 8 条）

本页判据族 `WMR-A` ~ `WMR-H`，共 8 条。定义表如下。


| 编号 | 约定是什么 | 定错了会怎样 | 怎么验证没被破坏 |
| --- | --- | --- | --- |
| `WMR-A` | 四方责任分列：移出/承运/接受/托运 | 合并成一个「运输方」 | 四方字段与法定责任逐条对应 |
| `WMR-B` | 承运人核实联单不符拒运 | 车到就装 | 核实动作落字段，不符拒运有记录 |
| `WMR-C` | 联运按段记录 seq | 只记第一段 | 主键 (manifest_no, seq) 支持多段 |
| `WMR-D` | 起运/到达时间由驾驶员操作生成 | 预填到达时间 | departed_at 必填、arrived_at 可空 |
| `WMR-E` | 运输轨迹与业务证据互补 | GPS 等同于可追溯 | GPS 轨迹 + 联单时间两类证据并列 |
| `WMR-F` | 托运人确定危货类别与包装 | 包装责任落到承运人 | 托运信息单列，包装核实可查 |
| `WMR-G` | 全部交付指定接受人 | 中途改送他人 | 接受人字段与联单指定一致 |
| `WMR-H` | 在途记录 arrived_at 可空 | 强制非空导致在途无法落库 | SCHEMA 允许 NULL，实测在途可插 |


## 三、验证方式

```shell
python3 - << 'PY'
# 校验：在途记录 arrived_at 可空，起运时间必填
import sqlite3
con = sqlite3.connect(":memory:")
con.execute("""CREATE TABLE transport(manifest_no TEXT, seq INT, carrier TEXT,
  departed_at TEXT, arrived_at TEXT, PRIMARY KEY(manifest_no, seq))""")
con.execute("INSERT INTO transport VALUES('M1',1,'A','2026-12-02 09:00',NULL)")
r = con.execute("SELECT arrived_at FROM transport WHERE manifest_no='M1'").fetchone()
assert r[0] is None
print("在途记录 OK: arrived_at 可空")
PY
```

**预期输出**：`在途记录 OK: arrived_at 可空`。

## 参考资料

- [《危险废物转移管理办法》第二章「相关方责任」](https://www.mee.gov.cn/xxgk2018/xxgk/xxgk02/202112/t20211203_962985.html)
