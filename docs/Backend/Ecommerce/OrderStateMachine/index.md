# 订单状态机

订单是电商的交易主键，而订单状态是所有下游动作（发货、结算、开票、退款）的触发依据。**订单最怕的不是状态多，而是「谁都能改」**——一个没有约束的 `status` 字段，会在半年内长满各种绕过流程的快捷更新。本页把订单的合法流转写成显式的边，并给出可直接落地的实现。

![订单状态机：正向流转与逆向补偿](../assets/order-state.svg)

## 一句话定位

**状态机的作用不是记录状态，而是拒绝非法的状态变更。** 它的价值体现在「不能做什么」上：不能跳过支付直接发货、不能对已完成订单再退款、不能用两个并发请求把订单推进两步。

## 状态定义

订单状态分**正向**与**逆向**两组，两者不要混在一个枚举里当作「并列状态」。

| 分组 | 状态 | 含义 | 终态 |
| --- | --- | --- | --- |
| 正向 | `PENDING_PAY` | 待支付（库存已预占） | 否 |
| 正向 | `PAID` | 已支付，等待履约 | 否 |
| 正向 | `TO_SHIP` | 待发货（拣货中） | 否 |
| 正向 | `SHIPPED` | 已发货（在途） | 否 |
| 正向 | `COMPLETED` | 已完成（确认收货） | ✅ 是 |
| 逆向 | `CANCELLED` | 已取消（未支付取消或风控取消） | ✅ 是 |
| 逆向 | `REFUNDING` | 退款中 | 否 |
| 逆向 | `REFUNDED` | 已退款 | ✅ 是 |

::: tip 为什么正向与逆向要分开看
正向流转是「推进交易」，逆向流转是「撤销交易」，两者触发的下游动作完全不同（正向发消息给仓储、逆向发消息给财务与库存）。把它们并列成一个平铺的状态列表，等于把两套流程混在一起写 `if`。
:::

## 合法迁移：把边写出来

这张表就是状态机的定义，**代码只是它的执行者**。建议把它同时存成「文档 + 代码常量 + 测试用例」三份（第三份是前两份不会漂移的保证）。

| 当前状态 | 事件 | 目标状态 | 触发方 | 副作用 |
| --- | --- | --- | --- | --- |
| `PENDING_PAY` | 支付成功 | `PAID` | 支付回调 | 库存预占转实扣、发履约消息 |
| `PENDING_PAY` | 超时未付 | `CANCELLED` | 定时任务 | 释放预占库存、退还优惠券 |
| `PENDING_PAY` | 用户取消 | `CANCELLED` | 用户 | 同上 |
| `PAID` | 开始拣货 | `TO_SHIP` | 仓储系统 | 生成出库单 |
| `PAID` / `TO_SHIP` | 用户申请退款 | `REFUNDING` | 用户 | 冻结后续履约 |
| `TO_SHIP` | 出库发货 | `SHIPPED` | 仓储系统 | 写物流单号、通知用户 |
| `SHIPPED` | 确认收货 | `COMPLETED` | 用户 / 定时任务 | 触发结算与评价 |
| `SHIPPED` | 拒收/退货 | `REFUNDING` | 用户 | 库存回补待定 |
| `REFUNDING` | 退款成功 | `REFUNDED` | 财务 | 库存按可再售性回补 |

::: danger 未定义的迁移必须报错，不能默认放过
最常见的坏味道是 `update t_order set status = ? where order_no = ?` 这样的裸更新。它绕过了所有约束，让「已完成订单被改成已发货」这类事故成为可能。**所有状态变更必须走同一个入口**，由它校验 `(当前状态, 事件) → 目标状态` 是否在表内。
:::

## 表结构

```sql [order-schema.sql]
CREATE TABLE t_order (
  order_no     VARCHAR(32)   NOT NULL COMMENT '对外业务单号',
  user_id      BIGINT        NOT NULL,
  status       VARCHAR(20)   NOT NULL COMMENT '订单状态，存字符串便于排查',
  goods_amount DECIMAL(10,2) NOT NULL COMMENT '商品总额',
  discount_amount DECIMAL(10,2) NOT NULL DEFAULT 0 COMMENT '优惠总额',
  freight_amount  DECIMAL(10,2) NOT NULL DEFAULT 0 COMMENT '运费',
  pay_amount   DECIMAL(10,2) NOT NULL COMMENT '应付金额',
  address_snap JSON          NOT NULL COMMENT '收货地址快照',
  version      INT           NOT NULL DEFAULT 0 COMMENT '乐观锁版本',
  expire_time  DATETIME      NOT NULL COMMENT '支付截止时间',
  create_time  DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  update_time  DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (order_no),
  KEY idx_user_status (user_id, status, create_time DESC),
  KEY idx_pending_expire (status, expire_time)   -- 支撑「扫描超时未支付」的定时任务
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT = '订单主表';

-- 状态流转审计：谁、何时、为什么
CREATE TABLE t_order_status_log (
  id          BIGINT      NOT NULL AUTO_INCREMENT,
  order_no    VARCHAR(32) NOT NULL,
  from_status VARCHAR(20) NULL COMMENT '首次流转为 NULL',
  to_status   VARCHAR(20) NOT NULL,
  event       VARCHAR(32) NOT NULL COMMENT '触发事件',
  operator    VARCHAR(64) NOT NULL COMMENT 'user:1001 / system:expire-job / channel:alipay',
  remark      VARCHAR(255) NULL,
  create_time DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_order (order_no, id)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT = '订单状态流转日志';
```

::: warning `idx_pending_expire` 不是可选的
「扫描超时未支付订单并取消」的定时任务会高频执行（例如每分钟一次），没有这个索引就会全表扫描。数据量到百万级时，它会把数据库 CPU 直接吃掉。
:::

## 实现：一张迁移表 + 一个入口

```java [OrderStateMachine.java]
@Getter
@RequiredArgsConstructor
public enum OrderStatus {
    PENDING_PAY("待支付"),
    PAID("已支付"),
    TO_SHIP("待发货"),
    SHIPPED("已发货"),
    COMPLETED("已完成"),
    CANCELLED("已取消"),
    REFUNDING("退款中"),
    REFUNDED("已退款");

    private final String label;
}

/** 合法迁移表：(from, event) -> to。它是状态机的唯一真值来源。 */
public final class OrderTransitions {

    private static final Map<String, OrderStatus> EDGES = Map.ofEntries(
        Map.entry(key(OrderStatus.PENDING_PAY, Event.PAY_SUCCESS), OrderStatus.PAID),
        Map.entry(key(OrderStatus.PENDING_PAY, Event.TIMEOUT),     OrderStatus.CANCELLED),
        Map.entry(key(OrderStatus.PENDING_PAY, Event.USER_CANCEL), OrderStatus.CANCELLED),
        Map.entry(key(OrderStatus.PAID,        Event.START_PICK),  OrderStatus.TO_SHIP),
        Map.entry(key(OrderStatus.PAID,        Event.APPLY_REFUND), OrderStatus.REFUNDING),
        Map.entry(key(OrderStatus.TO_SHIP,     Event.SHIP),        OrderStatus.SHIPPED),
        Map.entry(key(OrderStatus.TO_SHIP,     Event.APPLY_REFUND), OrderStatus.REFUNDING),
        Map.entry(key(OrderStatus.SHIPPED,     Event.CONFIRM),     OrderStatus.COMPLETED),
        Map.entry(key(OrderStatus.SHIPPED,     Event.REJECT),      OrderStatus.REFUNDING),
        Map.entry(key(OrderStatus.REFUNDING,   Event.REFUND_OK),   OrderStatus.REFUNDED)
    );

    private static String key(OrderStatus from, Event event) {
        return from.name() + ':' + event.name();
    }

    public static OrderStatus next(OrderStatus from, Event event) {
        OrderStatus to = EDGES.get(key(from, event));
        if (to == null) {
            // 未定义的迁移一律拒绝：这是状态机的核心价值
            throw new BizException(ErrorCode.ORDER_STATUS_ILLEGAL,
                    "订单状态不允许该操作：" + from.getLabel() + " + " + event.name());
        }
        return to;
    }
}
```

```java [OrderStatusService.java]
/**
 * 唯一的订单状态变更入口。
 * 并发安全靠「带当前状态的条件更新」保证：影响行数为 0 说明状态已被别人改过。
 */
@Transactional(rollbackFor = Exception.class)
public void transit(String orderNo, Event event, String operator, String remark) {
    Order order = orderMapper.selectById(orderNo);
    if (order == null) {
        throw new BizException(ErrorCode.ORDER_NOT_FOUND);
    }
    OrderStatus from = order.getStatus();
    OrderStatus to = OrderTransitions.next(from, event);

    int affected = orderMapper.compareAndSetStatus(orderNo, from, to, order.getVersion());
    if (affected == 0) {
        // 乐观锁冲突或状态已变：让调用方重试，绝不静默成功
        throw new BizException(ErrorCode.CONCURRENT_MODIFY);
    }

    // 审计留痕：与状态变更同事务，保证「状态与日志」不会脱节
    statusLogMapper.insert(OrderStatusLog.of(orderNo, from, to, event, operator, remark));

    // 事务提交后再做外部副作用（发消息、调渠道）
    afterCommitPublisher.publish(new OrderStatusChangedEvent(orderNo, from, to, event));
}
```

```xml [OrderMapper.xml]
<!-- 带当前状态的条件更新：把状态校验交给数据库原子完成 -->
<update id="compareAndSetStatus">
  UPDATE t_order
     SET status = #{to}, version = version + 1
   WHERE order_no = #{orderNo}
     AND status = #{from}
     AND version = #{version}
</update>

<!-- 宽容版本号的做法：只校验状态，靠行锁串行化 -->
<update id="compareAndSetStatusLoose">
  UPDATE t_order
     SET status = #{to}, version = version + 1
   WHERE order_no = #{orderNo}
     AND status = #{from}
</update>
```

::: tip 两种条件更新怎么选
- **带 `version`**：更严格，但要求调用方先读到正确版本号。适合「读—判断—写」之间有业务逻辑的场景。
- **只校验 `status`**：更简单，`UPDATE` 自身的行锁保证同一订单串行。适合纯状态推进（如回调改状态）。

两者都优于「先 `SELECT` 判断再无条件 `UPDATE`」——后者在并发下必然出现两次都成功的错觉。
:::

## 幂等：同一事件到达两次

支付回调、MQ 消息、定时任务都可能重复触发同一事件。三种加固手段按成本递增：

| 手段 | 做法 | 适用 |
| --- | --- | --- |
| 条件更新 | `WHERE status = 期望的前置状态` | 状态推进类，天然幂等 |
| 唯一键 | 如 `t_order_status_log` 上 `(order_no, to_status, event)` 唯一 | 只允许发生一次的业务事件 |
| 事件表 | 单独的水平去重表，记录已处理的事件 ID | 事件带唯一 ID（如渠道流水号） |

```sql [idempotent.sql]
-- 给「同一订单同一事件只能成功一次」加物理保证
ALTER TABLE t_order_status_log
  ADD UNIQUE KEY uk_order_event (order_no, event, to_status);
-- 注意：如果同一事件在同一订单上合法地会发生多次（如多次部分退款），
-- 就不能这样加，而应改用「事件 ID 去重表」。约束要按业务语义定，不要照抄。
```

### 状态历史：日志表够用，还是该事件溯源

上面的 `t_order_status_log` 是**旁证**：状态在 `t_order` 里，日志只是记录「谁在什么时候改的」。另一种做法是反过来——**只存状态变化，当前状态由它折叠出来**：

| | 状态表 + 日志表（本页） | 事件流（[事件溯源](../../EventSourcing/index.md)） |
| --- | --- | --- |
| 真相在哪 | `t_order.status` | 事件表 |
| 读当前状态 | 查一行 | 折叠（或读投影/快照） |
| 回答「当时为什么」 | 日志里的备注字段，常常没写 | 事件载荷里就是原因 |
| 加一个新视图 | 改表 / 加宽表 | 加一个投影，不动主链路 |
| 成本 | 低 | 每类查询都要一个投影 |

判据：**只有「审计、纠纷、对账必须能回到任意时刻」的订单才值得事件溯源**；普通的商品订单，状态表 + 状态日志 + 唯一约束已经够，不必为了「先进」把订单改成事件流。

## 定时任务：两个必须有的兜底

| 任务 | 频率 | 做什么 | 幂等保证 |
| --- | --- | --- | --- |
| 超时未支付取消 | 每 1 分钟 | 扫描 `status = PENDING_PAY AND expire_time < now()` 的订单，逐个走 `TIMEOUT` 迁移 | 条件更新 + MQ 消费幂等 |
| 自动确认收货 | 每小时 | 扫描 `status = SHIPPED AND ship_time < now() - 15 天` | 条件更新 |

```sql [expire-job.sql]
-- 分批扫描，避免一次拉出几十万行
SELECT order_no
FROM t_order
WHERE status = 'PENDING_PAY'
  AND expire_time < NOW()
ORDER BY expire_time
LIMIT 200;
-- 取出后逐单调用 OrderStatusService.transit(orderNo, TIMEOUT, "system:expire-job", null)
-- 不要用「一条 UPDATE 批量改状态」：那样会绕过状态机与审计日志
```

::: danger 定时任务的三个陷阱
1. **批量 `UPDATE` 绕过状态机**。省了循环，但丢掉了审计日志与库存释放。库存不会自己回来。
2. **多实例重复执行**。定时任务必须做分布式互斥（如基于 Redis 的 `SET NX PX` 或数据库行锁），否则两个实例同时跑同一个批次。**即便重复执行，也要靠条件更新让它无害**——互斥只是优化，幂等才是保险。
3. **取消订单只改状态、不释放库存**。取消是一个「业务动作」，包含多步副作用（释放库存、退券、退积分）。状态变更与副作用必须成对，缺一不可。
:::

## 拆单与合单

| 场景 | 做法 | 注意 |
| --- | --- | --- |
| 一个订单含多个商家商品 | 按商家拆成多个子订单 | 子订单各自履约，主订单仅作汇总展示 |
| 同一商家但仓库不同 | 按仓库拆成出库单（不一定拆订单） | 拆订单会放大退款复杂度，优先只拆出库单 |
| 合单支付 | 多订单一次支付，共用一个支付单 | 支付回调要能按支付单解开到多个订单 |

**拆单的取舍原则**：**拆得越晚越好**。订单是交易凭证，拆分会让退款、对账、客服查询复杂度成倍上升。能在出库单层面表达的分组，就不要上升到订单层面。

## 易错点与最佳实践

::: danger 六个反复出现的坑
1. **裸更新 `status`**。绕过状态机后，非法流转会在生产数据里出现，且无法追溯是谁改的。
2. **状态用 `int` 且没有注释**。`status = 3` 到底是待发货还是已发货，半年后没人记得。**用字符串枚举**（可读性远比省几字节重要）。
3. **状态变更与副作用不在同一事务，也没有补偿**。状态改了、库存没释放，两边永久不一致。
4. **外部调用放在事务里**。调用仓储系统超时会把数据库连接占住，故障扩散。
5. **取消订单不退还优惠券**。用户会立刻投诉。取消是一个**打包动作**，所有与订单绑定的资源都要归还。
6. **对终态订单不做校验**。已取消订单又被回调改成已支付，是最典型的双向状态混流事故。
:::

::: tip 状态机的最小测试集
不需要穷举所有组合，只要覆盖三类：**① 每条合法边各一条成功用例；② 每条边的「前置状态不满足」各一条拒绝用例；③ 每个终态的「再收任何事件」各一条拒绝用例。** 第 ③ 类最容易漏，而它恰好是事故高发区。
:::

## 验证方式

1. 对每个合法迁移各调一次，确认状态正确推进且 `t_order_status_log` 各留一条记录。
2. 对 `COMPLETED` 订单再触发 `PAY_SUCCESS`，确认返回明确错误码，且状态不变、无新日志。
3. 并发对同一订单触发两次 `PAY_SUCCESS`，确认**只有一次成功**（另一次拿到并发修改错误或幂等返回），库存只实扣一次。
4. 造一笔 `expire_time` 已过的待支付订单，等待定时任务，确认订单转 `CANCELLED` **且预占库存已释放**（查 `t_stock_log` 有 `RELEASE` 记录）。
5. 检查 `EXPLAIN`：超时扫描任务走 `idx_pending_expire`，不出现全表扫描。

| 检查项 | 期望 | 实测 | 结论 |
| --- | --- | --- | --- |
| 合法迁移 | 状态正确 + 日志各一条 | 待填写 | ⏳ |
| 终态收事件 | 明确拒绝、状态不变 | 待填写 | ⏳ |
| 并发同事件 | 只成功一次 | 待填写 | ⏳ |
| 超时取消 | 状态 + 库存释放成对 | 待填写 | ⏳ |
| 超时扫描计划 | 走 `idx_pending_expire` | 待填写 | ⏳ |

## 与账务专题的分工

订单状态与账务状态**长得像，规则却相反**：订单状态可以回退（已支付 → 已退款）、可以被人工纠正、可以因为风控而改写；账务分录**只增不改不删**，错了只能追加一组反向分录。

| 维度 | 订单状态（本页） | 账务分录（[账务与清结算](../../Ledger/index.md)） |
| --- | --- | --- |
| 可变性 | 状态可以迁移，甚至回退 | 只增不改不删，纠错靠冲正 |
| 幂等载体 | 事件去重表 + 迁移表唯一键 | 分录组唯一键 + 业务单号 |
| 事实含义 | 「这笔业务现在处于哪个阶段」 | 「这笔钱在账户之间怎么移动」 |
| 能否手工修 | 可以（留痕），是业务需要 | **不可以**，只能用新分录表达 |
| 谁先谁后 | 支付回调推进支付单 → 订单状态 | 订单状态推进成功后，才记对应的账务分录 |

::: danger 一个必须写死的顺序约束
**先推进订单状态，再记账；两者不能颠倒，也不能在同一个不可回滚的流程里各写一半。** 常见错误是「先记账再改状态」——一旦改状态失败，账已经记了，用户没拿到权益却扣了钱。正确做法是：状态推进与记账放进**同一个本地事务**（同库时），或由状态推进成功后的**幂等事件**触发记账（跨库时，见 [分布式事务](../../Microservices/DistributedTransaction/index.md)）。
:::

## 相关页面

- 上一页：[购物车与价格计算](../Cart/index.md)
- 下一页：[库存模型与超卖防护](../Inventory/index.md)
- 状态推进的触发源：[支付、幂等与对账](../Payment/index.md)
- 状态机与通用设计模式：[设计模式 · 行为型](../../DesignPatterns/Behavioral/index.md)
- 状态机与工作流引擎的边界：[工作流与规则引擎](../../WorkflowEngine/index.md)：本页讲**订单状态怎么用一张迁移表写死**（业务状态、少量且稳定、由业务动作改变）；那边讲**审批流转怎么建模**（流程状态、多参与人、可等待可超时）。判据：**状态机管「订单处于哪个阶段」，工作流管「这一步该谁办」**——订单一旦需要「三个人依次审批且随时可退回」，就该把审批部分交给引擎，而订单状态仍然留在本页的迁移表里

## 与「幂等与状态机工程」专题的分工（第 152 天补充）

本页回答的是「**订单这个域有哪十几个状态、每个事件把订单推到哪**」，属于业务建模；[幂等与状态机工程](../../IdempotencyStateMachine/StateMachine/index.md) 回答的是「**状态机这个工具怎么落库、怎么保证非法迁移插不进去**」，属于工程实现。前者给你状态清单，后者给你迁移表 DDL、守卫与条件更新。

| 本页已经写死的 | 专题补上的 |
| --- | --- |
| 订单状态清单与事件清单 | `order_transition(from_state, event)` 作主键，禁止一态两出边 |
| 事件去重（同事件只处理一次） | 「目标状态已达成」应返回 200 而不是 409 的判据 |
| 状态与副作用的对应关系 | 副作用与迁移同事务写 outbox，失败一起回滚 |
| 状态不可回退的业务规则 | 用 `where state = ?` 的单语句 CAS 让「回退」在库里不可能发生 |

**结论**：本页的状态图是「设计输入」，专题的迁移表是「执行机构」。**只画图不落表，状态机就只是一张图**。

::: danger 本页特有的一个坑
订单域最常见的错是把「重复事件」一律当冲突报 409。用户点了两次「支付」、渠道重发了回调、前端重试了一次请求——这些都该返回 200 并给出当前状态。**判断依据是「订单是否已经处于或越过目标状态」，而不是「这次迁移是否真的执行了」。**
:::

## 与「实时风控决策」的分工（第 204 天补充）

状态机回答「这单现在能不能变成那个状态」，风控回答「这单该不该被创建/放行」。两者最容易混的地方是「**取消**」：

| 场景 | 归谁 | 判据 |
| --- | --- | --- |
| 支付成功后取消 → 必须退款 | 状态机（迁移合法性）+ [账务](../../Ledger/index.md)（冲正） | 状态图里有这条边，且账上有对应分录 |
| 风控拒绝导致「未支付即关闭」 | **风控**先给动作，状态机执行 `PENDING → CLOSED` | 关闭原因字段写 `RISK_REJECT`，不能与「超时关闭」混用 |
| 风控事后追回（已发货才发现欺诈） | 状态机没有这条边 → **不要硬加** | 走售后/逆向流程，不是订单状态迁移 |
| 重复的风控回调 | [幂等与状态机](../../IdempotencyStateMachine/index.md) | 按 `decision_id` 幂等，不是按订单状态判 |

两条纪律：

1. **关闭原因必须区分 `RISK_REJECT` / `TIMEOUT` / `USER_CANCEL`**。三者在报表里长得一样（都是 CLOSED），但一个是风控指标、一个是超时指标、一个是用户行为——混在一起，风控的拦截率就再也算不准了（见[度量与误杀治理](../../RiskDecision/Metrics/index.md)）。
2. **风控的「REVIEW」不要在订单状态里体现**。订单停在 `PENDING` 等人工，是**业务上正常的状态**；把 `REVIEW` 加进订单状态机会让状态图多出一条只有风控懂的边，后续所有状态迁移都要为它写特例。

## 与「营销计价与优惠分摊」的分工（第 205 天补充）

本页第 268 行那条「取消订单不退还优惠券，用户会立刻投诉」讲的是**要不要还**；**还多少、还几次、什么情况下不还**在计价专题：

| 问题 | 看哪里 |
| --- | --- |
| 取消属于哪个迁移、要归还哪些资源 | **本页**（`PENDING_PAY → CANCELLED` 的打包动作） |
| 券退回成什么状态、有效期要不要延长 | [券库存与核销 · 退券三种策略](../../PricingPromotion/CouponStock/index.md) |
| 部分退款时优惠怎么冲回 | [优惠分摊 · 逆向退款](../../PricingPromotion/Allocation/index.md)（必须读原分摊，不能重算） |

::: warning 本页视角特有的一个坑
本页把「退还优惠券」写成取消时的无条件动作，但**部分退款不能退券**：券已经按分摊用掉了其中一部分，退券等于用户既拿回钱又拿回券。判据是「全额退款 + 券未被部分消耗」两个条件同时成立。另外 `used = used - 1` 必须带 `AND used > 0`，否则并发退券会把计数打成负数——负数比超发更难查，因为所有「已用 < 总数」的判断都会通过。
:::

## 与「客服工单与 SLA 履约工程」的分工（第 209 天补充）

订单状态机与工单状态机长得很像（都有「进行中 / 待处理 / 已完成 / 已关闭」），但两者的**驱动源**不同：订单状态由**业务事实**驱动（付款成功、发货出库、签收完成），工单状态由**人的动作**驱动（认领、回复、挂起、解决）。前者错了会算错钱，后者错了会算错时间——而时间错了，客户立刻能感觉到。

具体分工：本页管**订单的合法流转与守卫**（唯一终态、迁移表、版本号）；[客服工单与 SLA 履约工程 · 工单模型](../../SupportTicket/TicketModel/index.md)管**工单的状态与它背后的两个时钟**，以及「状态 ≠ 处境」这个区别——`RESOLVED` 必须有解决类型，`OPEN` 必须有负责人与首个公开回复。

一个针对本页的坑：**用订单的「已关闭」语义定义工单的「已关闭」**。订单关闭是终态，不可逆；工单关闭之后还有**重开窗口**（客户回来说「还是不行」）。若把工单关闭实现成终态，客户只能新建一张单，于是「重开率」永远是 0，而问题数量一点没少。工单必须有 `reopened_count` 与 `resolution_type`，并允许在窗口内从 `CLOSED` 回到 `OPEN`。

## 与「履约交付与承运商集成工程」的分工（第 210 天补充）

本页管的是**订单自己的状态怎么迁移**；履约交付与承运商集成工程（页面待补）管的是**「发货」这个动作怎么落到承运商手里**。两者的边界：

| 问题 | 归本页 | 归履约交付专题 |
| --- | --- | --- |
| 什么时候允许进 `SHIPPED` | 状态机守卫与迁移表 | 守卫要看哪个字段（见下） |
| 一单拆成几个包裹 | 只记「拆了」这个事实 | 拆包决策、子母件与独立计费重 |
| 运单号存在哪 | 订单只存主运单号 | 子单号、面单状态、作废与重取 |
| 客户看到的「已发货」 | 订单状态文案 | 三个事实（面单/交接/签收）与口径 |

::: danger 本页特有的一个坑
**把 `SHIPPED` 的守卫绑在「取号成功」上**：`label_created_at is not null` 就允许迁移到 `SHIPPED`。这样做的后果不是状态错了，而是**订单状态替承运商撒谎**——包裹可能还在仓里（本机 10,000 单里这类占 **5.82%**）。正确写法是把守卫绑到**揽收事件**：`handed_over_at is not null`，并让 `label_created_at` 只驱动「待揽收」这个中间态。
:::

## 与「会员积分与储值账户工程」的分工（第 211 天补充）

| 这一页讲的 | 专题里讲的 |
| --- | --- |
| 订单状态怎么迁移、副作用挂在哪些迁移上 | 副作用里的「积分/储值」这两笔账怎么记才对 |
| 取消/退款是状态迁移 | 退款时积分按**累计目标**回退、储值**退原卡** |
| 状态机的守卫条件 | 批次过期后的回退走 `ADJUST` 例外流水 |

**这一页特有的一个坑**：把「退还积分」写成取消迁移上的一个 `add`，而不是「回填原批次」。取消两次（取消 → 恢复 → 再取消）时，第二次会再 `add` 一次，客户白得一份积分。正确做法是回退动作以 `refund:{order_id}:{refund_no}` 为幂等键，且回退量按「累计目标减已回退」计算，见[抵扣与结算](../../LoyaltyProgram/RedeemSettle/index.md)。

## 与「收入确认与递延收入工程」的分工（第 226 天补充）

| 本页 | 那一册 |
| --- | --- |
| 订单状态怎么迁移、哪些迁移非法 | 状态迁移里**哪一个**代表控制权转移 |
| 发货、签收、完成、退款的状态定义 | 时点五指标与「视为验收」规则 |
| 状态机保证「不会漏、不会重」 | 收入保证「不早、不晚、不多、不少」 |
| 退款走状态回退 | 退款走「冲减负债」还是「冲减收入」 |

::: warning 这一页特有的一个坑：把 `SHIPPED` 当控制权转移
状态机里 `SHIPPED` 是第一个「货出去了」的状态，最容易被拿来做确认触发点。但货在途、客户未签收、退货期未过时，控制权可能还在你这边；此时确认收入，等于把「在途损失」和「退货」都留到下一期。

判据：`control_transfer_at` 不能直接等于 `shipped_at`，两者必须分列，并允许不等。抽 10 单，凡是不等的都要能在证据里说清「取的是签收还是验收」。详见[收入确认 · 时段与时点](../../RevenueRecognition/Timing/index.md)。
:::

## 与「仓储作业与波次拣选工程」的分工（第 228 天补充）

| 维度 | 本页（订单状态机） | [复核、打包与交接](../../WarehouseOps/Packing/index.md) |
| --- | --- | --- |
| 管什么 | 订单能迁移到哪个状态 | 包裹装了什么、交给谁、签收几件 |
| 粒度 | 订单（1 单 1 状态） | 包裹（1 单 N 包，N 包 M 单） |
| 推进依据 | 领域事件 | 交接单签收数 |

::: danger 这一页特有的一个坑
「包裹发出」就推 `SHIPPED`：一单多包时，第一个包发出就推状态，剩下两个包还在仓里，
客户看到「已发货」却只收到一箱。正确做法是**按最慢的包裹推进**——全部包裹
`HANDED_OVER` 才允许迁移，部分交接最多推到「部分发货」。
:::

## 与「客户身份归并与主数据」的分工（第 235 天补充）

订单状态机管「这一单走到哪了」，归并管「这一单是谁的」：

| 你关心的问题 | 该读哪一册 | 为什么不是本册 |
| --- | --- | --- |
| 待支付能不能直接跳到已发货 | 本页 | 判**状态迁移合法性** |
| 下单的人和历史订单能不能对上 | [客户身份归并与主数据](../../CustomerIdentity/Overview/index.md) | 判**订单归属** |
| 合并后旧订单查不到怎么办 | [合并与别名](../../CustomerIdentity/MergeAlias/index.md) | 判**引用改挂与别名转发** |

::: danger 一页一坑：退款按旧 `customer_id` 找不到订单
客户合并后，`order_head.customer_id` 还是旧值，而退款流程从会话里拿到的是新 ID。查询 `WHERE customer_id = 新ID` 查不到历史订单，于是「这笔订单不存在」——但钱确实收过。

两条修法都要有：合并时改挂 `order_head.customer_id`（写 `merge_ref_move` 以便拆分），以及查询侧用别名兜底。只做前者，漏掉的表会继续出问题；只做后者，索引会退化成两次查询。
:::

## 与本专题的分工（门店零售与 POS，第 243 天补充）

线上订单和线下小票都叫「单据」，但两者**状态的完整性要求不同**：线上订单的状态由服务端独占写，线下小票的状态要与离线终端、钱箱、渠道三方同时成立。

| 维度 | 本页（线上订单） | [门店零售与 POS](../../RetailPOS/Overview/index.md) |
| --- | --- | --- |
| 状态机 | 待支付 → 已支付 → 已发货 → 完成 | `HELD` / `PICKED` / `PAID` / `VOID`，挂单是**占票号**的状态 |
| 终态 | 已支付后仍可退款（生成退款单） | `VOID` 与 `PAID` 都不可回退，回退只能生成新单 |
| 谁在写 | 只有服务端 | 终端本地写，联网后补传（见[离线补传](../../RetailPOS/OfflineSync/index.md)） |
| 与库存 | 下单即预占 | 挂单**不预占**（顾客可能一去不回） |
| 与钱 | 支付回调驱动 | 支付、找零、凑整三者同时成立才算付清 |

一处该页特有的坑：**「已支付」不能当终态**。线上订单付完款就进入履约，而线下小票付完款仍是「可退可换」的对象——把 `PAID` 当终态、拒绝再写任何字段，退货时就只能整单作废，部分退（退 3 件中的 1 件）无处落脚。正确做法是让小票的**行**成为可退额度的载体，而不是让票的状态承担退货语义。

## 与「预约与资源档期工程」专题的分工（第 245 天补充）

| 隔壁那一册 | 它回答什么 | 本页不重复讲 |
| --- | --- | --- |
| [预约与资源档期工程](../../AppointmentBooking/Hold/index.md) | 预约六态五边，以及**没有请求触发的那条边** | 订单的通用生命周期 |
| 本页 | 订单从下单到完成的通用迁移与补偿 | 占位到期、核销、爽约 |
| [幂等状态机](../../IdempotencyStateMachine/Overview/index.md) | 迁移白名单的通用写法 | 六态的取值与语义 |
| [支付与回调](../../Ecommerce/Payment/index.md) | 支付结果怎么回来 | 支付晚到时的退款分支 |

一句话结论：**订单的每一条边都由某个请求推进，预约有一条边由时间推进**。`HOLD → EXPIRED` 没有调用方、没有返回值、没有失败重试，它只靠定时任务——这就是它必须被单独设计的原因。

::: danger 本页没讲的一个坑
状态机写成「列出所有非法迁移」（`WHEN OLD='X' AND NEW='Y'` 则拒绝）时，新增一个状态就默认放行。正确写法是**列出所有合法迁移，其余一律拒绝**（`WHEN NOT (合法集合) THEN RAISE`）——默认值必须是否定。
:::

## 与「配置、定价与报价工程」专题的分工（第 251 天补充）

| 关注点 | 本册（订单状态机） | CPQ 专题 |
| --- | --- | --- |
| 状态归属 | 订单自己的生命周期 | 报价的六态（`DRAFT`~`VOID`） |
| 钱从哪来 | 下单时的应付金额 | 转单时的**锁价额** |
| 行结构 | 一行一个可发货单位 | 一行可能是捆绑包（转单时拆行） |
| 失败形态 | 状态迁移非法 | 转单后金额被重算 |

两个状态机不能互相回写：报价的 `ORDERED` 只表示「已转单」，不表示订单已发货；订单的 `SHIPPED` 也不该回写报价状态。

::: warning 部分转单会把报价状态搞错
一张报价分三批发货时，第一批就把报价置为 `ORDERED`，后两批再转会被「已转单」挡住；更糟的是被放行，于是同一报价转出两张订单，`order_link.quote_id` 主键在第二批才冲突。正确做法是 `order_link` 主键带 `batch_no`，报价侧维护 `converted_qty / total_qty`，全部转完才置 `ORDERED`。
:::

## 与「电信计费与话单批价工程」专题的分工（第 292 天补充）

| 维度 | 本页 | 电信计费专题 |
| --- | --- | --- |
| 管什么 | 订单状态怎么推、回调怎么幂等 | 话单与补扣的幂等键 `(switch_id, seq_no)` 与 `(switch_id, seq_no, kind)` |
| 边界 | 订单状态迁移 | 余额流水与重投（见 [在线计费](../../TelecomBilling/OnlineCharging/index.md)） |

**一页一坑**：回调要幂等，补扣与重投同样要。本机补扣重投 16,642 次（2.32%），没有唯一键就虚增 4,052.60 元——「重投一次」在状态机里是重放，在余额账上是真扣钱。

## 参考资料

- [Martin Fowler · State Machine](https://martinfowler.com/bliki/StateMachine.html)
- [MySQL 8.4 · InnoDB 行锁与 `UPDATE` 语义](https://dev.mysql.com/doc/refman/8.4/en/innodb-locking.html)
- [Alibaba Java 开发手册 · 状态与枚举规约](https://github.com/alibaba/p3c)
