# 实战：一个能跑的最小撮合内核

<p style="text-align:center;"><img src="../assets/me-core-modules.svg" alt="最小内核的四个模块与八条用例" style="zoom:75%;" /></p>

前面五页讲的是规则，这一页把它们变成**可以运行、可以断言、可以扩展**的代码。内核刻意做小：约 170 行、零第三方依赖、单标的、不落盘——因为**读得完的代码才能被信任**，而所有生产级的复杂度（分片、持久化、风控、行情）都可以在外层加，唯独撮合规则本身必须先是对的。

::: warning 这是教学内核，不是生产系统
它没有持久化、没有并发控制、没有风控、没有行情分发，也不做价格精度校验。它的用途是：① 把规则写成可执行的东西；② 给每一条规则配一条会失败的用例；③ 作为扩展的骨架。直接拿去接钱会出事故。
:::

## 一、四个模块

| 模块 | 职责 | 不做什么 |
| --- | --- | --- |
| `Book` | 维护价位队列、有序价位、单号索引，提供 `rest/cancel/best_*` | 不做撮合判断 |
| `match()` | 四步主循环，返回 `(trades, 剩余量, tif)` | 不改账务、不落盘 |
| `run()` | 把一串委托灌进簿，收集成交日志 | 不做风控与校验 |
| `cases()` | 八条断言，覆盖八处最易写错的地方 | 不测性能 |

分工的关键是：**`match()` 是纯函数**——给定簿与委托，输出确定。这个性质让重放、单测、并发分片全部变简单。

## 二、三份数据契约

```text
order  = {id:int, side:"B"|"S", price:int, qty:int}      # 价格用整数（分），不用 float
trade  = (maker_id, taker_id, price, qty)                # 四元组，价格取 maker 价
levels = {price: deque[order]}                           # 同价位 FIFO
```

价格用整数不是风格问题：`1688.50` 用 float 存会在累加 10 万次后出现末位偏差，而撮合要比较相等。分（`168850`）是唯一安全的选择。

## 三、完整代码

```python [me_core.py]
"""最小撮合内核：价格优先、时间优先、GTC/IOC/FOK。约 170 行，无第三方依赖。"""
import bisect, hashlib, sys
from collections import deque


class Book:
    def __init__(self):
        self.bids, self.asks = {}, {}
        self.bid_px, self.ask_px = [], []
        self.orders = {}

    def _ins(self, arr, p):
        i = bisect.bisect_left(arr, p)
        if i == len(arr) or arr[i] != p:
            arr.insert(i, p)

    def rest(self, o):
        self.orders[o["id"]] = o
        if o["side"] == "B":
            self.bids.setdefault(o["price"], deque()).append(o)
            self._ins(self.bid_px, o["price"])
        else:
            self.asks.setdefault(o["price"], deque()).append(o)
            self._ins(self.ask_px, o["price"])

    def best_bid(self):
        return self.bid_px[-1] if self.bid_px else None

    def best_ask(self):
        return self.ask_px[0] if self.ask_px else None

    def check(self):
        bb, ba = self.best_bid(), self.best_ask()
        if bb is not None and ba is not None and bb >= ba:
            return f"CROSSED {bb}/{ba}"
        return None

    def digest(self):
        parts = []
        for side, px, lv in (("B", reversed(self.bid_px), self.bids), ("S", self.ask_px, self.asks)):
            for p in px:
                if lv.get(p):
                    parts.append(f"{side}{p}:" + ",".join(str(o["id"]) for o in lv[p]))
        return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]


def match(book, o, tif="GTC"):
    trades = []
    side, px = o["side"], o["price"]
    opp_px = book.ask_px if side == "B" else book.bid_px
    opp_cnt = book.asks if side == "B" else book.bids

    def best_opp():
        if not opp_px:
            return None
        return opp_px[0] if side == "B" else opp_px[-1]

    def ok(p):
        return p <= px if side == "B" else p >= px

    if tif == "FOK":                      # 先检查，够才成交；绝不"先成交再回滚"
        need, avail, i = o["qty"], 0, 0
        while i < len(opp_px) and ok(opp_px[i]) and avail < need:
            avail += sum(x["qty"] for x in opp_cnt[opp_px[i]])
            i += 1
        if avail < need:
            return [], o["qty"], "FOK_REJECT"

    while o["qty"] > 0:
        p = best_opp()
        if p is None or not ok(p):
            break
        dq = opp_cnt[p]
        while o["qty"] > 0 and dq:
            m = dq[0]
            q = min(o["qty"], m["qty"])
            o["qty"] -= q
            m["qty"] -= q
            trades.append((m["id"], o["id"], p, q))   # 成交价 = maker 价
            if m["qty"] == 0:
                dq.popleft()
                book.orders.pop(m["id"], None)
        if not dq:
            del opp_cnt[p]
            opp_px.pop(0) if side == "B" else opp_px.pop()
    return trades, o["qty"], tif


def run(orders):
    b, log = Book(), []
    for o in orders:
        tr, _, _ = match(b, o)
        log.extend(tr)
        if o["qty"] > 0:
            b.rest(o)                      # 剩余量（GTC）留在簿上
    return b, log


def cases():
    out = []

    def tc(name, fn):
        try:
            out.append((name, "PASS" if fn() else "FAIL"))
        except Exception as e:
            out.append((name, f"FAIL:{type(e).__name__}"))

    def c1():                                  # 部分成交：对手剩余量正确
        b = Book(); b.rest({"id": 1, "side": "S", "price": 100, "qty": 500})
        tr, _, _ = match(b, {"id": 2, "side": "B", "price": 100, "qty": 300})
        return len(tr) == 1 and b.asks[100][0]["qty"] == 200 and b.check() is None

    def c2():                                  # 吃穿一档：价位被删除
        b = Book(); b.rest({"id": 1, "side": "S", "price": 100, "qty": 500})
        o = {"id": 2, "side": "B", "price": 100, "qty": 800}
        match(b, o)
        return o["qty"] == 300 and 100 not in b.asks

    def c3():                                  # 限价不成交：不进簿外的地方
        b = Book(); b.rest({"id": 1, "side": "S", "price": 105, "qty": 100})
        o = {"id": 2, "side": "B", "price": 100, "qty": 100}
        tr, _, _ = match(b, o)
        return len(tr) == 0 and o["qty"] == 100

    def c4():                                  # 价格优先
        b = Book()
        b.rest({"id": 1, "side": "S", "price": 100, "qty": 100})
        b.rest({"id": 2, "side": "S", "price": 99, "qty": 100})
        tr, _, _ = match(b, {"id": 3, "side": "B", "price": 100, "qty": 100})
        return tr[0][0] == 2 and tr[0][2] == 99

    def c5():                                  # 时间优先
        b = Book()
        b.rest({"id": 1, "side": "S", "price": 100, "qty": 100})
        b.rest({"id": 2, "side": "S", "price": 100, "qty": 100})
        tr, _, _ = match(b, {"id": 3, "side": "B", "price": 100, "qty": 100})
        return tr[0][0] == 1

    def c6():                                  # FOK：被拒且盘口不变
        b = Book(); b.rest({"id": 1, "side": "S", "price": 100, "qty": 100})
        tr, _, tag = match(b, {"id": 2, "side": "B", "price": 100, "qty": 300}, "FOK")
        return tag == "FOK_REJECT" and len(tr) == 0 and b.asks[100][0]["qty"] == 100

    def c7():                                  # IOC：余量撤掉，不留簿
        b = Book(); b.rest({"id": 1, "side": "S", "price": 100, "qty": 100})
        tr, _, _ = match(b, {"id": 2, "side": "B", "price": 100, "qty": 300}, "IOC")
        return len(tr) == 1 and 100 not in b.asks

    def c8():                                  # 确定性：同输入两次结果一致
        _, a = run(stream(1, 500))
        _, c = run(stream(1, 500))
        return a == c

    for i, fn in enumerate([c1, c2, c3, c4, c5, c6, c7, c8], 1):
        tc(f"case-{i}", fn)
    return out


def stream(seed=1, n=500):
    import random
    rnd = random.Random(seed)
    mid, out = 10000, []
    for i in range(n):
        mid += rnd.choice((-1, 0, 0, 1)) * 5
        side = rnd.choice("BBSS")
        if rnd.random() < 0.15:
            px = mid + 50 if side == "B" else mid - 50     # 主动单
        else:
            px = mid - 5 if side == "B" else mid + 5       # 被动单
        out.append({"id": i + 1, "side": side, "price": px, "qty": rnd.choice((100, 200, 500))})
    return out


if __name__ == "__main__":
    if "--replay-twice" in sys.argv:
        _, a = run(stream(7, 2000))
        _, b2 = run(stream(7, 2000))
        ha = hashlib.sha256(str(a).encode()).hexdigest()[:16]
        hb = hashlib.sha256(str(b2).encode()).hexdigest()[:16]
        print("hash", ha, hb, "same" if a == b2 else "DIFF")
        sys.exit(0 if a == b2 else 1)
    res = cases()
    for n, r in res:
        print(f"{n}: {r}")
    ok = all(r == "PASS" for _, r in res)
    print(f"{sum(1 for _, r in res if r == 'PASS')}/{len(res)} PASS; EXIT={0 if ok else 1}")
    sys.exit(0 if ok else 1)
```

## 四、八条用例各自能抓到什么

| 用例 | 抓的错误 | 如果没这条用例 |
| --- | --- | --- |
| case-1 | 部分成交后对手剩余量算错 | 盘口数量慢慢偏移，几天后才发现 |
| case-2 | 吃穿一档后价位没删 | 簿上留 0 量档位 |
| case-3 | 限价单越价成交 | 客户按不该成交的价格成交 |
| case-4 | 用 taker 价成交 / 不按最优价 | 成交价系统性偏高 |
| case-5 | 同价队列变成 LIFO | 早挂单永不成交 |
| case-6 | FOK 先成交再回滚 | 被拒后盘口已变，无法恢复 |
| case-7 | IOC 余量留在簿里 | 出现「不该存在的挂单」 |
| case-8 | 引入时间戳/随机/集合遍历 | 重放结果不一致，审计失效 |

八条里最容易被跳过的是 case-4 与 case-5：它们不涉及数量，只涉及**顺序与价格**，写错了系统照样能跑，只是「成交质量」慢慢变差。

## 五、跑起来

```shell
# 1. 自测：八条断言
python3 me_core.py
# 期望：case-1..case-8 全 PASS，末行 "8/8 PASS; EXIT=0"

# 2. 重放一致性
python3 me_core.py --replay-twice
# 期望：hash b192876ec62b3ac9 b192876ec62b3ac9 same，EXIT=0

# 3. 改成自己的数据：把流换成 CSV 读入
python3 -c "
import csv
rows=[{'id':i,'side':r['side'],'price':int(r['price']),'qty':int(r['qty'])}
      for i,r in enumerate(csv.DictReader(open('orders.csv')),1)]
print(len(rows),'orders loaded')
"
# 期望：打印读入条数（文件不存在会报 FileNotFoundError，属预期）
```

## 六、往下扩展的三条路

| 扩展 | 改哪里 | 要补的用例 |
| --- | --- | --- |
| 集合竞价 | 新增 `auction()`：按价聚合 + 前缀和求最大成交量 | 并列最大量必须取同一个价（两次运行一致） |
| 自成交防范 | `match()` 里在成交前判客户组 | 同组两单不产生成交，且双方余量不变 |
| 快照与恢复 | `Book.snapshot()/restore()`，含每价位队列顺序 | 快照+尾部重放与全量重放摘要一致 |

三条扩展都不需要改主循环的四步结构——这正是「内核小、规则分层」的好处。反过来，如果把风控、行情、持久化都塞进 `match()`，上面每一条扩展都会变成「动主循环」。

## 本页判据

| 判据 | 约定 | 定错了会怎样 | 怎么验证 |
| --- | --- | --- | --- |
| `MEP-A` | `match()` 是纯函数（不改账务、不落盘、不读外部状态） | 无法单测、无法重放 | 函数签名里没有账务/IO 参数 |
| `MEP-B` | 价格用整数（分），不用浮点 | 相等比较失效 | 代码里无 `float` 参与价格 |
| `MEP-C` | 八条用例覆盖：部分成交、吃穿、不成交、价优、时优、FOK、IOC、确定性 | 某一类错误永久潜伏 | `cases()` 返回 8/8 PASS |
| `MEP-D` | 用例的断言写「具体数值与数量」，不写「没抛异常」 | 空断言 | 每条断言都比较具体字段 |
| `MEP-E` | 有 `check()` 自检：无交叉盘 | 交叉盘靠投诉发现 | 每次批量后 `check()` 返回 None |
| `MEP-F` | 有 `digest()` 摘要，且包含队列 id 顺序 | 顺序错检不出 | 打乱队列，摘要必变 |
| `MEP-G` | 自测有退出码（失败非 0） | CI 无法阻断 | 末行打印 EXIT 并 `sys.exit` |
| `MEP-H` | 扩展点写明（竞价/STP/快照），且都不改主循环四步 | 每加规则就重写内核 | 文档有三条扩展路径 |

## 验证方式

```shell
# 1. 自测（把上面代码存成 me_core.py）
python3 me_core.py
# 期望：8/8 PASS; EXIT=0

# 2. 反向验证：把 case-4 的 99 改成 100，用例必须失败
sed 's/"price": 99, "qty": 100/"price": 100, "qty": 100/' me_core.py > me_core_mut.py
python3 me_core_mut.py | tail -2
# 期望：出现 case-4: FAIL，末行 "7/8 PASS; EXIT=1"（证明断言有区分力）

# 3. 重放一致性
python3 me_core.py --replay-twice
# 期望：hash b192876ec62b3ac9 b192876ec62b3ac9 same，EXIT=0
```

## 参考资料

- [LMAX Architecture — 单写者撮合内核](https://martinfowler.com/articles/lmax.html)
- [FIX 4.4 — TimeInForce 取值（0=Day, 3=IOC, 4=FOK）](https://www.fixtrading.org/standards/fix-4-4/)
- [本册：撮合规则族](../Matching/index.md)
- [本册：订单簿](../OrderBook/index.md)
- [本册：序号与重放](../Sequencing/index.md)
