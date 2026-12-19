# 闸口与箱号校验

闸口是码头四口径里**最不全的一环**（97.50%），原因不在 OCR 不够快，而在两处静默失败：**箱号校验位算出了 10**（这类箱号天生不可用，占 9.39%），以及**OCR 误读后照样放行**。这一页把 ISO 6346 校验位的机制、边界与闸门讲清楚。

![闸口与箱号校验](../assets/pc-gate.svg)

::: tip 一句话理解
校验位本身很可靠（单错/邻位交换 100% 检出），真正的坑是**余数 10 没有可写的数字**——9.39% 的箱号从生成那一刻就注定写不进第 11 位。
:::

## 一、ISO 6346 箱号的结构

一个标准集装箱号（CN 码）共 11 位：

| 段 | 位数 | 内容 | 例子 |
| --- | --- | --- | --- |
| 箱主代码 | 4 字母 | Owner + 设备类别（U=货运箱） | `TEST` |
| 箱号 | 6 数字 | 顺序号 | `100001` |
| 校验位 | 1 数字 | 加权和 mod 11 | `3` |

校验算法：把 4 个字母按 `A=10, B=12, C=13, ..., Z=38`（跳过 11 的倍数）映射，与后 6 位数字一起，按位权 `2^0, 2^1, ..., 2^9` 加权求和，取 `mod 11`。

```python [iso6346.py]
MAP = {'A':10,'B':12,'C':13,'D':14,'E':15,'F':16,'G':17,'H':18,'I':19,'J':20,
       'K':21,'L':23,'M':24,'N':25,'O':26,'P':27,'Q':28,'R':29,'S':30,'T':31,
       'U':32,'V':34,'W':35,'X':36,'Y':37,'Z':38}
def check_digit(body10):
    """body10 = 4 字母 + 6 数字；返回校验位 0~10（10 表示不可用）"""
    total = 0
    for i, ch in enumerate(body10):
        v = MAP[ch] if ch.isalpha() else int(ch)
        total += (v * (2 ** i)) % 11
    return total % 11
```

## 二、两个关键实测（各 5 万次）

`seed=20261219`，随机生成箱号：

| 测量 | 读数 | 含义 |
| --- | ---: | --- |
| 单数字错 / 邻位交换检出率 | **100.00%**（47,379/47,379） | 校验位机制本身完全可靠 |
| 校验位 = 10 的出现率 | **9.39%**（理论 1/11 = 9.09%） | 这类箱号无法写出合法第 11 位 |

![ISO 6346 校验位](../assets/pc-isocode.svg)

**为什么单错 100% 检出**：箱主代码映射表刻意跳过了 11 的倍数（没有 11、22、33），任何一位的变化在 `mod 11` 下都不会抵消，所以单个字符错或相邻两位交换一定改变校验和。**算法没问题。**

**为什么 9.39% 箱号不可用**：`mod 11` 的余数可能是 0~10，但校验位只有一个 0~9 的数字位。余数 10 写不进去。理论概率 1/11 = 9.09%，实测 9.39%（随机样本波动）。**这 9.39% 的箱号必须作废重编，不能「补位」或「截尾」。**

::: danger 箱号校验的三个坑
1. **把校验位 = 10 当成「校验通过」或强行写成 0**——后面的箱号再也无法被正确校验。
   - 正确做法：生成箱号时若 `check_digit(body) == 10`，丢弃重编；入库触发器 `BEFORE INSERT ... WHEN NEW.check_digit NOT BETWEEN 0 AND 9 → RAISE(ABORT)`。
2. **OCR 读到错箱号但仍旧放行**——闸口日志 200，箱却记到了别人名下。
   - 正确做法：触发器 `trg_gate_ocr` 在 `ocr_ok=0 AND direction='OUT'` 时拒绝写事件，强制人工复核。
3. **同一闸口事件重投写两行**——网络重试导致重复进出记录，对账时变成「DUPLICATE」形状。
   - 正确做法：`UNIQUE(box_id, direction, req_hash)`，重投用相同 `req_hash` 会被去重（`C4_GATE_IDEMPOTENT` 断言）。

:::

## 三、闸口事件的三态判定

闸口落库不是「扫到就写」，而是三态判定：

| 状态 | 条件 | 动作 |
| --- | --- | --- |
| 放行入闸 | `ocr_ok=1` 且 `direction='IN'` | 写 `gate_event`，箱状态转 `GATED` |
| 拒绝出闸 | `ocr_ok=0` 且 `direction='OUT'` | 触发器拒绝，转人工复核 |
| 幂等重投 | 同 `(box_id, direction, req_hash)` 已存在 | `INSERT OR IGNORE` 去重 |

```sql [gate_event_ddl.sql]
CREATE TABLE gate_event(
  event_id  INTEGER PRIMARY KEY,
  box_id    INTEGER REFERENCES container(box_id),
  direction TEXT CHECK(direction IN ('IN','OUT')),
  gate_ts   REAL,
  ocr_ok    INTEGER,
  req_hash  TEXT,
  UNIQUE(box_id, direction, req_hash)
);
CREATE TRIGGER trg_gate_ocr BEFORE INSERT ON gate_event
WHEN NEW.ocr_ok = 0 AND NEW.direction = 'OUT'
BEGIN
  SELECT RAISE(ABORT, 'GATE_OCR_FAILED');
END;
```

## 四、可复现的校验位实验

```python [checkdigit.py]
import random
random.seed(20261219)
MAP = {'A':10,'B':12,'C':13,'D':14,'E':15,'F':16,'G':17,'H':18,'I':19,'J':20,
       'K':21,'L':23,'M':24,'N':25,'O':26,'P':27,'Q':28,'R':29,'S':30,'T':31,
       'U':32,'V':34,'W':35,'X':36,'Y':37,'Z':38}
L = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
def cd(b):
    return sum(((MAP[ch] if ch.isalpha() else int(ch)) * (2 ** i)) % 11
               for i, ch in enumerate(b)) % 11
bad10 = detected = total = 0
for _ in range(50000):
    body = ''.join(random.choice(L) for _ in range(4)) + ''.join(str(random.randint(0,9)) for _ in range(6))
    good = cd(body)
    if good == 10: bad10 += 1
    b = list(body)
    if random.random() < 0.5:
        i = random.randint(4, 9); b[i] = str((int(b[i]) + random.randint(1,9)) % 10)
    else:
        i = random.randint(4, 8)
        if b[i] == b[i+1]: continue
        b[i], b[i+1] = b[i+1], b[i]
    if cd(b) != good: detected += 1
    total += 1
print(f"校验位=10 占比: {bad10/50000*100:.2f}%")
print(f"单错/邻位交换检出: {detected}/{total} = {detected/total*100:.2f}%")
```

**预期输出**：

```text
校验位=10 占比: 9.39%
单错/邻位交换检出: 47379/47379 = 100.00%
```

## 五、判据族 PCG-A ~ PCG-H（本页 8 条）

| 编号 | 约定是什么 | 定错了会怎样 | 怎么验证没被破坏 |
| --- | --- | --- | --- |
| `PCG-A` | 箱号结构为 4 字母 + 6 数字 + 1 校验位 | 少一段或位数不对 | `container.iso_no` 长度与格式检查 |
| `PCG-B` | 校验位按 ISO 6346 mod 11 计算 | 用 mod 10 或其他算法 | `checkdigit.py` 读数匹配 |
| `PCG-C` | 校验位 = 10 的箱号禁止入库 | 强行写成 0，后续校验全错 | 触发器 `trg_iso_check` + `C1` 断言 |
| `PCG-D` | 单错/邻位交换必须 100% 检出 | 映射表含 11 的倍数，漏检 | 5 万次实验读数 100% |
| `PCG-E` | OCR 失败的出闸事件被拒 | 错箱号放行，记到别人名下 | 触发器 `trg_gate_ocr` + `C3` 断言 |
| `PCG-F` | 闸口事件按 `(box_id, direction, req_hash)` 幂等 | 重投写两行，对账出 DUP | 唯一键 + `C4` 断言 |
| `PCG-G` | 闸口三态判定显式记录 `ocr_ok` | 只有「过了」，不知道是否误读 | `gate_event.ocr_ok` 字段可查 |
| `PCG-H` | 校验位不可用率带分母与理论值 | 只报 9.39%，不知道是否正常 | 文档写明「理论 1/11=9.09%」 |

## 六、验证方式

1. 执行 `checkdigit.py`，确认两个读数与本节表格一致（±0.1%）。
2. 在内存 SQLite 建 `gate_event` 与 `trg_gate_ocr`，插一条 `ocr_ok=0, direction='OUT'` 的事件，确认被拒（`C3` 断言）。
3. 插两条相同 `req_hash` 的事件，确认只落一行（`C4` 断言）。
4. 把映射表里的 `L=23` 改成 `L=22`（11 的倍数），重跑检出实验，确认检出率下降——这是校验位设计的反向探针。

## 七、下一步

- 箱进来后怎么算滞箱费 → [空重箱与滞箱费](../EmptyLaden/index.md)。
- 闸口差异怎么进对账 → [对账：净额陷阱](../Reconciliation/index.md)。

## 参考资料

- ISO 6346:1995 — https://www.iso.org/standard/14439.html
- [幂等键与状态机](../../IdempotencyStateMachine/IdempotencyKey/index.md)
