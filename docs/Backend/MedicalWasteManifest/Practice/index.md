# 实战：九表三触发器十一断言

这一页把前面所有判据落成一套**可运行、可证伪**的 SQLite 库：9 张表 + 3 个触发器 + 11 条断言（10 正 + 1 反向探针）。全部在本机实测通过（`EXIT=0`）。判据族 `WMX`。

![Practice：表结构与断言](../assets/mw-schema.svg)

## 一、库表全景

::: info 运行环境（非生产压测）
Python 3.13.12 + SQLite 3.50.4，`sqlite3.connect(":memory:")`。以下 DDL 与断言为本机实测输出，脚本不入库；读者在自己的工程里复现。
:::

| 表 | 作用 | 主键 / 唯一键 |
| --- | --- | --- |
| `facility` | 机构 | `facility_id` |
| `waste_category` | 五类废物代码 | `code` |
| `bag` | 单袋 | `bag_id` |
| `storage_batch` | 暂存批次 | `batch_id` |
| `bag_in_batch` | 袋与批次关联 | `(batch_id, bag_id)` + `UNIQUE(bag_id)` |
| `manifest` | 联单 | `manifest_no` |
| `transport` | 运输段 | `(manifest_no, seq)` |
| `acceptance` | 接受 | `manifest_no` |
| `disposal` | 处置 | `manifest_no` |
| `recon_diff` | 对账差异 | `(manifest_no, shape)` |

## 二、三个触发器

```sql [trg_paper_supp 纸质兜底补录]
CREATE TRIGGER trg_paper_supp AFTER INSERT ON manifest
WHEN NEW.form='PAPER' AND NEW.supplemented_at IS NULL
BEGIN
  INSERT INTO recon_diff(manifest_no, shape, delta_ton)
  VALUES(NEW.manifest_no,'DOC_MISSING',0);
END;
```

```sql [trg_major_diff 重大差异判定]
CREATE TRIGGER trg_major_diff AFTER INSERT ON acceptance
BEGIN
  UPDATE acceptance SET major_diff='QUANTITY'
   WHERE manifest_no=NEW.manifest_no
     AND abs(NEW.accept_ton-(SELECT move_ton FROM manifest WHERE manifest_no=NEW.manifest_no))
         > 0.05*(SELECT move_ton FROM manifest WHERE manifest_no=NEW.manifest_no);
END;
```

```sql [trg_disposal_gate 拒收禁处置]
CREATE TRIGGER trg_disposal_gate BEFORE INSERT ON disposal
WHEN (SELECT decision FROM acceptance WHERE manifest_no=NEW.manifest_no)='REJECT'
BEGIN
  SELECT RAISE(ABORT, 'REJECTED_CANNOT_DISPOSE');
END;
```

## 三、十条正向断言（实测输出）

```log [本机实测输出]
=== C1 五类废物代码 ===
PASS: 五类废物代码全部 841-xxx-01
=== C2 电子联单无 DOC_MISSING ===
PASS: 电子联单不产生缺补录差异
=== C3 纸质未补录被触发器登记 ===
PASS: 纸质无补录时间 -> DOC_MISSING
=== C4 重大差异被触发器改写 ===
PASS: 0.430 vs 0.500 差 14% -> QUANTITY
=== C5 正常链不误判重大差异 ===
PASS: 0.098 vs 0.100 差 2% -> NONE
=== C6 一袋只进一个批次 ===
PASS: 同袋不可进两批次(UNIQUE bag_id)
=== C7 拒收不可处置 ===
PASS: 拒收不可进入处置(RAISE ABORT)
=== C8 处置必须挂接受 ===
PASS: 无接受不可处置(FK)
=== C9 重量正数约束 ===
PASS: 重量必须为正(CHECK)
=== C10 联单编号唯一 ===
PASS: 联单编号不可重(PK)
```

## 四、反向探针 N1（最强证据）

反向探针的意义：**证明拦截真的来自机制，而不是数据碰巧**。删掉 `trg_major_diff` 后，同样的 14% 差异必须不再被标记：

```log [本机实测输出]
=== N1 反向探针：删触发器后重大差异漏标 ===
PASS: 删触发器后 14% 差异仍为 NONE（证明拦截来自触发器）

ALL PASS, EXIT=0
```

## 五、三个坑与修正

1. **`SUM()` 空集返回 `NULL`**：`recon_diff` 无行时 `SUM(delta_ton)` 是 `NULL`，`NULL > 0` 不成立，差异会被漏报。修正：`COALESCE(SUM(delta_ton), 0)`。
2. **`executescript` 与触发器**：用 `con.executescript(DDL)` 一次执行整个 DDL（含 `BEGIN...END` 触发器），不要用 `DDL.split(';')`——后者会把触发器内部的 `END;` 切断。
3. **触发器 `WHEN` 里的子查询**：`trg_major_diff` 在 `AFTER INSERT` 时用 `UPDATE` 改写本行，SQLite 支持但要注意不要写成递归触发；本项目三个触发器无递归。

::: danger 三个实战易错点
1. **反向探针写成「删除数据」而不是「删除机制」**。错：删掉那条差异记录看会不会重现。对：删掉触发器/约束，看原本被拦的行为是否成功。
2. **断言只看 PASS 不看 EXIT**。错：打印了 PASS 就以为过了。对：脚本用 `sys.exit(0)`，外层检查 `EXIT=0`。
3. **把触发器逻辑写进应用层**。错：在 Python 里判重大差异。对：判定落数据库触发器，应用层只送值——这样绕过应用的直接 SQL 写入也拦得住。
:::


## 判据族 WMX-A ~ WMX-H（本页 8 条）

本页判据族 `WMX-A` ~ `WMX-H`，共 8 条。定义表如下。


| 编号 | 约定是什么 | 定错了会怎样 | 怎么验证没被破坏 |
| --- | --- | --- | --- |
| `WMX-A` | 九表三触发器落库 | 只有 DDL 片段 | 9 表 + 3 触发器完整可执行 |
| `WMX-B` | 十条正向断言全 PASS | 打印 PASS 不看 EXIT | 10 条 C 断言 + sys.exit(0)，EXIT=0 |
| `WMX-C` | 反向探针证伪机制 | 删数据而非删机制 | N1 删触发器后 14% 差异漏标 |
| `WMX-D` | executescript 执行含触发器的 DDL | split(';') 切断 END; | executescript 一次执行 |
| `WMX-E` | SUM 空集坑显式处理 | NULL>0 不成立 | COALESCE 处理并写进正文 |
| `WMX-F` | 拒收禁处置触发器实测 | 只写不测 | C7 实测 RAISE ABORT |
| `WMX-G` | 联单编号唯一实测 | 只声明 PK | C10 实测重复编号被拒 |
| `WMX-H` | 重量正数约束实测 | 只声明 CHECK | C9 实测 -1 被拒 |


## 六、验证方式

读者复跑（在自己的工程里）：

```shell
python3 your_practice.py; echo "EXIT=$?"
# 预期：10 条 C 断言 PASS + 1 条 N1 反向探针 PASS，最后 ALL PASS，EXIT=0
```

## 参考资料

- [SQLite 触发器文档](https://www.sqlite.org/lang_createtrigger.html)
- [《危险废物转移管理办法》](https://www.mee.gov.cn/xxgk2018/xxgk/xxgk02/202112/t20211203_962985.html)
