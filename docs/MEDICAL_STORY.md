# 从材料到可审阅简报：Maya 的医学事务工作故事

本文根据当前工作台的交互编写产品故事。Maya、医学负责人和 MSL 的情节均为虚构设计，没有真实访谈背书。它说明功能如何支持工作，不代替浏览器、真实模型或断网验收；具体运行结果见 [当前问答与运行记录](agent/evidence/ask-beagle-relevance.md)、[工作流验收记录](agent/evidence/reviewable-launch-brief.md) 和 [离线演示说明](OFFLINE_DEMO.md)。

资料是 2025 年 1 月至 2026 年 10 月的历史证据包。演示应展示实际加载截止日期，不能讲成正在监测本周互联网消息。

## 产品要交付什么

**把大量公开材料压缩为少量有来源、有边界、有审阅记录的医学团队议题。** 分析师找到需要讨论的内容，医学负责人核实解释与适用范围，MSL 从简明简报进入原文。用户需要知道一个判断由哪些材料支持、哪些地方仍有异议，以及后来谁记录了什么修改。

英文介绍：`Build a short medical briefing your team can trace, challenge and review.`

工作台保留完整信号浏览，不把所有药企用户锁进同一条预设故事。页首可选择 `Browse all launch signals`，也可选择给药、生存或风险管理任务。任务是候选阅读清单，不是已确认的临床人群筛选。

## 精准的小场景：这次选择给药问题

Maya 是虚构药企的肺癌 Medical Affairs 洞察分析师，每周为医学负责人和区域 MSL 代表准备一次 15 分钟证据更新会。这次她从任务选择器进入：

> **Which administration claims apply to the US first-line setting?**

她要准备的精确问题是：

> 对美国成人、初治、局部晚期或转移性 NSCLC，且 EGFR exon19del 或 exon21 L858R 的情境，皮下 amivantamab 的哪些给药表述有适用依据？医学团队是否需要更新 amivantamab＋lazertinib 的给药负担问答？

这不是为某位患者在 osimertinib 与联合方案之间选药。它也不把 exon20 insertion、辅助治疗、放化疗后治疗、后线人群、欧洲给药安排或头颈癌自动纳入结论。候选清单可能找到这些相关但不适用的语境，因而仍需核实。

## 第一段交接：Maya 把一条吸引人的消息变成可核查问题

周一 08:40，Maya 为 09:00 的会议整理历史材料。模拟议题写着：“给药从数小时变成几分钟后，我们的医学问答是否需要更新？”这句话提出了问题，没有预设患者偏好、依从性或总治疗负担已经改善。

她先看 **Overview**。左侧用完整标题按钮列出当前可用重点，只附引用／候选计数和适用性提示；右侧集中展示所选主题的意义、证据、`Trend & voices` 入口及最新点的样本量与可用变化。她也可以切到 `All signals`，查看当前筛选中的原始模型候选。她不需要先读完整表格，再猜该从哪条材料开始。

默认 `Last 52 weeks` 以资料包最新发布日期为终点，而不是以今天为终点。Maya 如需更早背景，会主动改成 `Full snapshot`。她把这个窗口记入简报，避免把较早批准写成“本周新发现”。改变任务不等于清除产品、来源等其他筛选；她检查当前范围后再解释结果。

她看到有些材料有方便性原文，有些只是模型标记的候选。**没有保留摘要卡，不等于没有有效引文；有精确引文，也不等于事件与可行动性判断已经被证明。** 重复材料可能从摘要排除，但仍能核对自己的原文；证据库将重复排除与缺少有效方面引文分开筛选。 原运行没有单独保存事件/可行动性的支持引文，因此 Maya 不把一个方面的短语当成整个议题应采取行动的理由。

她展开 **Product × five-aspect evidence coverage**。矩阵计入当前所选 speaker 的精确方面引文，与趋势范围一致；颜色只表示材料数量，不能当成哪个药更好。点击相关产品与方便性格子后，她进入 **Trends**，默认按发声者分面查看，产品颜色和 −2 至 +2 纵轴保持一致。n<3 的点为空心；缺失期间留空。若相同产品、方面和 speaker 的相邻前一周没有材料，系统显示无法比较，而不是拿几个月前的消息代替。

Maya 点选实际存在的数据点，查看均值、样本量、分布、引文和上下文；也可以用键盘选择器。如果均值掩盖了正负表达，她再切换分布视图。图上的变化描述这批来源中的模型评分，不代表医生采用率、患者偏好或治疗效果变化。

她还可以暂时排除企业公告，观察覆盖和均值如何变化。这个开关排除的是 `press_release` 来源，不等于排除了所有其他渠道中由公司说出的话；它也不更改冻结预测或已保存简报。发布日期时间线提供背景，不把发布日期当成事件发生日，更不声称事件导致情感变化。

## 第二段交接：从原文与异议到医学负责人的记录

在 **Evidence library**，Maya 分别核对三件事：

| 检查 | 她实际在问什么 | 系统能提供什么 |
| --- | --- | --- |
| 文字匹配 | 这段话是否真的在本地来源里？ | 哈希校验后的原文、同一句精确引文、上下文与位置。 |
| 发声者归属 | 谁表达了这句话？依据是记者字段、来源惯例，还是待核实的转述？ | 原 speaker 标签、可用归属依据和未核实状态。 |
| 场景适用性 | 它适用于美国、目标患者、初治一线和这个剂型吗？ | 四项独立的 `Unknown` 待审阅项；不能自动判定医学适用。 |

她看到的 FDA 皮下批准公告、企业表述、研究摘要和新闻片段有不同证据作用。同一批准的次日报道增加了一份材料，没有增加一项独立临床验证。PALOMA-3 的既往治疗人群不能与一线 MARIPOSA 混成一次头对头比较；欧洲消息不能直接确定美国给药安排。

假设 Maya 对某条实际材料的 speaker 或人群解释有异议，她使用 `Challenge this judgment / add analyst opinion`，选择理由类别，写下建议、依据与本地分析师标签。这个示例演示如何提出异议，不预设某条冻结预测一定错误。

新的异议会重开审阅，清除当前决定理由和缺口确认；先前决定保留在版本史，不沿用为新异议的批准。她把主题加入 **Review queue**，写下对医学负责人的明确请求：

> 请核对美国标签和研究人群，区分注射时长、给药频率、总就诊时间与其他管理要求。哪些原文足以支持更新 MSL 问答？哪些内容仍需保留为未知或不适用？请记录依据与修改理由。

如果关键语境没有作为原方面引文保存，她可以附加经过验证的本地来源句子。材料必须同时符合当前筛选和审阅项原来保存的产品、来源、日期、speaker、任务及搜索范围；旧记录缺少完整范围时，不能附加，需新建有范围的审阅项。界面将附件标为**原运行之后由人选择的来源语境**，保存位置与文本哈希，重开 `Needs review`，清空当前决定理由和缺口确认，并将四项适用性重置为 `Unknown`。原决定与检查仍留在历史版本，不能自动批准新证据。附件不会倒写成模型原来就引用过的证据，也不会补造原模型的推理。

医学负责人在同一台本地工作台选择 reviewer 角色和标签，逐项查看建议。她可以记录 `Changes requested`，要求补充人群或地区解释；对异议选择 `Accepted` 或 `Rejected` 并说明理由。Maya 补充材料或修改后，再保存一个新版本。原始预测、先前版本、提议者与处理记录仍可展开查看；陈旧版本的保存会被拒绝，不能静默覆盖后来修改。

四项适用性可保持 `Unknown`，也可在附上材料引用与理由后记录 `Supported` 或 `Not applicable`。引用存在不代表医学上充分，负责人仍需读原文。`Approved` 需要本地 reviewer 和决定理由；若还存在缺口，需要明确确认知晓，缺口仍留在导出中。

**这里的角色没有身份认证。** `Approved` 表示一位使用本地 reviewer 角色的人记录了决定，不是认证医学签批，不授权发布，也不代表证据或临床适用性已被系统验证。没有账号间交接、自动通知或发送功能；Maya 与负责人是在原型中记录协作过程。

## 第三段交接：MSL 阅读简报，能追到异议与原判断

Maya 显式勾选需要导出的审阅项，可选择只包含本地 `Approved` 项，预览后下载 Markdown 或独立 HTML。普通正文保留问题、范围、时间窗、状态与版本、负责人记录、决定、适用性、引用、原文来源、局限和未解决事项。

冻结字段、哈希、完整版本史和所有建议放在默认收起的审计附录。HTML 打印时隐藏这份技术附录，避免简报变成数据库转储；需要追溯时仍可在文件中展开。打印或保存 PDF 由人在浏览器完成，不是系统直接生成或发送 PDF。

模拟 MSL 看到的是：“这个问题为何值得准备、有哪些资料、负责人记录了什么、仍有什么不知道。”如需追查，她能从简报来源和审计记录回到本地证据与原判断。未附引用的候选材料不会被包装成已支持简报的证据。

角色故事的成果是一份可核查的会议准备材料，不是证明临床方案更优、形成真实世界共识，或完成了药企正式批准流程。

## 有边界的证据问答如何帮助这条故事

Maya 可以在 Overview、Trends 或 Evidence library 打开 `Ask Beagle`，选择 `What supports this?`、`Any inconsistent evidence?`、`What needs human review?`，或输入关于当前本地材料的问题。

若 Maya 问 `What if I have more data?`，Beagle 直接说明如何准备新版本 JSONL、生成匹配预测并打开新资料对，同时说明当前没有 PDF／CSV 上传转换和已测容量上限。这是产品帮助，不附临床引文、不调用模型；不能用一条 Tagrisso 生存新闻回答操作问题。

对于具体证据问题，选中材料并不保证能被检索结果保留。系统要求具体词项与产品身份匹配；未匹配就显示无候选并禁用本地模型操作。Maya 可改写成具体产品与主张、使用复核快捷问题，或直接查材料 ID。结果用“候选引文”并展示匹配依据，仍需她判断语义相关性；保守词项规则可能漏掉同义改写。产品 B 下的 amivantamab 和 lazertinib 也不能相互借用给药结论。

`Inspect matching evidence` 是确定性关键词检索与逐字校验，不调用模型。它帮助定位原文，不能回答原模型未保存的思考过程。`Any inconsistent evidence?` 找到的限制性用词只是待阅读候选；负面情感不是反证，没有检索到反证也不证明不存在反证。

显式点击 `Run local 3B evidence check` 才请求本地模型。在允许的提取集合内，模型只能选择既有 evidence ID 和不改字的引文。它不能自由写新的医学结论、治疗建议或推理链，不能补足原事件判断理由。输出不符合约束时会被拒绝，并明确回退到确定性检索。

方面引文遵守当前 aspect 和 speaker 范围。`source_context` 则是当前材料中的原文语境，不附加方面分数或 speaker，不能冒充已评分证据。完整冻结标签仅在高级审计信息中保留，不把已排除发声者重新加入评分证据。问答先展示实际原文，再将未解决检查收进默认折叠的 `Evidence boundaries`；压缩展示没有移除这些边界。

改变问题、意图、选中材料、筛选或来源/预测快照后，旧答会失效，需要重新检查。范围只覆盖当前本地材料，不联网补证；模型选择也不会自动确认四项适用性。检查本地端点就绪，不等于验证了实际权重、模型规模、成功推理或网络隔离。

## 约三分钟英文演示脚本

下面是与当前交互对齐的演示走法，不是验收成绩。操作具体材料、speaker、点位、样本量和状态应读取实际界面；不为讲故事修改冻结预测。切换角色只是本地模拟，无真实人员身份背书。若没有有效趋势点，说明资料覆盖不足并转入原文，不伪造曲线。

**0:00–0:35 — Overview：选择任务，压缩阅读范围**

[Show Browse all launch signals, then choose the administration task and the actual publication window.]

“Meet Maya, a fictional medical affairs analyst. She can browse all launch signals, or choose a focused briefing task. Today she asks which administration claims apply to the US first-line EGFR exon 19 deletion or L858R advanced-NSCLC setting.

This is a historical snapshot. The default 52-week window ends at the data cutoff, not today. The task finds reading candidates; it does not certify clinical eligibility.”

**0:35–1:05 — Trends：看发声者与覆盖，点开证据**

[Open Trends. Use the actual aspect and a real point; show its quotations.]

“Maya separates speakers and checks sample sizes before interpreting a mean. Sparse points stay visible, and missing weeks stay empty. A change requires evidence in the immediately preceding period. The publication timeline provides context, not event dates or causality.

She selects a point to open its scores and source wording.”

**1:05–1:45 — Evidence library：独立核对，提出可追溯异议**

[Open the material's judgment basis and local context. Show the objection form.]

“Now she checks text match, attribution and applicability separately. An exact quote does not prove the assigned score, or that the result fits this briefing. The original run did not separately save event-level support or a reasoning narrative.

She checks route, region, population and treatment line. PALOMA-3's previously treated population cannot be relabeled as a first-line survival comparison. If she disputes a judgment, she records a proposed change and evidence without overwriting the frozen result.”

**1:45–2:25 — Review queue：医学负责人记录决定**

[Open the saved topic, local role, applicability fields and version history.]

“The medical lead can request changes or record a local decision with a reason. Later source context must match the saved scope. Attaching it reopens review and resets applicability; prior decisions remain in history. It never changes the original judgment.

These roles are unauthenticated. Approved is a local record, not medical signoff. Remaining gaps must stay visible; acknowledging them does not validate the evidence.”

**2:25–3:00 — 有边界的问答与导出**

[Show evidence assistance, then selected Markdown/HTML export and Method & quality.]

“Product questions use built-in workflow help. Evidence questions return candidate local extracts with their matching basis; an unmatched question does not trigger the model. The optional 3B check can select supplied extracts only; it cannot invent clinical claims or reconstruct hidden reasoning.

Maya exports the selected brief. The MSL sees the question, sources, decision and open issues; the technical history stays in an expandable audit appendix. Method and quality shows the actual checks and runtime record. We claim only the validation recorded for this build.”

若没有合适点位，可使用：`This selection has no validated trend points. We can inspect the local sources, but cannot claim a sentiment trend.` 若本地模型不可用，展示实际回退提示，不能把关键词检索口播为真实模型推理。

## 专业一级来源与不可跨越的解释边界

以下保留用于场景核查的背景链接，不作为额外冻结输入、额外独立研究或新增预测。正式简报只能依赖它实际保存且可追溯的证据；外部链接不表示原型正在联网读取这些页面。

- [FDA：lazertinib 联合 amivantamab 的一线批准](https://www.fda.gov/drugs/cancer-approvals/fda-approves-lazertinib-amivantamab-vmjw-non-small-lung-cancer)。限定相应 EGFR exon19del/L858R 的局部晚期或转移性 NSCLC，不能扩大成所有 EGFR 突变或治疗阶段。
- [FDA：皮下 amivantamab/hyaluronidase 批准](https://www.fda.gov/drugs/cancer-approvals/fda-approves-amivantamab-and-hyaluronidase-lpuj-subcutaneous-injection)。美国皮下批准与特定研究中的给药比较应分别说明；欧洲频率消息不能直接确定美国安排。
- [PALOMA-3 原始 JCO 研究](https://pmc.ncbi.nlm.nih.gov/articles/PMC11469630/)，[注册记录](https://clinicaltrials.gov/study/NCT05388669)。既往接受 osimertinib 和铂类化疗后进展的人群，不能冒充初治一线；给药时长也不等于整个就诊时间。
- [MARIPOSA 原始一线研究](https://www.nejm.org/doi/full/10.1056/NEJMoa2403614)，[最终 OS 原始研究](https://www.nejm.org/doi/full/10.1056/NEJMoa2503001)，[作者摘要](https://pubmed.ncbi.nlm.nih.gov/40923797/)，[注册记录](https://clinicaltrials.gov/study/NCT04487080)。保持一线、后线、不同剂型和不同分析时间点的边界；预计的中位生存获益不能改写成已观察结果。

同一研究的企业公告、会议报道和后续论文属于证据传播与成熟过程，不自动成为相互独立验证。自发报告不能提供发生率或因果结论；转载数量、情感评分和来源匹配也不能证明临床获益或医疗共识。

## 演示核查清单

- 实际选择的任务、产品、来源、speaker、时间窗和资料截止日期保持可见；所有信号浏览仍可用。
- 图点与引文对应；n、分布、空白期间和相邻期比较按实际数据呈现，覆盖计数不被解释为获益。
- 文字匹配、发声者归属、四项适用性和缺失的原事件依据分开说明。
- 异议、建议、附加来源语境、负责人决定和版本历史可追溯，冻结预测不被人工修改。
- 导出保留引用、局限、缺口和本地身份说明，技术审计默认收起；打印 HTML 隐藏审计附录。
- 产品操作问题走内置帮助，不展示无关临床引文；无匹配内容显示无候选并禁用模型。确定性检索与真实模型选择分开演示，模型不可用或输出被拒时如实显示回退。
- 不声称真实用户访谈、实时监测、认证医疗审批或本次尚未记录的网络关闭验收。

网络和防火墙由现场操作者控制，界面不负责改变它们。真实推理和系统级离线结果以 [OFFLINE_DEMO.md](OFFLINE_DEMO.md) 及当前构建的记录为准；本文不宣布 MR22 或其他网络隔离验收已通过。
