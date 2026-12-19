# 在线学习与考核 · 项目总览（周期 9）

从 0 到 1 建一个**在线学习与考核平台**：能选课、能学、能考、能判分、能发证，而且**每一份「学过了」的证据都能被机器判出来、被人复核**。周期 9（第 251-280 天），每天一个构建步骤，每步都留一个能在本机跑出来的验证动作。

![四周里程碑：每周一个能跑出来的验收](assets/lh-roadmap.svg)

::: tip 一句话定位
这个项目不追求「课程多、题型多」，追求**一条学习链上的六个接缝都能被单独验证**：报名会不会重复、进度会不会倒退、题目改了旧卷怎么判、交卷会不会重复计分、证书能不能伪造、成绩能不能复核。
:::

## 一、为什么做这个项目

前八个周期做的是**交易与协作**：下单、履约、开放接口。它们的正确性判据是「钱对不对」「数据一致不一致」。

学习平台不一样：它的产物是**一个人的能力凭证**。凭证错了不会立刻报错，只会在某个需要它的时刻（晋升、执业、年检）变成一次争议。

| 维度 | 交易系统 | 学习平台 |
| --- | --- | --- |
| 核心产物 | 订单、账单 | 进度、成绩、证书 |
| 错的形态 | 金额不平、状态非法 | **分数算错了但看起来合理** |
| 谁会发现 | 对账 | 学员申诉、抽查复核 |
| 可逆性 | 退款、红冲 | 证书撤销、成绩更正（都留痕） |
| 主要风险 | 超卖、重复扣款 | 替考、重复计分、题库泄题 |

## 二、四个模块与十二张表

| 模块 | 核心表 | 一句话职责 |
| 内容 | `course` / `section` / `lesson` | 这门课由哪些章节构成，哪几节是必修 |
| 做题 | `question` / `question_option` / `exam` | 题目长什么样、正确答案是什么、一场考试怎么配 |
| 学与考 | `enrollment` / `progress` / `attempt` / `answer` | 谁报了名、学到哪、考了几次、每题选了什么 |
| 凭证 | `learner` / `certificate` | 这个人是谁、拿到过什么证书 |

![四个模块的单向依赖：下游只能读上游](assets/lh-model.svg)

十二张表共用两个主语：`learner_id` 与 `course_id`。任何一张表里出现「用 `user_id` 代替 `learner_id`」的地方，都是后面「同一个人两个身份」的坑（与[客户身份归并](../../../docs/Backend/CustomerIdentity/index.md)是同一类问题，本项目刻意不引入归并，只保留一个身份源）。

图上那条「只读」的箭头是本项目最容易破的一条边界：**下游读上游的表，永远不写**。`progress` 涨了不等于 `enrollment` 该改状态，`attempt` 交了卷不等于 `certificate` 该发——每一步都只由自己那个模块的写入者推进。领域模型本身（十二张表怎么分组、六条不变量长什么样）放在[第 1 步 · 需求与验收](Requirements/index.md)那一页讲。

## 三、技术选型与理由

| 选择 | 取值 | 理由 |
| 语言 | Python 3.13 + 标准库 `http.server` | 第 1~2 周只需「能跑」，框架差异会掩盖判分逻辑的问题 |
| 存储 | SQLite（开发）/ PostgreSQL 18（联调） | 部分唯一索引、`CHECK`、触发器两边语义一致 |
| 判分 | 交卷时一次算完，落 `answer.score` | 支持「题目改版后旧卷按旧答案判」，见[需求与领域边界](Requirements/index.md) |
| 进度 | 事件 + 快照（`progress` 表） | 回放能复算，快照能直接查 |
| 组卷 | 固定卷 + 随机抽题两种 | 随机卷要能「事后还原当时抽了哪几题」 |
| 证书 | 编号 + 校验位 + 可撤销 | 撤销比签发更重要 |
| 前端 | 服务端渲染四个页面 | 第 4 周才做，先保证接口面完整 |

::: warning 选型里唯一「不主流」的一条
判分不用「交卷后异步算」，而是**交卷时同步算完并落库**。异步判分看起来更好扩展，但它把「分数」变成了一个最终一致的值——学员刷新页面看到两个分数时，你没有任何依据说哪个对。同步判分加上「一次交卷」的硬约束，才让 `attempt.score` 成为一个可信的数。
:::

## 四、四周里程碑与验收

| 周 | 目标 | 验收（必须能跑） |
| 第 1 周（251-257） | 需求拆分、技术选型、架构边界、接口契约、库表设计 | 十二张表 DDL 可执行；六条不变量各有一次「被拦住」的实测；四条契约各有一次「被拒」的实测（第 251 天需求与领域边界 6/6 PASS；第 252 天架构边界与四条契约 4/4 PASS；第 253 天版本基线与三个静默坑可见证） |
| 第 2 周（258-264） | 核心编码 | 报名、进度上报、组卷、交卷四个接口可调通，能跑通一次「报名 → 学完必修 → 定卷 → 交卷判分」（第 256 天报名接口 240 并发零超发；第 257 天进度上报 200 次压成 10 行；第 258 天交卷判分 200 并发只 1 个赢家；第 259 天组卷 5 并发只 1 份卷、含 26.0% 的「seed 不可还原」实测；第 260 天证书签发 5 并发只 1 张有效证、校验位挡掉 96.89% 的伪造编号；第 261 天防作弊两条信号组合后精度 88.46%、误报砍掉 74%；第 262 天第 2 周验收单 12/12 单接口路径、5/5 跨接口负向、200 并发只落 1 张证、七步端到端全绿，单接口覆盖 100.00% 对端到端通过率 89.40%） |
| 第 3 周（265-271） | 联调与测试 | 判分口径与并发交卷的用例矩阵全绿；重复交卷、成绩篡改两类攻击被拦住 |
| 第 4 周（272-280） | 部署与验收 | 一键起（`make up`）；上线验收清单逐条实测；干净目录能从零复现 |
| 第 2 周（258-264） | 核心编码 | 报名、进度上报、完成判定、组卷四个接口可调通，能跑通一次「报名 → 学完必修 → 开考」（第 256 天报名接口 12/12 用例 PASS，含 200 次并发只落 1 行；第 257 天进度上报 5/5 用例 PASS，含「删掉触发器后回退必须成功」这一条反向探针；第 258 天完成判定 7/7 用例 PASS，含两条反向探针，并补上 `attempt.enroll_id`；第 259 天组卷接口 16/16 用例 PASS，同 seed 200 次得到 1 张卷；第 260 天交卷评分 14/14 用例 PASS，三种给分策略的及格率 40.7% / 96.4% / 99.8%，并发交卷只落 1 行） |
| 第 3 周（265-271） | 联调与测试 | 判分口径与并发交卷的用例矩阵全绿；重复交卷、成绩篡改、越权查分、申诉超时四类攻击各有用例；第 3 周以八项门禁收口（`LWA-A~LWA-H` 全绿、`EXIT=0`，单链路 T0→T4 中位 4,271 ms，两处缺口登记后交第 4 周）（第 263 天第 3 周第 3 步：11 个攻击用例，越权查分在不写归属谓词时 199/200 成功、加谓词后 0/200，自增 ID 随机猜 1,000 次命中 78.0%，超窗申诉在截止时间参与判断后插入 0 行；两条残留如实登记——库级改分靠审计链发现、证书重放靠在线校验接口。第 261 天联调第 1 步：200 个报名端到端成功 199（99.5%），三个数量守恒检查点写成 SQL，注入 503 / 重复回调 / 时钟回拨三类失败；第 262 天第 3 周第 2 步：五条链路固化成契约文件，6 个契约用例首轮 2/6 通过、4 条失败各归一类，200 并发 × 2 次交卷 400 请求在 `UNIQUE(attempt_id)` 下只落 200 行、p99 1,035.4 ms） |
| 第 4 周（272-280） | 部署与验收 | 一键起（`make up`）；上线验收清单逐条实测；干净目录能从零复现；四周 48 条判据压成 8 个签字组（第 266 天部署基线 8/8；第 269 天监控接入 8/8；第 270 天上线验收 8/8；第 271 天干净目录复现 8/8；第 272 天总验收单 8/8，16 条证据路径全部可打开；第 273 天补上总表里缺失的第一个对象——**题库泄题**：曝光三字段口径、2 表 1 视图、曝光感知组卷与「上限就是产能」（800×K÷40）的算式，`LH5-EXPO 8 / 8 PASS / EXIT=0`，并实测出「降级信号没进返回体 → 上限在第 60 份卷后失效」这处真缺陷；第 274 天补上第二个从未被验过的对象——**数据误删**：一致快照备份（`VACUUM INTO` 40.5 ms / 2,756,608 B）、RPO 边界（恢复后 120 行消失）、三层对账（哈希 / 表级行数 / 业务不变量）与两条反向探针，`LH5-BACKUP 8 / 8 PASS / EXIT=0`，并量出「只复制主库文件会让副本连表都没有」这一处静默失败） |

## 五、章节索引

| 天 | 步骤 | 章节 | 判据族 | 条数 |
| --- | --- | --- | --- | --- |
| 251 | 第 1 周第 1 步 | [需求与领域边界：八条故事、十二张表、六条不变量](Requirements/index.md) | `LNH-A` ~ `LNH-H` | 8 |
| 252 | 第 1 周第 2 步 | [架构边界与四条契约：把「模块划分」写成能拦住人的东西](Architecture/index.md) | `LNA-A` ~ `LNA-H` | 8 |
| 253 | 第 1 周第 3 步 | [技术选型与版本基线：把「能跑」变成「可复现」](TechBaseline/index.md) | `LNT-A` ~ `LNT-H` | 8 |
| 254 | 第 1 周第 4 步 | [数据库设计：五条查询、九个索引、一次迁移](DatabaseDesign/index.md) | `LNS-A` ~ `LNS-H` | 8 |
| 255 | 第 1 周第 5 步 | [第 1 周验收单：设计交付物的可判定清单](Week1Acceptance/index.md) | `LNV-A` ~ `LNV-H` | 8 |
| 256 | 第 2 周第 1 步 | [报名接口：一次「先查后改」换来 38 个超额名额](Enrollment/index.md) | `LNE-A` ~ `LNE-H` | 8 |
| 257 | 第 2 周第 2 步 | [进度上报：三张表管住「他到底学到哪一节」](Progress/index.md) | `LNU-A` ~ `LNU-H` | 8 |
| 258 | 第 2 周第 3 步 | [交卷与判分：一份答卷只能有一个分数](AttemptScoring/index.md) | `LNM-A` ~ `LNM-H` | 8 |
| 259 | 第 2 周第 4 步 | [组卷与抽题：一份卷子必须能「按原样」重放](PaperDraw/index.md) | `LNW-A` ~ `LNW-H` | 8 |
| 260 | 第 2 周第 5 步 | [证书签发与验真：一张证书要能离线自证，也要能被撤销](Certificate/index.md) | `LNZ-A` ~ `LNZ-H` | 8 |
| 261 | 第 2 周第 6 步 | [防作弊与监考信号：同一份卷，两个人答案一模一样](AntiCheat/index.md) | `LNY-A` ~ `LNY-H` | 8 |
| 262 | 第 2 周第 7 步 | [第 2 周验收单：十二路径、三条不变量、一条端到端链](Week2Acceptance/index.md) | `LW2-A` ~ `LW2-H` | 8 |

> **第 2 周进度 7/7（本周收口）**：第 7 步交付「第 2 周验收单」——把六步的编码产物收成一张可判定清单。核心不是「再补一组用例」，而是**「六个接口各自全绿」不等于「一个学员能从报名走到拿证」**：六接口 × 正常/被拒 = **12 条单接口路径**（`PASS 12/12`，每条同时判状态码与错误码）；三条跨接口不变量落成 **5 条负向全部 `BLOCKED`**（报名未完成不能开考 / 学完必修才能开考 / 未交卷不能发证 / 未通过不发证 / 证书唯一指向 `attempt`）；**200 次并发发证只落 1 张、拒 199 次**（部分唯一索引 `WHERE state='ACTIVE'`，普通 `UNIQUE` 会挡掉「撤销后换发」）；一条端到端七步链 `1 报名 → 2 学完必修 → 3 定卷 → 4 交卷 → 5 判分 → 6 发证 → 7 验真` 全绿，第 7 步用 `JOIN` 回读 `(cert_no, score, state)` 做等值断言，是链上唯一一处同时验证两个模块写入结果的地方。本机最反直觉的一条：**500 个学员单接口视角 500/500 报名成功（12 条路径仍全绿、覆盖率 100.00%），端到端视角 53/500（10.60%）卡在第 2 步「学完必修」，通过率只有 89.40%，差 10.60 个百分点**——报名接口按职责不查进度是对的，但只跑单接口用例的验收单会对这 53 个人视而不见，还给出更漂亮的那个百分数。本章 8 条判据 `LW2-A` ~ `LW2-H` 全部实测通过，第九节给出可直接复制运行的 136 行自包含脚本（`RESULT PASS / EXIT=0`）。第 2 周至此 **7/7 步全部交付**，与第 1 周合计 12 章 / 96 条判据。

> **第 2 周进度 6/7（核心编码）**：第 6 步交付「防作弊与监考信号」——两条能从已有数据算出来的信号（错题集合 `Jaccard` + 逐题作答间隔相关），加上一条兜底（答案串完全相同）。核心不是「怎么抓人」，而是「**给一份答卷贴一个可解释的标记，而不是判负**」：判定只产出 `NONE` / `WATCH` / `REVIEW` 三档，任何一档都不写 `attempt.state`，判负必须走人工复核。本机实测（500 份卷 × 12 题，注入 40 对作弊）：错题集合 `Jaccard` 作弊对均值 **0.917** vs 随机对 **0.216**，`≥0.9` 的占比 **57.50% vs 0.00%**（特异度极好、灵敏度不够）；逐题间隔相关 **0.974 vs −0.008**，`>0.6` 占比 **100.00% vs 1.50%**——总时长可以造假（一方压缩 30% 后总时长差 4.2 分钟），逐题间隔的**相关性**不随等比缩放变化。阈值实测：`0.8` 召回 **90.00%** 但精度只有 **12.81%**（每 8 个标记 7 个误报）、`0.9` 与 `1.0` 结果完全相同（召回 57.50%、精度 22.55%）——因为 `Jaccard` 取值离散，改 1 题就从 1.0 掉到 0.6 附近，**中间没有 0.9~0.99 的样本**，这是本步最反直觉的一条。组合口径 `Jaccard≥0.9 AND 间隔相关>0.6`：命中从 102 压到 **26**、真对仍是 **23**，召回不变、精度从 **22.55% → 88.46%**（误报砍掉 **74%**）。退化场景：正确率 90% 的 300 份卷里全对 **89 份（29.67%）**、两两配对 **3,916 对**，`Jaccard(∅,∅)` 返回 `None` 而非 0 或 1（返回 0 会漏掉「都全对且完全一样」，返回 1 会让所有全对的人互相标记），并给出三段回退判定。约束：`CHECK (attempt_id < peer_id)` 让一对只存一行（主键 `(attempt_id, peer_id)` 拦不住 `(A,B)` 与 `(B,A)` 两行）。本章 8 条判据 `LNY-A` ~ `LNY-H` 全部实测通过。

> **第 2 周进度 5/7（核心编码）**：第 5 步交付三条接口（`POST /v1/certificates` 签发、`GET /v1/certificates/{cert_no}` 公开验真、`POST …/revoke` 撤销）。核心不是「怎么发一张证」，而是「三年后有人拿着 PDF 来问真假时，你手上有什么」——所以证书被拆成**两半**：编号自带校验位（离线自证），撤销状态只能查库（联网）。本机实测：5,000 张顺序号从 `20260000001S` 到 `20260005000B` **相邻差恒为 1**（1 次请求即可推出下一张），随机号空间 `33^11 = 50,542,106,513,726,817`；校验位单字符替换检出 **100.00%**、相邻换位 **97.02%**（差的 2.98% 是换位后与原号相同的无意义改动），而同一套校验位作用在顺序号上换位检出只有 **66.51%**——它天然适合随机号而不是顺序号。并发签发：`attempt_id` 无唯一键时 5 线程 × 5 次落 **5 行**、唯一键后 **1 行**。撤销：缺理由或缺时间都被双向 `CHECK` 拦下，撤销不删行（核验方仍能读到「发过但已作废」）。**一处主动推翻第 258 天的写法**：原先的 `attempt_id UNIQUE` 让「撤销后换发」直接撞 `UNIQUE constraint failed`，改成部分唯一索引 `where status='ACTIVE'` 后换发成功、新旧两证并存——约束的粒度必须跟着业务状态的粒度走。验真三件套：校验位前置挡掉 **96.89%** 的随机伪造编号（10 万条实测 3,105 条通过）、查询计划为 `SEARCH … USING INDEX`、响应 7 个字段只放行 4 个（丢 `id_card` / `phone` / `answers`）。本章 8 条判据 `LNZ-A` ~ `LNZ-H` 全部实测通过，`RESULT PASS=8 FAIL=0 / EXIT=0`。

> **第 2 周进度 4/7（核心编码）**：第 4 步交付 `POST /v1/exams/{id}/attempts`（定卷）与 `GET /v1/attempts/{id}/paper`（取卷）。核心不是「怎么随机抽 50 题」，而是「凭什么三个月后还能原样取出来」：`seed` 只能还原**排序**，还原不了**题库内容**——题库新增 100 题（+5%）后用同一个 seed 重抽，**50 题里 13 题变了（26.0%）**，所以 `attempt` 同时落 `seed`、`bank_version`，卷面落 `paper_item`（`unique(attempt_id, qid)`）。抽法对比：全表 `order by random()` 有 **42.5%** 的卷难度偏差超过 5 题，按 5 档蓝图抽 **0%**。并发抽题：无主键 5 个请求产生 **5 份卷**，`attempt_id` 为主键后 **1 份**。卷面总分在 124~144 之间浮动（极差 34），65% 答对率在绝对及格线 80 分下通过率 **93.0%**，所以必须固定卷面分或按比例判。本章 8 条判据 `LNW-A` ~ `LNW-H` 全部实测通过，第九节给出 5 项可执行验证。

> **第 2 周进度 3/7（核心编码）**：第 3 步交付 `POST /v1/attempts`（开考）与 `POST /v1/attempts/{id}/submit`（交卷）。核心不是「怎么算分」，而是「凭什么三个月后重算还是同一个数」——所以 `paper_item` 同时冻结**分值快照**与**答案版本快照**。本机 500 份卷 / 6,000 行明细实测：改题库分值后按 `question.score` 现算，**99.80% 的卷分数变了而及格人数只差 1 人**；改 4 题答案后按「当前答案」重判，**429 份变化、32 份跨及格线**，再只算 `LIVE` 的题则 **93 份由过变不过**（下线 3 题落在 446 张卷的 771 个位置、均少 4.69 分）；按冻结版本重判 **0 份变化**。三种多选口径给出三个及格率 **29.00% / 43.80% / 24.80%**（差 19 个百分点，而作答分布是全对 33.15% / 少选 32.25% / 错选 34.60%）。200 并发交同一卷：无条件 `UPDATE` **200 个赢家 → 200 张证书**，`AND submitted_at IS NULL` 后 **1 个**。分数由 `REAL` 改为整数厘分：浮点下 **71.2%** 的卷两种求和顺序结果不等（最大 1.42e−14 分），厘分下 **0 份**，`I3` 触发器容差随之从 0.005 降到 0。另有两条不算算法但更致命的：超时若信客户端自报耗时，**漏判 1.60% + 误判 1.20%**；发证若只校验 `passed`，会放过「有分没交卷」的卷。本章 8 条判据 `LNM-A` ~ `LNM-H` 全部实测通过，第十节给出 9 项全 PASS 的可执行验证脚本。

> **第 2 周进度 2/7（核心编码）**：第 2 步交付 `POST /v1/progress` 的四步写入（幂等占位 → 节进度 upsert → 派生计数 → 状态推进）。「他学到哪了」这个数必须由明细 `COUNT` 现算，不能由客户端上报的数字累加：10 线程 × 20 次 = 200 次上报压成 **10 行**、`lesson_done` **10**、**169 ms**、丢失更新 0；同 key 重放 5 次 → `['OK','REPLAY','REPLAY','REPLAY','REPLAY']`；乱序 4 节（`L01 L02 L03 L05`）得 `COUNT`=**4** 而 `MAX`=**5**；三种百分比同时成立且互不相等 **33.33% / 50.00% / 29.91%**。`lesson_done = lesson_done + 1` 在并发下会丢更新且**不报任何错**。本章 8 条判据 `LNU-A` ~ `LNU-H` 全部实测通过。

> **第 2 周进度 1/7（核心编码开始）**：第 1 步交付 `POST /v1/enrollments` 的四步写入（幂等键 → 名额条件更新 → 插报名行 → 初始化进度）。三种写法在 240 并发抢 100 名额下实测：**先查后改落 138 行（超发 +38，三次分别 49/36/38）**、条件更新 100 行、条件插入 100 行（慢 0.42 s）。部分唯一索引 `WHERE state='ACTIVE'` 让「取消后重报」成立（三行历史一个有效），幂等键把「同 key 重放」从 5 次报名收敛到 1 行，同 key 不同 body 返 409。本章 8 条判据 `LNE-A` ~ `LNE-H` 全部实测通过。
| 256 | 第 2 周第 1 步 | [报名接口：三层守卫、栅栏实测与十二个用例](EnrollmentAPI/index.md) | `LNE-A` ~ `LNE-H` | 8 |
| 257 | 第 2 周第 2 步 | [进度上报：pct 只增不减、三层守卫与五个用例](ProgressReport/index.md) | `LNP-A` ~ `LNP-H` | 8 |
| 258 | 第 2 周第 3 步 | [完成判定：三口径、一次写入与七个用例](CompletionAggregate/index.md) | `LNC-A` ~ `LNC-H` | 8 |
| 259 | 第 2 周第 4 步 | [组卷接口：可复现抽题、开考快照与十六个用例](ExamAssembly/index.md) | `LXP-A` ~ `LXP-H` | 8 |
| 260 | 第 2 周第 5 步 | [交卷评分：三种给分策略、整数分与一次写入](ScoreAndGrade/index.md) | `LSG-A` ~ `LSG-H` | 8 |
| 261 | 第 3 周第 1 步 | [联调：五条链路串成一条时间线，三个失败注入点](E2EIntegration/index.md) | `LLI-A` ~ `LLI-H` | 8 |
| 262 | 第 3 周第 2 步 | [契约测试与压测：五条链路写死、200 并发只落 200 行](ContractAndLoad/index.md) | `LLC-A` ~ `LLC-H` | 8 |
| 263 | 第 3 周第 3 步 | [攻击用例矩阵：四类攻击、四道被击穿的缝](AttackMatrix/index.md) | `LLA-A` ~ `LLA-H` | 8 |
| 264 | 第 3 周第 4 步 | [性能与容量基线：200 请求只错 0 个，p99 放大 1,264 倍](PerfBaseline/index.md) | `LLP-A` ~ `LLP-H` | 8 |
| 265 | 第 3 周第 5 步 | [第 3 周验收单：八项门禁与一个签字](Week3Acceptance/index.md) | `LWA-A` ~ `LWA-H` | 8 |
| 266 | 第 4 周第 1 步 | [部署基线：一键编排、密钥注入与可回滚](DeployBaseline/index.md) | `LLD-A` ~ `LLD-H` | 8 |
| 269 | 第 4 周第 2 步 | [监控接入与告警规则落地：三条规则、八条判据与两个反向探针](MonitoringIntegration/index.md) | `LLM-A` ~ `LLM-H` | 8 |
| 270 | 第 4 周第 3 步 | [上线验收单与交接材料：六组门禁、回滚演练与值班交接](ReleaseAcceptance/index.md) | `LLR-A` ~ `LLR-H` | 8 |
| 271 | 第 4 周第 4 步 | [干净目录从零复现与交付包：六组门禁逐条比对、12 项清单与校验和](CleanRoomRepro/index.md) | `LLF-A` ~ `LLF-H` | 8 |
| 272 | 第 4 周第 5 步 | [第 4 周验收单与项目收口：48 条判据压成 8 个签字位](Week4Acceptance/index.md) | `LLW-A` ~ `LLW-H` | 8 |
| 273 | 第 4 周第 6 步 | [题库曝光治理与泄题面收敛：上限就是产能](QuestionExposure/index.md) | `LLQ-A` ~ `LLQ-H` | 8 |
| 274 | 第 4 周第 7 步 | [备份、恢复与误删演练：能回到任何一个五分钟前](BackupRestore/index.md) | `LBK-A` ~ `LBK-H` | 8 |
| 277 | 项目沉淀期 | [题目版本与修订传播：一道题改过之后，历史答卷算谁的分](QuestionVersioning/index.md) | `QV-A` ~ `QV-H` | 8 |
| 279 | 项目沉淀期 | [错题重学与掌握度：答错之后该练什么](MistakeRelearn/index.md) | `LMB-A` ~ `LMB-H` | 8 |
| 281 | 项目沉淀期 | [校准驱动的组卷闸门：坏题不进正式卷](CalibratedAssembly/index.md) | `LCA-A` ~ `LCA-H` | 8 |
| 283 | 项目沉淀期 | [双门出卷闸门：抽题证据 + 卷内无近重复，两道门都过才封卷](DualGate/index.md) | `LAG-A` ~ `LAG-H` | 8 |
| 284 | 项目沉淀期（既有页更新） | [第 3 周验收单 · 双门读数并列接入](Week3Acceptance/index.md) | 引用 `LAG-A` ~ `LAG-H` / `LAD-A` ~ `LAD-H`，不新增判据族 | 8 |
| 289 | 项目沉淀期（第 4 周第 5 步补门） | [跨版本重放：同一快照在相邻两版下得到同样四口径](CrossVersionReplay/index.md) | `LCR-A` ~ `LCR-H`（含反向探针，9 条） | 8 |
| 290 | 项目沉淀期（第 4 周第 6 步补门） | [发布单摘要门禁：四份证据各存摘要，主摘要串进发布单](ReleaseManifestDigest/index.md) | `LSR-A` ~ `LSR-H`（含反向探针，9 条） | 8 |
| 291 | 项目沉淀期（第 4 周第 7 步补门） | [发布单物料清单归档：按 part_digest 定位被改证据](ManifestArchive/index.md) | `LMA-A` ~ `LMA-H`（含反向探针，10 条） | 8 |
| 292 | 项目沉淀期（第 4 周第 8 步补门） | [交付包清单回查：解压后认出是哪次归档、哪四份证据](BundleLookup/index.md) | `LBL-A` ~ `LBL-H`（含反向探针，11 条） | 8 |

> **第 1 周进度 5/5（本周收口）**：第 1 步交付八条用户故事（每条带一条可判定验收）、十二张表 DDL（本机建库 1.27 ms）、六条不变量（4 个触发器 + 1 个部分唯一索引 + 1 个 `CHECK`，实测 6/6 全部拦住）、四条契约草案；第 2 步把四条契约写成可执行的约束（`UNIQUE` / 触发器），四个负向用例 4/4 被拒、`EXIT=0`，并定下四个模块的单向依赖与同步判分链；第 3 步定下五条版本基线（Python 3.13.12 / SQLite 3.50.4 / PG 18 / UTF-8 / UTC）、六个 PRAGMA 的取值、三个会让约束**静默失效**的坑（`foreign_keys` 在事务内设置无效、`UNIQUE` 大小写敏感、`julianday()` 无时区），以及换 PostgreSQL 必改的三处（实测 `wal/normal` 比 `delete/full` 快 **18.5×**）；第 4 步把五条高频查询的路径钉死——九个索引里 4 个带来 266×~33,929× 的加速，1 个（`(state, submitted_at)`）走了 `SEARCH` 却**一点没快**（选择性只有 10%，回表比全扫还贵），代价是建库 +41.1%、体积 +43.4%、写入 +102%。每章都包含「当日做了什么 / 如何验证 / 下一步是什么」。第 5 步把前四步的交付物压成**八项门禁**：12 张表 / 9 个索引 / 4 个触发器建库 **1.31 ms**、七条不变量（含一条要求「必须成功」的反向判据：取消后可重报）**7/7** 通过、`EXPLAIN QUERY PLAN` 实测命中 `uq_cert_no` 与 `uq_enroll_active`，并显式列出「本周不做」的四件事与第 2 周的三条入口条件。

## 六、判据纪律

- 每个章节 8 条判据，编号 `LNH-A` ~ `LNH-H` 起，**逐章独立**（下一章换新前缀，不复用）。已用前缀：`LNH`（需求）/ `LNA`（架构）/ `LNT`（技术基线）/ `LNS`（数据库设计）/ `LNV`（第 1 周验收）/ `LNE`（报名）/ `LNU`（进度上报）/ `LNM`（交卷判分）/ `LNW`（组卷抽题）/ `LNZ`（证书签发与验真）/ `LNY`（防作弊与监考信号）/ `LW2`（第 2 周验收单）。
- 每个章节 8 条判据，编号 `LNH-A` ~ `LNH-H` 起，**逐章独立**（下一章换新前缀，不复用）。已用前缀：`LNH`（需求）/ `LNA`（架构）/ `LNT`（技术基线）/ `LNS`（数据库设计）/ `LNV`（第 1 周验收）/ `LNE`（报名接口）/ `LNP`（进度上报）/ `LNC`（完成判定）/ `LXP`（组卷接口）/ `LSG`（交卷评分）/ `LLI`（联调）/ `LLA`（攻击矩阵）/ `LLC`（契约与压测）/ `LLP`（性能基线）/ `LWA`（第 3 周验收）/ `LLD`（部署基线）/ `LLM`（监控接入）/ `LLR`（上线验收）/ `LLF`（干净目录复现）/ `LLW`（第 4 周总验收与收口）/ `LLQ`（题库曝光治理）/ `LBK`（备份与恢复演练）。；`QV`（题目版本与修订传播）/ `LMB`（错题重学与掌握度） / `LSR`（发布单摘要门禁）/ `LMA`（发布单物料清单归档） / `LBL`（交付包清单回查）
- 新增（第 281 天）：`LCA`（校准驱动的组卷闸门），逐章独立、不复用。
- 新增（第 283 天）：`LAG`（双门出卷闸门），逐章独立、不复用。
- 每条判据必须能被一条命令、一条 SQL 或一次人工核对判定，**不写「应当合理」这种话**。
- 判据的「不满足时改哪里」必须指向**具体表或文件**，不能写「优化设计」。

## 七、本周期不做的事（写下来是为了不跑偏）

1. **真实支付与发票**：报名只做到「有名额、有状态」，不做支付通道。
2. **视频转码与防盗链**：`lesson.duration_sec` 有值即可，播放器用占位页。
3. **防替考的人脸识别**：只做「同一账号并发登录告警」，不做生物识别。
4. **多租户**：一个部署服务一个组织，租户隔离留给[多租户专题](../../../docs/Backend/MultiTenantSaaS/TenantContext/index.md)，本项目只留 `org_id` 占位列。

## 八、如何验证今天这一步

```shell
# 1. 目录与配图齐全
ls project/Complete/LearningHub            # 期望：index.md Requirements Architecture TechBaseline DatabaseDesign Week1Acceptance Enrollment Progress AttemptScoring PaperDraw Certificate AntiCheat Week2Acceptance assets
ls project/Complete/LearningHub/assets     # 期望：lh-roadmap.svg lh-model.svg lh-domain.svg lh-arch.svg lh-tech.svg lh-db.svg lh-accept.svg lh-enroll.svg lh-progress.svg lh-attempt.svg lh-paper.svg lh-cert.svg lh-antcheat.svg lh-w2accept.svg
ls project/Complete/LearningHub            # 期望：index.md Requirements Architecture TechBaseline DatabaseDesign Week1Acceptance EnrollmentAPI ProgressReport CompletionAggregate ExamAssembly ScoreAndGrade E2EIntegration assets DeployBaseline
ls project/Complete/LearningHub            # 第 3 周起还应有：ContractAndLoad AttackMatrix PerfBaseline Week3Acceptance
ls project/Complete/LearningHub/assets     # 期望：lh-roadmap.svg lh-model.svg lh-domain.svg lh-arch.svg lh-tech.svg lh-db.svg lh-accept.svg lh-enroll.svg lh-progress.svg lh-completion.svg lh-exam.svg lh-score.svg lh-e2e.svg lh-contract.svg lh-attack.svg lh-perf.svg lh-week3.svg lh-cleanroom.svg lh-week4.svg（另有三张随页存放：DeployBaseline/assets/lh-deploy.svg、MonitoringIntegration/assets/lh-monitoring.svg、ReleaseAcceptance/assets/lh-release.svg）

# 2. 十二张表能建出来、六条不变量全部拦得住
python3 lh_req.py; echo "EXIT=$?"
# 期望：INVARIANT 6/6 PASS / EXIT=0

# 3. 架构章的四条契约（期望 4 个 PASS / EXIT=0）
python3 lh_arch.py | grep -c "^PASS"; echo "EXIT=$?"

# 4. 交卷判分章的九项自检（脚本见 AttemptScoring 第十节，期望 PASS=9 FAIL=0）
python3 lh_attempt.py | tail -1; echo "EXIT=$?"

# 5. 证书章的八项自检（脚本见 Certificate 第十一节，期望 PASS=8 FAIL=0）
python3 lh_w2s5.py | tail -1; echo "EXIT=$?"

# 6. 防作弊章的两条信号与组合精度（脚本见 AntiCheat 第八节，期望精度 88.46%）
python3 lh_w2s6.py | grep "组合"

# 7. 第 2 周验收单的五项自检（脚本见 Week2Acceptance 第九节）
python3 /tmp/lh_w2s7_accept.py | tail -1; echo "EXIT=$?"
# 期望：RESULT PASS  paths=12/12 inv=5/5 issued=1 e2e=7/7 gap=10.60 / EXIT=0

# 8. project/ 下不允许出现代码文件
# 5. 交卷评分的十四条用例（期望 14 个 PASS，含 T13/T14 反向探针）
python3 lh_score.py | grep -c "^PASS"
# 期望：14

# 6. 评分复算：同一份答卷两次必须同分（期望 4000 4000）
python3 lh_score.py --recompute
# 期望：4000 4000

# 7. 性能与容量基线（第 3 周第 4 步，期望 insert_100k_ms≈200 / point_p99_ms≈0.02 / conc_error_count=0）
python3 lh_perf.py
# 期望：p99 90~120 ms、错误数 0、重复提交 400/400 被拒

# 8. 第 3 周验收：八项门禁（期望 WEEK3 8 / 8 PASS、EXIT=0）
cd /tmp && python3 lh_week3.py; echo "EXIT=$?"

# 9. 第 4 周第 1 步：部署门禁（期望 8/8 PASS、EXIT=0）
cd /tmp && python3 deploy_gate.py; echo "EXIT=$?"
# 期望：DEPLOY 8 / 8 PASS / EXIT=0

# 10. project/ 下不允许出现代码文件
find project -type f ! -name "*.md" ! -name "*.png" ! -name "*.svg" ! -name "*.jpg"
# 期望：输出为空

# 11. 第 4 周第 3 步：上线验收单与交接材料（期望 RELEASE 8 / 8 PASS、EXIT=0）
python3 /tmp/lh_release.py
# 期望：H 去掉监控证据后 = FAIL；反向探针判定： OK

# 12. 第 4 周第 4 步：干净目录从零复现与交付包
python3 /tmp/lh_cleanroom.py; echo "EXIT=$?"
# 期望：CLEANROOM 8 / 8 PASS；两条反向探针 OK；EXIT=0

# 13. 第 4 周第 5 步：总验收表（在仓库根目录执行，期望 WEEK4 8 / 8 PASS、EXIT=0）
python3 /tmp/lh_week4.py; echo "EXIT=$?"
# 期望：48 条判据 → 8 组、16 条证据路径全部可打开、160 条判据 ID 无重复

# 14. 项目沉淀期：题目版本与修订传播（把该章「本机实测」的代码存为 /tmp/lh_qv.py）
python3 /tmp/lh_qv.py; echo "EXIT=$?"
# 期望：V-B / V-C 均 PASS；V-D 影响面 1；V-E 重评后 0 回滚后 2；V-F 抽题 0；V-A 历史引用 1；V-G 空操作人 0

# 15. 项目沉淀期：错题重学与掌握度（把该章「如何验证」的代码存为 /tmp/lh_mistake.py）
python3 /tmp/lh_mistake.py; echo "EXIT=$?"
# 期望：RESULT PASS=9 FAIL=0 / EXIT=0（A~H + G2 共 9 条）

# 18. 项目沉淀期：校准驱动的组卷闸门（把该章脚本存为 scripts/lh_calibrated.py）
python3 scripts/lh_calibrated.py; echo "EXIT=$?"
# 期望：CALIBRATED 8/8 PASS 与 EXIT=0

# 20. 项目沉淀期：双门出卷闸门（把该章脚本存为 /tmp/lh_gate.py）
python3 /tmp/lh_gate.py; echo "EXIT=$?"
# 期望：LAG-A~LAG-I_REVERSE 全 PASS；state=DRAFT sig=0 → state=SEALED sig=8；RESULT: PASS / EXIT=0

# 21. 项目沉淀期：第 3 周验收单补门（把该节脚本存为 /tmp/lh_w3_dualgate.py）
python3 /tmp/lh_w3_dualgate.py; echo "EXIT=$?"
# 期望：I-C1~I-C8_REVERSE 全 PASS；draw=9 时 G1 红 G2 绿、pairs=1 时 G2 红 G1 绿；RESULT: PASS / EXIT=0

# 26. 项目沉淀期：跨版本重放（把该章脚本存为 /tmp/lh_crossreplay.py）
python3 /tmp/lh_crossreplay.py; echo "EXIT=$?"
# 期望：LCR-A~LCR-H 全 PASS（含 LCR-H_REVERSE 反向探针）；LCR 9/9 PASS / RESULT=PASS / EXIT=0

# 27. 项目沉淀期：发布单摘要门禁（把该章脚本存为 /tmp/lh_manifest_digest.py）
python3 /tmp/lh_manifest_digest.py; echo "EXIT=$?"
# 期望：LSR-A~LSR-I 全 PASS（含 LSR-H_REVERSE 反向探针）；RESULT: PASS / 9 passed / EXIT=0

# 28. 项目沉淀期：发布单物料清单归档（把该章脚本存为 /tmp/lh_manifest_archive.py）
python3 /tmp/lh_manifest_archive.py; echo "EXIT=$?"
# 期望：LMA-A~LMA-H 全 PASS（含 A10 反向探针）；RESULT: PASS / 10 passed / 0 failed / EXIT=0

# 29. 项目沉淀期：交付包清单回查（把该章脚本存为 /tmp/lh_bundle_lookup.py）
python3 /tmp/lh_bundle_lookup.py; echo "EXIT=$?"
# 期望：LBL-A~LBL-H 全 PASS（含 A11 反向探针）；RESULT: PASS / 11 passed / 0 failed / EXIT=0
```

## 九、迭代记录

| 天 | 新增/修改 | 判据族 | 可验证痕迹 |
| --- | --- | --- | --- |
| 269 | 第 4 周第 2 步「监控接入与告警规则落地」 | LLM（8 条，见第五节进度表） | `MONITOR 8 / 8 PASS / EXIT=0` |
| 270 | 第 4 周第 3 步「上线验收单与交接材料」：新增六组门禁表、回滚演练记录、三条 runbook 交接清单与八项证据路径 | LLR（8 条，见第五节进度表） | `RELEASE 8 / 8 PASS / EXIT=0`；删掉一条证据后 H 组变红 |
| 271 | 第 4 周第 4 步「干净目录从零复现与交付包」：新增六组门禁逐条比对、12 项交付清单与 sha256 校验、两条反向探针 | LLF（8 条，见第五节进度表） | `CLEANROOM 8 / 8 PASS / EXIT=0`；去掉 UNIQUE 后 E 组变红、删掉证据后 H 组变红 |
| 272 | 第 4 周第 5 步「第 4 周验收单与项目收口」：48 条判据按对象重组为 8 组、16 条证据路径、7 个签字角色，并量出合并前的证据形态 | LLW（8 条，见第五节进度表） | `WEEK4 8 / 8 PASS / EXIT=0`；合并前 45 条判据只有文字描述、0 条指向仓库文件 |
| 273 | 第 4 周第 6 步「题库曝光治理与泄题面收敛」：曝光三字段口径、`question_exposure` + 唯一部分索引 + 治理视图、曝光感知组卷、「上限 = 产能」算式、练习覆盖率的可背分账与三条超限处置 | LLQ（8 条，见第五节进度表） | `LH5-EXPO 8 / 8 PASS / EXIT=0`；去掉部分唯一索引后 E2 变红、去掉章配额后 E3/E4/E5 三条同时变红 |
| 274 | 第 4 周第 7 步「备份、恢复与误删演练」：备份对象与 RPO/RTO 四个词、`VACUUM INTO` 一致快照、三种假备份的表现排序、误删 501 行后恢复、三层对账（哈希 / 表级行数 / 业务不变量）、两条反向探针 | LBK（8 条，见第五节进度表） | `LH5-BACKUP 8 / 8 PASS / EXIT=0`；改动备份方式为文件复制后断言 1 变红（副本 `no such table`），恢复后删 1 行则断言 4 变红 |
| 277 | 项目沉淀期「题目版本与修订传播」：版本与引用分离、五类变更三种处理、影响面查询、重评与回滚；六条判据在内存 SQLite 实测通过（V-B/V-C 被约束挡下、影响面 1、重评 0→回滚 2、作废后抽题 0） | QV | 实测输出见该章「本机实测」一节 |
| 279 | 项目沉淀期「错题重学与掌握度」：三张表三个触发器，全对不进错题本、错题去重计数、掌握后关闭、再错重开；「判分答对」≠「重学答对」的两个事件分离 | LMB（8 条，见第五节进度表） | `RESULT PASS=9 FAIL=0 / EXIT=0`；文档内嵌脚本实测可跑 |
| 281 | 项目沉淀期「校准驱动的组卷闸门」：`D>=0.20` 且 `p` 在区间才进正式池，15 道坏题只进练习池；`assembly_draw_log` 记快照版本与抽题证据；换快照版本重出卷、旧卷 10 题不变 | LCA（8 条，见第五节进度表） | `CALIBRATED 8/8 PASS / EXIT=0`；删掉抽题日志后反向探针报 1 张卷缺证据 |
| 283 | 项目沉淀期「双门出卷闸门」：把第 281 天的抽题证据门（G1 查 `assembly_draw_log`）与第 282 天的近重复门（G2 查 `dup_pair`）并列成两道封卷闸，任一失败不写 8 个签字位；`gate_result` 逐门留通过/失败痕迹；实测干净卷 10 题证据齐、卷内 0 近重复对，封卷后 `state=SEALED` 且 `sig=8`；反向探针删掉 `dup_pair` 后 G2 松闸，但 `gate_result` 仍留下当时的失败记录 | LAG（8 条，见第五节进度表） | `RESULT: PASS / EXIT=0`；`LAG-E` 缺抽题证据时两门并列各自判、`LAG-I_REVERSE` 反向探针验证门确实在拦 |
| 284 | 项目沉淀期「双门读数接入第 3 周验收单」：**既有页更新、不新开章节**。此前验收单的八项门禁只覆盖报名到出证，封卷两道门的读数没进验收；本步把 G1/G2 的并列关系接进 `Week3Acceptance`，用「单门失败、另一门仍绿」证明两门并列而非串联短路，并保留 `gate_result` 两行读数。8 个签字位与四周里程碑不变 | 引用 LAG / LAD，不新增判据族 | `RESULT: PASS / EXIT=0`；8 条断言含 `I-C8_REVERSE`，已封卷的 P1 在注入失败读数后仍保持 `SEALED sig=8` |
| 289 | 项目沉淀期「跨版本重放」：同一份确定性快照在 v1（五列）与 v2（多一列 `schema_version`）两版下各重放一遍，首次均插 4 条、业务列逐行相等、二次重放均 0 条；`sort_keys` 使键顺序不影响摘要、篡改 1 字节即变；影子表无业务唯一键时同键可插两条的反向探针证明拦截来自 `ux_evidence_once` | LCR（8 条 + 反向探针，见第五节进度表） | `LCR 9/9 PASS / RESULT=PASS / EXIT=0`；两版业务列 4 行相等、DIGEST=8938fa82a07b93b3 |
| 290 | 项目沉淀期「发布单摘要门禁」：四份证据（BUILD/GATE/DEPLOY/ACCEPT）各存一份 `part_digest`，按 `kind` 排序拼成主摘要 `snapshot_digest` 写进 `release_manifest`（系统统一 `manifest_no` 唯一）；触发器 `trg_signoff_digest` 在签发前复核主摘要，不一致 `RAISE ABORT DIGEST_MISMATCH`；篡改一份 digest 主摘要即变、卸触发器反向探针可插坏签 | LSR（8 条 + 反向探针，见第五节进度表） | `LSR 9/9 PASS / RESULT=PASS / EXIT=0`；主摘要 `1635981b480f7275` |
| 291 | 项目沉淀期「发布单物料清单归档」：新增 `manifest_archive`（`archive_no`/`archive_digest`/`schema_version`/`archived_at`，`UNIQUE(manifest_no)`）与 `archive_item` 四项；`trg_archive_item_drift` 用 `COALESCE(子查询,'')` 把缺项也归入 `DIGEST_DRIFT`，`trg_archive_immutable`/`trg_archive_nodelete` 让归档不可改不可删；漂移报表按 `part_digest` 不等定位到 `DEPLOY` 一份；版本进摘要输入（v2 `c01eaf6f` vs v3 `bc7ea39b`）| LMA（8 条 + 反向探针，见第五节进度表） | `RESULT: PASS / 10 passed / 0 failed`、`EXIT=0`；归档摘要 `4599fbe5576b6c12` 可复算；影子库删触发器后 n=1 |
| 292 | 项目沉淀期「交付包清单回查」：把 `archive_no` 与 `archive_digest` 写进 `bundle_manifest`（`BUNDLE_IMMUTABLE`），`bundle_item` 四份证据逐项对 `archive_item`（`ARCHIVE_MISMATCH` / `PART_MISMATCH`），回查 SQL 用摘要前缀一次定位到归档与四份证据 | LBL（8 条，见第五节进度表） | `RESULT: PASS / 11 passed / 0 failed / EXIT=0`；影子库卸触发器后坏摘要可插（`n=1`） |

本次（第 277 天，项目沉淀期）在项目目录只新增 `QuestionVersioning/index.md` 与 `assets/lh-question-versioning.svg`，没有新增任何非 Markdown、非配图文件；**四周里程碑已在第 272 天收口**，其后为沉淀期的补充章节，不改变第 4 周验收单的 8 个签字位。第 267 / 268 天的项目构建步骤仍按「登记不造页」口径列为欠账，本轮不代写、不预写。

第 279 天补充：在项目目录另新增 `MistakeRelearn/index.md` 与 `assets/lh-mistake-relearn.svg`，同样只沉淀 Markdown 与配图；验证脚本以 Markdown 代码块内嵌，由读者保存到临时目录后运行，仓库里不提交 `.py` 文件。本次不改变四周里程碑与第 4 周验收单。

## 十、发布后补充 · 题目版本与修订传播（QV-A~QV-H）

新建[题目版本与修订传播](QuestionVersioning/index.md)：题库不是静态文档，题干、选项、答案、分值都会修订。**没有版本模型，每一次修订都会同时改写历史答卷的解释**——昨天考 A、今天答案改 B，学生的分数就凭空变了。本节把「修订」变成可追溯流程：`question` 只存稳定身份，内容进 `question_version`；`exam_question` 与 `answer` 都**锁定 `question_version`**（交卷时写入、永不更新）；五类变更三种处理（文本纠错原地改、答案与分值变更必须**重评**、作废只置状态不删历史）；修订四步（提出 → 新版本 → 影响面查询 → 是否重评）；`regrade_item` 只追加、新旧分并存、可回滚，证书翻转必须人工复核。判据 `QV-A~QV-H`：答卷引用版本、版本号唯一、旧版本不可删、答案/分值变更需审批、重评可回滚、作废题不抽中、修订有操作人、证书翻转待审。

## 十二、发布后补充 · 校准驱动的组卷闸门（LCA-A~LCA-H）

新建[校准驱动的组卷闸门](CalibratedAssembly/index.md)：第 280 天算出的 `p` / `D` / `α` 若不被组卷 SQL 读取，坏题照样进正式卷。本步把 `D>=0.20` 且 `p` 在区间写成抽题硬闸门，坏题只进练习池；`assembly_draw_log` 记录快照版本、候选数、过滤前后计数与种子，使同一快照重放逐题一致；换快照版本只作用于新卷，旧卷 10 题不变。8 条判据本机 8/8 PASS 退出码 0，并有一条「删证据必须报缺证据」的反向验收。

## 十三、发布后补充 · 双门出卷闸门（LAG-A~LAG-H）

新建[双门出卷闸门](DualGate/index.md)：第 281 天把「坏题不进正式卷」做成了抽题证据门，第 282 天把「两道题是不是同一道」做成了近重复检测，但两道门各自独立——如果封卷流程只读其中一道，另一道的读数再准也拦不住一份卷。本步把 G1（抽题证据：`assembly_draw_log` 的条数必须等于卷内题数）与 G2（卷内无近重复：`dup_pair` 在卷内命中必须为 0）并列成**两道封卷闸**：任一失败都不写 8 个签字位，`gate_result` 对每道门留下通过/失败痕迹。本机实测：干净卷 `draw=10 items=10`、卷内 `pairs=[]`，两门全过后 `state=DRAFT sig=0 → state=SEALED sig=8`；缺抽题证据时 `draw=0 items=10`，G1 单独变红而 G2 仍绿，证明两门是并列判定而不是串联短路；删掉 `dup_pair` 表行的反向探针里，封卷后的 `gate_result` 仍保留当时那道门的失败读数。短题改写这一轮实测 `jaccard=0.050`，与第 282 天文档里 `0.61` 不同——那是归一化后另一种量法（本题将题干与选项合并后按字 shingle 计算），差值如实记在章节里，不覆盖上一日的读数。8 条判据 `LAG-A` ~ `LAG-H` 全部实测通过，9 条断言（含一条反向探针）`RESULT: PASS / EXIT=0`。项目目录只新增 `DualGate/index.md` 与 `assets/lh-dual-gate.svg`，不改变四周里程碑与第 4 周验收单的 8 个签字位。

## 十六、发布后补充 · 跨版本重放（LCR-A~LCR-H）

新建[跨版本重放：同一快照在相邻两版下得到同样四口径](CrossVersionReplay/index.md)：第 288 天证明「一份快照能在同一版里恢复、重放一致」，本步回答「换一个应用版本还能不能重放出同样的四口径」。两版只差一列 `schema_version`，业务列列名与语义不变；确定性快照（`sort_keys` + sha256）在 v1、v2 下各重放首次 4 条、二次 0 条，忽略元数据列后三列逐行相等——证明恢复逻辑依赖列名而非列数。9 条断言（含 `LCR-H_REVERSE` 影子表无唯一键可插重复的反向探针）本机实测 `RESULT: PASS / 9/9`、`EXIT=0`，8 个签字位不变。

## 十七、发布后补充 · 发布单摘要门禁（LSR-A~LSR-H）

新建[发布单摘要门禁：四份证据各存摘要，主摘要串进发布单](ReleaseManifestDigest/index.md)：延续第 289 天「把 `LCR-C` 摘要串进发布单」，把 build / gate / deploy / accept 四份证据各存一份 `part_digest`，按 `kind` 排序拼成主摘要 `snapshot_digest` 写进 `release_manifest`（`manifest_no` 系统统一发放、唯一）。签发前 `trg_signoff_digest` 触发器复核主摘要，不一致 `RAISE(ABORT, 'DIGEST_MISMATCH')`；篡改一份 digest 主摘要即变，卸掉触发器的影子库反向探针可插坏签，证明拦截来自触发器。9 条断言本机实测 `RESULT: PASS / 9 passed / EXIT=0`，8 个签字位不变。
## 十八、发布后补充 · 发布单物料清单归档（LMA-A~LMA-H）

新建[发布单物料清单归档：按 part_digest 定位被改证据](ManifestArchive/index.md)：延续第 290 天「把主摘要写进发布单」，补上**归档时刻的快照**——`manifest_archive` 一单只归一次（`UNIQUE(manifest_no)`）且写入后 `BEFORE UPDATE`/`BEFORE DELETE` 一律 `RAISE(ABORT,'ARCHIVE_IMMUTABLE')`；`archive_item` 四项逐项存 `part_digest`，`trg_archive_item_drift` 把「发布单未登记的项」与「摘要漂移的项」一并拦成 `DIGEST_DRIFT`（子查询返回 `NULL` 时靠 `COALESCE(...,'')` 才拦得住缺项）。漂移报表按 `ai.part_digest <> mp.part_digest` 只返回被改的那一份（本机 `rows=['DEPLOY']`），版本进摘要输入使同 payload 换 `schema_version` 摘要即变。10 条断言（含 `A10` 影子库卸触发器 `n=1` 的反向探针）本机实测 `RESULT: PASS / 10 passed / 0 failed`、`EXIT=0`，8 个签字位不变。

## 十九、发布后补充 · 交付包清单回查（LBL-A~LBL-H）

第 292 天的 [BundleLookup](BundleLookup/index.md) 把 `archive_no` 与 `archive_digest` 写进交付包清单，解压后用摘要前缀一次查出「哪次归档、哪四份证据」；`bundle_manifest` 不可改，四份证据逐项对 `archive_item`。

## 参考资料

- 《教育部等十一部门关于促进在线教育健康发展的指导意见》（教发〔2019〕11 号）：在线课程与学习成果认定的政策背景。
- ISO/IEC 19788-1:2011《信息技术 学习、教育和培训 学习资源元数据 第 1 部分：框架》：课程/章节/课时的元数据结构参考。
- IMS Global《Open Badges Specification 3.0》：可验证凭证（数字徽章）的签发与校验模型，本项目证书编号与校验位的设计参考其「可验证」思路。
- 与本项目相邻：[学籍、选课与排课工程](../../../docs/Backend/AcademicAffairs/index.md)（学历教务的排课与绩点）、[培训与资质认证工程](../../../docs/Backend/TrainingQualification/index.md)（企业侧的资质矩阵与复训）。
