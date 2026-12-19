# 堆场箱位与翻箱

堆场不是平面的仓库，是**贝（bay）× 列（row）× 层（tier）的三维栈**。一只箱压在另一只箱上面，先到的想走、后到的挡着，就得先把它挪开——这就是**翻箱（rehandle）**。这一页用栈高 5 的实测说明：为什么随机堆存比按离场批次分层多 **10.4 倍**翻箱，以及为什么「离场序」才是堆场调度的第一关键字。

![堆场箱位与翻箱](../assets/pc-yard.svg)

::: tip 一句话理解
翻箱的本质是**「离场顺序」和「堆存顺序」不一致**；把先走的堆在上面，翻箱就从 1.04 次/提箱降到 0.10 次/提箱。
:::

## 一、三维箱位模型

堆场用三段坐标定位一只箱：

| 坐标 | 英文 | 含义 | 取值范围（本册） |
| --- | --- | --- | --- |
| 贝位 | Bay | 沿船艏艉方向的序号 | 1~40 |
| 列位 | Row | 横向列号 | 奇数列 20 尺、偶数列 40 尺 |
| 层高 | Tier | 垂直堆叠层号 | 1~5（栈高 5） |

一只箱落到 `yard_slot`，占一个唯一的三坐标。本册在 `yard_slot` 表上建了**部分唯一索引** `ux_active_slot`，保证同一只箱只能占一个活跃槽位（防止「系统里同时在两个位置」的竞态）。

```sql [yard_slot_ddl.sql]
CREATE TABLE yard_slot(
  slot_id TEXT PRIMARY KEY,
  block   INTEGER,
  bay     INTEGER,
  tier    INTEGER,
  box_id  INTEGER UNIQUE REFERENCES container(box_id)
);
-- 部分唯一索引：活跃箱只能有一个槽位
CREATE UNIQUE INDEX ux_active_slot ON yard_slot(box_id) WHERE box_id IS NOT NULL;
```

## 二、翻箱的成因：栈是后进先出

堆场的一个贝位列是一个**栈**：先进去的在底下，后进去的在上面。但**离场顺序不一定等于进场顺序**——先到的船可能后走，后到的船可能先开。于是：

- 如果目标箱在栈底、上面压着 4 只**离场更晚**的箱，取它要翻 4 次；
- 如果入栈时就按「离场越晚越靠下」排好，先走的都在上面，取箱几乎零翻。

这就是堆场调度的核心：**入栈时就要知道这只箱什么时候走**（`dep_group`，离场批次）。

## 三、三种策略的实测翻箱率

`seed=20261219`，栈高 5，每栈 5 只箱各带一个离场序号（1~20，越小越急）与重量（4~30 吨），按离场序依次取箱，统计取每只箱前需要翻开的、离场更晚的箱数。400 次试验：

| 策略 | 入栈规则 | 翻箱数 / 提箱 | 相对倍数 |
| --- | --- | ---: | ---: |
| 随机堆存 | 随便找空位 | **1.04** | 10.4× |
| 按离场批次分层 | 离场越晚越靠下 | **0.10** | 1.0× |
| 批次 + 重量分层 | 先按批次、重箱靠下 | **0.10** | 1.0× |

![翻箱率对比](../assets/pc-yard.svg)

**读数解读**：

1. **随机堆存 1.04 次/提箱**意味着平均每提一只箱就要多搬一次——按 120,000 箱算，就是 12.5 万次额外搬移，每次搬移动辄几分钟，累积起来是天级的吞吐损失。
2. **按离场批次分层直接降到 0.10**，降幅 90.4%。重量分层没有进一步改善（都是 0.10），说明在这个模型里**离场序是主因，重量是次要的**——这与直觉「重箱得垫底」不同。
3. 但重量分层在**实际作业**里仍有用：重箱垫底是**安全要求**（防压塌、防重心过高），不是为了减翻箱。本册把两条纪律分开写。

::: danger 堆场调度的三个坑
1. **只看「有没有空位」就落箱**——不看离场序，等于选择 1.04 次/提箱的翻箱率。
   - 正确做法：入栈前读 `container.dep_group`，把离场晚的放下面。
2. **为了减翻箱把重箱堆上层**——离场序是主因，堆上层反而有安全风险。
   - 正确做法：安全约束（重箱垫底）与效率约束（离场序）同时满足，冲突时安全优先。
3. **同一箱在堆场系统里占两个槽位**——并发落箱时没有唯一约束，会出现「一箱两位」。
   - 正确做法：`CREATE UNIQUE INDEX ux_active_slot ... WHERE box_id IS NOT NULL`，实战页 `C5_ONE_ACTIVE_SLOT` 断言会验。
:::

## 四、可复现的翻箱实验

```python [rehandle.py]
import random
random.seed(20261219)

def rehandle(strategy, trials=400):
    total, picks = 0, 0
    for _ in range(trials):
        deps = [random.randint(1, 20) for _ in range(5)]   # 离场序
        wts  = [random.randint(4, 30) for _ in range(5)]   # 重量
        if strategy == "random":
            stack = list(zip(deps, wts))
        elif strategy == "group":
            stack = sorted(zip(deps, wts), key=lambda x: -x[0])  # 急的在上
        else:
            stack = sorted(zip(deps, wts), key=lambda x: (-x[0], -x[1]))
        rem = list(enumerate(stack))  # (索引, (dep, wt))，索引大=在上
        for dep in sorted(deps):
            idx = next((i for i, (d, w) in rem if d == dep), None)
            if idx is None: continue
            total += sum(1 for i, (d, w) in rem if i > idx)  # 上方挡路的箱
            picks += 1
            rem = [(i, p) for i, p in rem if i != idx]
    return total / picks

for s, n in [("random", "随机堆存"), ("group", "按离场批次分层"), ("weight", "批次+重量分层")]:
    print(f"{n}: {rehandle(s):.2f} 翻/提箱")
```

**预期输出**：

```text
随机堆存: 1.04 翻/提箱
按离场批次分层: 0.10 翻/提箱
批次+重量分层: 0.10 翻/提箱
```

## 五、判据族 PCY-A ~ PCY-H（本页 8 条）

| 编号 | 约定是什么 | 定错了会怎样 | 怎么验证没被破坏 |
| --- | --- | --- | --- |
| `PCY-A` | 箱位用贝/列/层三坐标唯一确定 | 只记「A 区」，找不到具体层 | `yard_slot` 三坐标字段齐全 |
| `PCY-B` | 每只箱带 `dep_group` 离场批次 | 入栈时不知道何时走，只能随机 | `container.dep_group` 存在且被入栈逻辑读 |
| `PCY-C` | 入栈按离场序分层（晚的靠下） | 翻箱 1.04 次/提箱 | 翻箱实验读数 ≤0.10 |
| `PCY-D` | 重箱垫底是安全约束，与效率约束分开 | 为减翻箱把重箱堆上层 | 文档两条约束分列 |
| `PCY-E` | 同一箱只能占一个活跃槽位 | 并发落箱出现「一箱两位」 | `ux_active_slot` 部分唯一索引存在 |
| `PCY-F` | 翻箱率以「次/提箱」为单位并带分母 | 「翻箱 1.04」不知道是什么口径 | 表头写「翻箱数/提箱」 |
| `PCY-G` | 栈高显式声明（本例 5） | 栈高变了读数不可比 | 脚本与文档都写「栈高 5」 |
| `PCY-H` | 随机堆存作为反面对照保留 | 只报好策略，看不出改善幅度 | 三种策略读数并列 |

## 六、验证方式

1. 执行 `rehandle.py`，确认随机堆存约 1.04、分层约 0.10（±0.02）。
2. 在内存 SQLite 建 `yard_slot` 与部分唯一索引，对同一 `box_id` 插两次，确认第二次被拒（`C5_ONE_ACTIVE_SLOT` 断言）。
3. 把 `dep_group` 字段删掉重跑入栈逻辑，确认翻箱率回退到 1.04——证明「离场序」是改善的根因。

## 七、下一步

- 箱怎么过闸、箱号怎么校验 → [闸口与箱号校验](../GateOps/index.md)。
- 空箱重箱为什么要分区 → [空重箱与滞箱费](../EmptyLaden/index.md)。
- 岸桥怎么按贝位走 → [岸桥作业序](../CraneSequence/index.md)。

## 参考资料

- [仓储作业与波次拣选](../../WarehouseOps/index.md)——平面拣选与三维堆场的边界
- 《集装箱码头生产作业基本术语》，中国港口协会
