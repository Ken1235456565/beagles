# A — MR execution entry

> 当前状态说明（2026-11-08）：本清单保留原 24 MR 的范围、依赖和验收标准，非当前完成报告。Beagle 后续五页工作台、复核账本、品牌与问答扩展见 [UI](../../UI.md)、[当前状态](../STATUS.md) 与 [验收索引](../evidence/README.md)；角色入口内相同清单仅作依赖导航。历史“本次仅编写文档”等措辞描述建表时，不否认后续实现。

负责人：kaining；电脑：M1 Max；工具：Claude 账号 1。
执行本文件即按本角色推进，不执行其他角色主责任务。下方完整包含 MR 01–24；非主责 MR 用于识别依赖和协作。

## 必须遵守
1. 先读 AGENTS.md、docs/agent/WORKFLOW.md、docs/agent/CONTRACTS.md、docs/agent/SPEC.md、docs/agent/DECISION_QUEUE.md、docs/agent/STATUS.md。
2. 本角色主责 MR：MR 01, MR 03, MR 04, MR 05, MR 06, MR 09, MR 10, MR 11, MR 12, MR 14, MR 15, MR 19, MR 20, MR 21, MR 22, MR 23。
3. 按每 MR 的 Depends on (merge) 与 Development order 执行；未满足前置不标记完成。
4. 逐 MR 使用 codex/Signal-to-Dose-MRNN 分支和独立 worktree；角色旧分支仅作导航，不承载多个并行 MR。
5. C 严格按 02→07→08→13→24 顺序；A/B 内部仅按 Execution order 明示的项目并行，不自动派生代理。
6. 临时问题在 docs/agent/requests/A-NNN.md（新增，单写者）记录；A 汇总共同队列。
   多个 MR 不同时改本入口/STATUS；交付证据写 docs/agent/evidence/MRNN.md，由 MR 主责写。
7. 涉及跨角色同一文件时停止原写者，明确提交号交接后由协作者接续，禁止同时修改一个 worktree。
8. 已有实现需核对原文 Done when；测试通过不等于语义正确；本轮只建立计划，不伪造验收结果。
9. 长任务（评估、批量预测、离线验收）按需直接执行。系统设置、holdout 或上传仍需人执行，记录阻塞并继续独立工作。
10. 人工语义检查只用开发侧和允许演示材料；绝不读取外部 holdout。完整 dev60检查由人外部返回汇总。

## 角色补充
负责共享依赖、配置、决策与集成；MR 13 的 prompt、MR 24 的报告按单写者交接协作。模型评估固定服务/配置，下载和真实运行按已授权技能执行。

## Complete MR catalog

# Signal-to-Dose — Merge Request Breakdown

结论：建议拆为 9 个 Batch、24 个 Merge Request。每个 MR 只处理一个可独立理解、审阅和验证的职责。

本文件是执行版，完整原文见 sources/mr-breakdown.md；逐项来源映射见 SOURCE_COVERAGE.md。
Locked scope、Recommended dependencies、Production launch、主要参考、数值与决策冻结见 SPEC.md；
MR 01 将这些写入规格。GitHub 上以 PR 承载 MR，不自动创建或合并。
所有主线 MR 必须各有验证；不将最终验证替代单 MR 测试。已有骨架只能标记 existing_unverified，
核查 Done when 与证据后才能 done；本次仅编写文档，没有实现这些功能。

## Execution order
- C 主责：MR 02 → MR 07 → MR 08 → MR 13 → MR 24，严格顺序；等待跨角色依赖时仅做只读分析。
- A 可并行：01 后 03（等02）、04、06；05 等03；09 等04/06/07/08。
  09 后 10/11 可隔离开发，按10→11集成；12后14可与C13隔离开发，按13→14集成；15等13/14。
  21 工具在11后可提前开发；22等15/18，23等15/22；19→20条件实验。
- B：16与17在11/12后可并行；18等待16/17。此前仅做契约内样例/加载草稿，不宣称正式MR已完成。
- 并行必须独立 MR 分支/worktree、互斥文件所有权；共享配置、prompt、run.py 和证据文件按单写者交接。
- 所有 MR 的 branch、Files、What to change、Keep as-is、Done when 见下；每个角色入口包含完整相同清单。

## Batch 1: Freeze product and implementation decisions
MR count: 1

### MR 01 — Record blocking decisions
branch: codex/Signal-to-Dose-MR01
Files:
- docs/agent/SPEC.md（新增）
- docs/rule_checklist.md（已有）
- docs/agent/MR_PLAN.md（新增）
- docs/agent/CONTRACTS.md（已有）
- docs/agent/DECISION_QUEUE.md（已有）
What to change:
写入依赖图、提交条件、锁定范围、主要参考、决策记录、待决策项、数值上限和待核对项。后续 MR 引用这些内容，不重复定义。
Recommended dependencies
完整可执行 DAG、Production launch、Locked scope、主要参考、数值冻结与待决策项见 docs/agent/SPEC.md；本 MR 写入并维护该规格。

依赖图 · 9 个 Batch、24 个 MR
Batch 5 与 Batch 6 在 Batch 4 完成后并行开发。Batch 7 在 MR 15 合并且预算允许时启动，不阻塞后续 Batch。Batch 8 等待 Batch 5、Batch 6 完成；提交等待 Batch 9 完成。
Production launch:
Batch 9 complete
+ 最终批处理合并完成：测试 240 条、开发 60 条、unlabeled 1,733 条，ID 无遗漏、无重复
+ 留出集在功能冻结后运行一次，结果写入评估报告
+ 人工抽查完成，问题已记录并处理
+ Mac 断网证据已记录，主办方环境加载与预测验证已通过
+ 2026-11-08 11:00 前上传
Locked scope
以下内容在整个实施期间保持不变：
• 范围：英文文本、肺癌上市场景、A/B 两组产品、官方定义的信号类别；每条判断都能追溯到证据。
• 产品：A 组 Tagrisso（osimertinib）；B 组 Rybrevant / Rybrevant Faspro（amivantamab）及 Lazcluze（lazertinib）。适应症为 EGFR 突变非小细胞肺癌，材料时间 2025 年 1 月—2026 年 10 月。
• 优先级：官方 schema、类别、分值和 score.py 高于本文档；细节以可执行的评分代码和指南共同确认。
• 模型：开放权重的 3B 级模型，llama.cpp / llama-server 本地推理，默认 Q8_0；最终在主办方硬件上断网运行。
• 数据：JSONL 输入输出；评分 JSONL 只含官方 schema 字段，内部辅助信息存入内部记录。
• 引用：句子级 ID；引文是同一句中的连续原文，按字符偏移从原文切片。
• 数据使用边界：人工语义检查和规则调优只用开发数据及允许的产品演示材料；测试集不做人工标签判定，也不人工修正预测；比赛数据包不公开发布。
• 核查后的开发子集：完成 MR 02/03 核查、由 MR 08 划入开发侧的开发集条目。few-shot 示例、单元测试样本、错误分析和模型比选只取这一子集；留出集封存，功能冻结后运行一次。
• 官方裁定全部遵守；消融只比较实现方式，不取消任何已确认规则。
• 正式成绩只用 score.py 的七项指标与 composite；内部指标只做诊断，不构造“官方总分”。
• 趋势只描述来源材料中的评价，不表述为已验证的药物临床优劣。
• 实验顺序：可运行基线 → 裁定与引用修复 → 模型比选 → few-shot → 投票。每项实验启动前设定时间上限，到时停止，沿用当前最优方案。
• 技术栈不再扩充：Streamlit、Python 普通函数、JSONL、llama.cpp、Pydantic、pytest；rank_bm25 只用于 few-shot 实验。
主要参考：
• Signal-to-Dose 最终执行计划（本次上传的 docx）
• 比赛包：任务书、标注指南、schema、10 条裁定、score.py、data/official/tools/rehydrate.py、data/dev_subset.jsonl（路径待确认）
决策记录：

决策项
	结论
	日期
	原因
	影响的 MR

模型尺寸
	3B 级；Qwen3.5-4B、Phi-4-mini 等 4B 级候选不再考虑
	2026-11-07
	列入计划“已确定的前提”
	MR 04、MR 15

许可口径
	软件栈开源，模型使用开放权重许可
	2026-11-07
	Llama 3.2 社区许可证与 Qwen Research License 不属于 OSI 开源许可
	MR 23

数据存储
	JSONL 输入输出，删除 SQLite
	2026-11-07
	计划将 SQLite 移出核心范围
	MR 05、MR 11

引用粒度
	句子级 ID，取代段落级 ID
	2026-11-07
	引文须为同一句中的连续原文
	MR 05、MR 07

检索
	跨文档 BM25 降级为 few-shot 实验
	2026-11-07
	检索值得实验，但不默认有效
	MR 19

输出类别
	只用官方 schema；不用自定义情感标签、事件类型和结构化字段
	2026-11-07
	官方 schema 与 score.py 优先级最高
	MR 06、MR 09

人工标注
	30–50 条人工标注改为开发子集内的错误分析与规则迭代
	2026-11-07
	data/dev_subset.jsonl 的 60 条金标替代人工标注集
	MR 12、MR 14

量化
	默认 Q8_0；F16 只与胜出模型的 Q8_0 比较
	2026-11-07
	计划的两阶段比选流程
	MR 04、MR 15

推理模式
	批量抽取用非推理 Instruct 版本；推理模式单独实验
	2026-11-07
	推理模式的准确率与耗时需单独测试
	MR 09、MR 15

正文缺失的评估
	引用有效性跳过；不可计算时 composite 平均其余六项
	2026-11-07
	正文缺失时引用无法核对
	MR 12

confidence
	有官方定义按官方；没有时展示证据充分程度，注明不是校准概率
	2026-11-07
	模型不直接输出未经验证的正确概率
	MR 17、MR 18

脚本结构
	预测段与评分段拆开；评分段只用于有金标的开发数据
	2026-11-07
	测试集没有金标，拆开避免脚本报错
	MR 11、MR 12

视觉美化
	卡片和趋势报告最小版进入主线，美化可延期
	2026-11-07
	批处理正确性、吞吐量和断网验收优先
	MR 18

LoRA
	银标签 LoRA 保留为延伸目标，不进入本次 MR
	2026-11-07
	24 小时内优先格式验证、稳定性检查和错误分析
	—


待决策项：

待决策项
	取值依据
	冻结时间点
	影响的 MR

product=both 的归属口径
	官方 product 元数据与任务书
	MR 16 实施前
	MR 16、MR 17

趋势时间粒度
	MR 05 输出的语料日期分布
	MR 16 实施前
	MR 16、MR 18

confidence 定义
	官方定义的核对结果
	MR 17 实施前
	MR 17、MR 18

卡片的生成单位与提交形式
	任务书与赛道说明
	MR 17 实施前
	MR 17、MR 18、MR 24

重复材料识别标准
	去重标记来源的核对结果
	MR 05 实施前
	MR 05、MR 16

开发/留出拆分比例
	近重复组规模与稀有类别覆盖
	MR 08 合并时
	MR 08、MR 12

15 条人工复核材料的划分方式
	近重复分组结果
	MR 08 合并时
	MR 08、MR 12

功能冻结时间、最终批处理起止时间、提交缓冲
	第 9 小时实测吞吐
	第 9 小时检查点
	MR 21、MR 24

裁定消融、模型比选、few-shot、投票的时间上限
	当时剩余预算
	各项实验启动前
	MR 13、MR 15、MR 19、MR 20


冻结结论写入 docs/agent/SPEC.md 的决策记录，随实施该项的 MR 一并提交。
数值上限：

项目
	数值
	单位
	计算方式
	取值依据
	执行位置

情感分数
	−2 至 +2
	分
	合法取值以官方 schema 为准
	官方 schema
	JSON Schema（MR 06）

comment 长度
	≤ 20
	词
	分词方式待核对
	官方 schema
	输出校验（MR 06）

信号类别 / 发言者 / 方面
	9 / 7 / 5
	类 / 种 / 个
	官方枚举；每条输出五个方面的键
	官方 schema
	JSON Schema（MR 06）

集合条数
	开发 60、测试 240、unlabeled 1,733
	条
	按 ID 计数
	原始比赛包
	MR 02、MR 24

缺失正文
	1,026
	条
	按 ID 计数
	原始比赛包
	MR 02、MR 03

模型比选首轮样本
	8–10
	条
	覆盖长材料、试验注册记录、不良事件报告
	计划
	MR 15

投票次数
	先 3；有提升再评估 5
	次/条
	每条材料独立采样
	计划
	MR 20

吞吐目标（待验证假设）
	300
	条/小时
	合计每分钟 5 条，只覆盖评分数据
	计划目标
	MR 11、MR 21

重试上限
	待决策
	次/条
	格式或校验失败后的重试
	MR 09 试跑的失败率与吞吐预算
	MR 11

分块阈值与重叠
	待决策
	token
	按所用模型的分词器计数
	候选模型上下文长度与实测内存
	MR 10

近重复相似度阈值
	待决策
	相似度
	文本相似度
	开发集相似度分布
	MR 08、MR 19

第 9 小时检查点
	距截止 15
	小时
	时间表按截止时间倒排
	计划
	Batch 4

最终批处理开始时刻
	距截止 > 3
	小时
	按截止时间倒排
	计划
	MR 24


冻结时间点：重试上限在 MR 11 合并前冻结、第 9 小时复核；分块阈值在 MR 10 实施前冻结、MR 15 选定模型后复核；近重复阈值在 MR 08 合并时冻结。
待核对项：
• starter repo 的目录结构；核对后替换各 MR 的建议路径。
• 官方 schema：comment 的分词方式、各字段合法分值、缺少证据时允许的空值或状态。
• confidence 是否有官方定义。
• Insight cards 与趋势报告的提交形式和验收方式。
• 公共材料中日期、product、来源元数据的字段名；去重标记由比赛包提供还是自行生成。
• score.py 的方面匹配方式、分母、composite 组合方式，以及对正文缺失材料的处理；与计划口径不同时以 score.py 为准，并在报告中注明。
• 是否另有人工评审、总分权重或断网验收要求。
• 主办方硬件：操作系统、计算资源、运行入口和需要重跑的范围。
• 截止时间 2026-11-08 11:00 所在时区。
Keep as-is:
• 比赛包原始文件只读：任务书、标注指南、schema、10 条裁定、score.py、data/official/tools/rehydrate.py、data/dev_subset.jsonl。
• 已锁定的范围、数据使用边界和实验顺序，后续 MR 不再重新讨论。
Done when:
• 决策记录每项都有结论、日期和原因；待决策项都有取值依据和冻结时间点。
• 数值上限每项都有单位、计算方式、取值依据和执行位置。
• 待核对项逐条列出，并注明回填时间点。
• 规则检查表 15 行已建立，后续 MR 按行回填。
• 实现阶段不再由开发者隐式决定 product=both 归属、时间粒度、confidence 定义和拆分比例。

Execution controls:
- Owner: A；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): None。
- Development order: 全部合并前置完成后开发。
- Repository adaptation: 只改文档。继承三机分工、人工授权边界；核查现有实现，不能将文档建立当作功能完成。公共决策由 A 记录。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR01.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

## Batch 2: Verify inputs and pin the local runtime
MR count: 3

### MR 02 — Verify local package versions, counts and IDs
branch: codex/Signal-to-Dose-MR02
Files:
- scripts/check/check_package.py（新增）
- src/s2d/integrity.py（新增）
- docs/reports/data-integrity.md（新增）
- tests/test_integrity.py（新增）
What to change:
• 记录比赛包每个文件的版本与 SHA-256 哈希。
• 核对开发集 60 条、测试集 240 条、unlabeled 1,733 条的条数与 ID；集合内重复 ID 和集合间交叉 ID 逐条列出。
• 生成 1,026 条缺失正文的 ID 清单，作为 MR 03 的输入。
• 统计公共材料中日期、product、来源元数据的字段名和各集合覆盖条数，供 MR 05、MR 16 使用。
• 输出数据完整性报告第一部分：文件版本与哈希、条数与 ID 核对结果、缺失正文清单、元数据字段覆盖。
Keep as-is:
• 比赛包原始文件与目录结构，只读不写。
Done when:
• 三个集合的条数与 ID 全部核对通过；不一致项逐条列在报告中。
• 缺失正文清单为 1,026 个 ID；数量不符时列出差异 ID。
• 报告列出日期、product、来源元数据字段及各集合覆盖条数。
• 单元测试覆盖条数不符、ID 重复、字段缺失三种情况。
• 重复运行生成内容相同的报告。

Execution controls:
- Owner: C；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 01。
- Development order: 全部合并前置完成后开发。
- Repository adaptation: 只检查仓库内 dev_subset、test、unlabeled 及受限的外部清单回执。完整 dev 60 条与 26 条缺失的全局核对由人于外部验证环境执行；不读取或复制 holdout 正文/金标。C 提交内部完整性函数及报告，A 记录受限回执。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR02.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

### MR 03 — Rehydrate missing PubMed abstracts with the package script
branch: codex/Signal-to-Dose-MR03
Files:
- data/official/tools/rehydrate.py（已有；只读参考，不修改）
- scripts/prepare/rehydrate_and_classify.py（新增）
- src/s2d/rehydration.py（新增）
- .gitignore（已有）
- docs/reports/data-integrity.md（新增）
- tests/test_rehydration.py（新增）
- scripts/prepare/rehydrate.sh（已有）
What to change:
• 调用 data/official/tools/rehydrate.py 恢复 MR 02 清单中的 PubMed 摘要；原始文件与恢复结果分开保存，均保留。
• 先从 rehydrate.py 与官方说明确认哈希输入：针对的字段、编码、是否规范化换行、原始字节还是规范化文本、是否做 Unicode 规范化（NFC/NFKC）。确认前标注为待验证假设。
• 按官方哈希算法核对，分三类记录数量与 ID：恢复成功且哈希匹配、恢复成功但哈希不匹配、仍缺失。
• 正文状态写入内部记录字段（如 body_status：ok / hash_mismatch / missing），供 MR 05、MR 07、MR 12 使用，不进入评分 JSONL。
• 不自行补写或改写摘要，不猜测规范化方式。
• 恢复结果保存为本地快照，供断网时展开证据；数据目录加入 .gitignore。
• 输出数据完整性报告第二部分：三类数量及 ID、SHA 核对结果。
Keep as-is:
• data/official/tools/rehydrate.py 与原始数据文件不修改。
Done when:
• 三类数量之和等于 1,026，每类 ID 清单写入报告。
• 报告写明哈希核对所用的字段、编码和规范化方式，并注明出处。
• 哈希不匹配和仍缺失的条目带正文状态，后续流程不当作完整正文。
• 单元测试覆盖哈希匹配、不匹配、缺失三种分类。
• 重复运行分类结果一致。

Execution controls:
- Owner: A；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 02。
- Development order: 全部合并前置完成后开发。
- Repository adaptation: 现有恢复脚本已完成部分恢复，优先核对已有 PROVENANCE，不重复无必要下载。仓库内 17+104+896 条缺失，与外部 holdout 的 9 条合计 1,026；只由人补充外部分类汇总。所有网络恢复代码留在 scripts/prepare/。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR03.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

### MR 04 — Pin candidate models and pass the llama.cpp load test
branch: codex/Signal-to-Dose-MR04
Files:
- config/models.json（新增）
- scripts/prepare/load_test.py（新增）
- docs/reports/load-test.md（新增）
- tests/test_models_config.py（新增）
- config/default.json（已有）
What to change:
• 下载三个初选模型的 Q8_0 GGUF：Ministral 3 3B Instruct（2512）、Granite 4.1 3B、Qwen2.5-3B-Instruct。初选模型加载失败时，按同一流程补测备选 SmolLM3-3B、Llama-3.2-3B-Instruct。
• Ministral 3 使用 mistralai 官方仓库或 unsloth 的 GGUF，纯文本任务只加载语言模型部分；避开名称相近的旧社区模型。
• config/models.json 每个条目记录：仓库、文件 revision、文件哈希、量化版本、许可证、聊天模板参数、llama.cpp commit。
• 加载测试用一条 unlabeled 材料，确认能加载、能在 JSON Schema 约束下输出结构化结果；本 MR 使用最小 schema，官方 schema 约束在 MR 09 接入。
• 内存记录包含模型文件、KV cache、上下文与运行开销，三台 Mac 分别实测。“3B 模型在常规上下文长度下内存够用”保持待验证假设，以实测为准。
• Granite 4.1 3B 的部署细节（unsloth GGUF 修复聊天模板、需要 --jinja、旧版 llama.cpp 默认 ChatML）保持待验证假设，加载测试通过后改写为已验证结论。
Keep as-is:
• 默认量化 Q8_0；F16 留到 MR 15，只对胜出模型比较。
Done when:
• 三个初选模型各有一条加载测试记录：仓库、revision、哈希、llama.cpp commit、加载结果、结构化输出结果、耗时、内存。
• 加载失败的模型记录原因，至少一个备选模型完成同样的测试。
• Granite 的模板参数结论有加载测试记录支撑，或仍标注待验证假设。
• 单元测试检查 models.yaml 每个条目的必填字段完整。

Execution controls:
- Owner: A；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 01。
- Development order: MR 01 后可与 MR 02→03 并行。
- Repository adaptation: 模型候选名称、许可及兼容性来自原计划，不视为本次已核实的事实；下载前绑定实际仓库、revision、许可和加载证据。不宣称 Air 内存必定足够；三机加载/持续负载测量需各机操作者配合。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR04.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

## Batch 3: Build the document, output and evaluation contracts
MR count: 4

### MR 05 — Ingest documents with sentence IDs and character offsets
branch: codex/Signal-to-Dose-MR05
Files:
- src/s2d/ingest.py（新增）
- src/s2d/records.py（新增）
- tests/test_ingest.py（新增）
- src/cite/slice.py（已有）
What to change:
• 读取开发集、测试集、unlabeled 和 MR 03 的恢复结果，生成内部记录 JSONL。
• 分句并为每句分配稳定的句子 ID，记录每句在原文中的起止字符偏移。
• 原始文本、字符偏移、评分用规范化文本分开保存；规范化不改写原始文本。
• 内部记录保留官方 product 元数据、来源日期、来源元数据、去重标记、正文状态和错误状态；字段名以 MR 02 报告为准。
• 去重标记按 MR 01 冻结的识别标准读取或生成，只存于内部记录。
• 正文缺失的条目不生成句子；哈希不匹配的条目生成句子并保留 hash_mismatch 状态。
• 日期缺失时记为未知，不推测。
• 输出语料日期分布统计，作为 MR 01 冻结趋势时间粒度的依据。
Keep as-is:
• 原始输入文件与 MR 03 的恢复结果不改写。
Done when:
• 每个句子按偏移从原文切片，结果与句子文本完全一致。
• 同一输入重复导入，句子 ID 与偏移不变。
• 含缩写、列表、换行和非 ASCII 字符的样本，分句后偏移正确。
• 正文缺失的条目没有句子；哈希不匹配的条目带状态标记。
• 日期未知的条目在日期分布统计中单独计数。

Execution controls:
- Owner: A；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 03。
- Development order: 全部合并前置完成后开发。
- Repository adaptation: 复用 Item、sentence_bounds 与原始字符偏移，不新建另一套官方 Prediction。内部句子 ID/状态与评分输出隔离；分句增强不在本 MR 修改共享 slice.py，需求交 MR 07。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR05.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

### MR 06 — Encode the official output schema and the submission writer
branch: codex/Signal-to-Dose-MR06
Files:
- Makefile（已有）
- pyproject.toml（已有）
- uv.lock（已有）
- tests/fixtures/ui/items.jsonl（新增）
- tests/fixtures/ui/predictions.jsonl（新增，pipeline replay生成）
- tests/fixtures/ui/README.md（新增）
- src/s2d/models.py（已有）
- src/s2d/writer.py（新增）
- docs/rule_checklist.md（已有）
- tests/test_schema.py（已有）
- src/s2d/io.py（已有）
- tests/fixtures/prediction.schema.json（新增）
What to change:
- 交付既有协作计划的schema快照（人工评审）、replay UI fixtures及来源说明、离线uv lock --check接入make check。
- A处理Streamlit依赖，更新pyproject.toml和uv.lock；其他机器uv sync --locked；不增加第二套依赖文件。
• 按官方 schema 定义 Pydantic 模型：信号类别（九类枚举）、可行动性、五个方面各自的情感分数、发言者（七种枚举）与引用、comment。
• 各字段合法分值写入 JSON Schema；comment 不超过 20 个词，分词方式按 MR 01 的核对结果。
• 导出 JSON Schema 文件，供 MR 09 作为 llama-server 的结构化输出约束。
• 提交记录与内部记录分开定义。评分 JSONL 写出器只输出官方字段；句子 ID、字符偏移、来源元数据、去重标记、错误状态留在内部记录。
• 缺少证据时只用官方允许的空值或状态表达。
• 回填规则检查表前 4 行：九个信号类别、七种发言者、各字段合法分值、comment 长度。
Keep as-is:
• 官方 schema 文件只读；本 MR 的模型从官方 schema 派生，不扩展字段。
Done when:
• 仓库内39条开发侧金标作为格式样本全部通过校验；完整60条格式检查由人外部执行并提供不含正文/金标的回执。
• 非法枚举、越界分值被拒绝；comment 19 词、恰好 20 词通过，21 词被拒绝。
• 内部记录含额外字段时，写出器只输出官方字段。
• JSON Schema 与 Pydantic 模型对同一组合法、非法样本给出一致结果。
• 规则检查表前 4 行填写实现位置与验证样例。

Execution controls:
- Owner: A；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 01。
- Development order: MR 01 后可与 MR 02→03→05 并行；依赖文件只归 A。
- Repository adaptation: 复用现有 Item/Aspect/Prediction、write_jsonl。由 A 修改共享模型、写出器与 schema 快照，C 验证；不改官方 schema。原文要求全 60 条金标格式检查由人外部执行，agent 单测仅用 39 条开发侧。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR06.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

### MR 07 — Validate citations against the original text
branch: codex/Signal-to-Dose-MR07
Files:
- src/cite/slice.py（已有）
- docs/rule_checklist.md（已有）
- tests/test_citations.py（新增）
- tests/test_cite.py（已有）
What to change:
• 校验句子 ID 存在于该材料的内部记录。
• 校验引文在该句原文中逐字出现，且为连续片段；不接受省略号跨越，不接受拼接不连续片段。
• 提交的引文取自原文切片；评分器的大小写、空白规范化只用于本地复现评分，不改写提交的引文。
• 字符串匹配只证明原文存在；是否支持结论由 MR 12 的人工抽查判定。
• 校验失败写入内部错误状态；提交字段只用官方允许的空值或状态表达。
• 来源标题、URL、页码只在来源提供时由程序补充，只用于界面展示。
• 回填规则检查表“引文为同一句中的连续原文”一行。
Keep as-is:
• MR 05 的原始文本与字符偏移。
Done when:
• 句内连续引文通过；不存在的句子 ID、跨句引文、含省略号的引文、拼接片段均被拒绝。
• 通过校验的引文与原文切片逐字一致。
• 正文缺失的材料返回“不可校验”状态，不判为通过。
• 规则检查表对应行填写实现位置与验证样例。

Execution controls:
- Owner: C；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 05, MR 06。
- Development order: 全部合并前置完成后开发。
- Repository adaptation: 由 C 独占引用实现与 tests/test_cite.py；为内部 sentence_id 校验增加适配，保留 locate/check_span/slice_span 公共接口。无正文或 hash_mismatch 不可标记为验证通过。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR07.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

### MR 08 — Freeze the dev/holdout split with near-duplicate groups
branch: codex/Signal-to-Dose-MR08
Files:
- src/s2d/split.py（新增）
- splits/split_manifest.json（已有）
- docs/agent/SPEC.md（新增）
- tests/test_split.py（新增）
- splits/dev_subset_ids.txt（已有）
What to change:
• 核查既有60条的近重复整组拆分，沿用冻结39/21结果；全量核查由人外部执行，不在agent内重新拆分。
• 拆分比例与 15 条人工复核材料的划分方式按 MR 01 冻结结论执行；比例不机械固定为 40/20。
• 稀有类别无法兼顾时不强行分层，在规格中披露样本量和波动范围。
• 拆分结果固定为 ID 列表，写入规格后不再改动。
• 规格记录拆分前团队是否查看过留出样本，已查看的情况如实披露。
• 提供加载接口：默认只返回开发侧条目；读取留出侧仅由人于外部验证目录显式调用，只在 MR 24 使用。
Keep as-is:
• data/dev_subset.jsonl 不改写；拆分只以 ID 列表表达。
Done when:
• 同一近重复组的条目全部落在同一侧。
• 两侧 ID 无交叉，合计 60 条。
• 重复运行得到相同的 ID 列表。
• 未开启显式开关时，读取留出侧被拒绝。
• 规格写明拆分比例、相似度阈值、组数、稀有类别披露和拆分前查看情况。

Execution controls:
- Owner: C；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 05, MR 07。
- Development order: 全部合并前置完成后开发。
- Repository adaptation: 现有 39/21 冻结拆分及近重复组优先沿用；本 MR 核查和增加只读加载防护，不擅自重分/修改保护文件。完整 60 条分组、15 条人工复核分布与历史暴露由人外部核查，返回聚合回执；阈值证据不足进入共同决策。agent 的显式开关也不能绕过外部目录边界。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR08.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

## Batch 4: Run the baseline end to end
MR count: 4

### MR 09 — Add per-item extraction through llama-server
branch: codex/Signal-to-Dose-MR09
Files:
- src/pipeline/backends.py（已有）
- src/pipeline/parse.py（已有）
- prompts/system.md（已有）
- tests/test_extract.py（新增）
- src/pipeline/run.py（已有）
- src/pipeline/prompt.py（已有）
What to change:
• 每条材料独立处理，保留完整材料上下文；提示词按句子 ID 提供原文。
• 提示词中的信号类别、方面、发言者和情感分值定义取自标注指南原文。
• 调用只监听 localhost 的 llama-server，用 MR 06 导出的 JSON Schema 约束输出。
• 各模型使用 MR 04 记录的聊天模板参数；任务指令和输出要求在模型间保持一致。
• 批量抽取使用非推理的 Instruct 版本。
• 每次调用的模型、量化版本、解码参数和 seed 写入内部记录。
• 输出依次经过 MR 06 schema 校验和 MR 07 引用校验，生成一条内部记录和一条官方记录。
• 判断任务可以拆成多次调用，但不因预筛选遗漏方面、发言者或否定条件。
• 模型拒答、空输出或校验失败时写入错误状态；重试由 MR 11 控制。
Keep as-is:
• MR 06 的 schema 与 MR 07 的校验逻辑。
Done when:
• 一条开发侧样本端到端生成通过 schema 与引用校验的官方记录。
• 模型返回非法 JSON、越界分值、不存在的句子 ID 或拒答时，内部记录带对应错误状态，不写出非法官方记录。
• 内部记录包含模型、量化版本、解码参数和 seed。
• 单元测试使用固定响应样本，不依赖模型运行。

Execution controls:
- Owner: A；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 04, MR 06, MR 07, MR 08。
- Development order: 全部合并前置完成后开发。
- Repository adaptation: 真实入口仍为 pipeline.run.main；backends.py 调模型、parse.py 解析、prompt.py 拼装、run.py 编排，不把全部职责塞进 parse.py。UI 不直调 llama-server。对无效输出不沿用“静默补默认值即成功”的解释，错误状态需显式记录。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR09.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

### MR 10 — Chunk long materials and merge by official output unit
branch: codex/Signal-to-Dose-MR10
Files:
- src/pipeline/chunking.py（新增）
- src/pipeline/parse.py（已有）
- tests/test_chunking.py（新增）
- src/pipeline/run.py（已有）
What to change:
• 材料超过 MR 01 冻结的分块阈值时，按句子边界切成有重叠的块；句子 ID 与偏移沿用 MR 05。
• 按官方输出单位合并各块结果，保留跨块的发言者、否定和限定条件。
• 块间判断冲突时，取相关原文重新裁决；不平均情感分数，不拼接不连续的引文。
• 低于或恰好等于阈值的材料走 MR 09 的单次路径。
• 记录每条材料的分块数，供 MR 11 统计吞吐。
Keep as-is:
• 未超长材料的处理路径与输出。
Done when:
• 超长样本的每个句子至少落入一个块，重叠部分的句子 ID 一致。
• 同一方面在两个块中判断冲突时触发重新裁决，最终分数取自裁决结果，不取平均值。
• 合并后的引文通过 MR 07 校验，无跨块拼接。
• 低于阈值、恰好等于阈值的样本走单次路径，超过阈值的样本走分块路径。

Execution controls:
- Owner: A；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 09。
- Development order: MR 09 后可分离文件开发；共享 run.py 单写者交接，合并按 MR 10→11。
- Repository adaptation: 分块纯函数在 chunking.py；调用/裁决在 run.py，解析仍在 parse.py。与 MR 11 可隔离开发，但共用 run.py 按 MR 10→11 集成。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR10.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

### MR 11 — Add the resumable batch runner and throughput log
branch: codex/Signal-to-Dose-MR11
Files:
- scripts/runs/predict.py（新增）
- src/pipeline/batch.py（新增）
- tests/test_batch.py（新增）
- src/pipeline/run.py（已有）
What to change:
• 预测段只生成预测并校验，不调用 score.py；输入集合与输出位置以相对路径参数传入。
• 按材料 ID 保存完成状态，支持中断续跑；中断时不完整的末条记录被丢弃并重跑。
• 重试次数受 MR 01 冻结的上限约束；超过上限的条目写入失败记录，提交记录按官方允许的空值或状态写出，保证 ID 完整。
• 结果缓存键包含输入哈希、提示词哈希、模型文件哈希和配置哈希；任一变化后不复用旧结果。
• 记录每条材料的完整流程耗时（含分块、重试、校验），按机器输出吞吐。
• 输出两份文件：评分 JSONL（经 MR 06 写出器）与内部记录 JSONL。
Keep as-is:
• MR 09、MR 10 的单条处理逻辑。
Done when:
• 中断后续跑，已完成 ID 不重复处理，最终 ID 集合与一次性运行相同。
• 写入过程中中断，续跑后没有半条记录。
• 修改提示词或配置后重跑，旧结果不被复用。
• 重试上限内成功、最后一次允许的重试成功、超过上限三种情况的状态与记录正确。
• 输出 ID 集合与输入集合一致；失败条目出现在失败记录中。
• 吞吐日志按机器列出完成材料数、总耗时和长材料占比。

Execution controls:
- Owner: A；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 09, MR 10。
- Development order: MR 09 后可分离文件开发；共享 run.py 单写者交接，合并按 MR 10→11。
- Repository adaptation: 先合 MR 10 再重测完整吞吐。cache/resume 文件使用临时文件与原子替换或等效安全写入；同输出目录并发写者拒绝或串行化，失败不留下可复用的半结果。官方没有通用 error 状态；重试耗尽后仅可采用 MR 01 经官方确认的合法字段策略，不得编造预测凑齐 ID；未决定则阻止最终提交并保留失败记录。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR11.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

### MR 12 — Add the dev-subset scoring stage and evaluation report
branch: codex/Signal-to-Dose-MR12
Files:
- scripts/runs/score_dev.py（新增）
- src/s2d/evaluation.py（新增）
- docs/reports/evaluation.md（新增）
- docs/agent/SPEC.md（新增）
- tests/test_evaluation.py（新增）
- scripts/runs/run.py（已有）
- scripts/runs/summarize.py（已有）
What to change:
• 评分段可选运行，只对开发侧集合调用 score.py；测试集不进入评分段，留出集只在 MR 24 通过显式开关运行一次。
• 报告 score.py 的七项指标与 composite：信号分类、可行动性、方面识别、情感、发言者、引用重合度、引用有效性。
• 每次评估注明正文覆盖范围；正文缺失材料的引用有效性处理以 score.py 为准，未覆盖时按 MR 01 口径处理。覆盖范围不同的成绩不直接比较。
• 内部诊断：方面精确率与召回率；按七项指标分组的错误清单，方面漏检、引用定位、发言者归属单列。
• 15 条人工复核材料可单独报告，标注为子集诊断，不作为独立验证。
• 少量人工语义抽查分别记录“原文中存在”与“支持结论”，范围只限开发侧数据和允许的演示材料。
• 成本按每 100 条计算，写明计入的硬件、耗时和费用项。
• 第 9 小时检查点：按 MR 11 吞吐日志估算全量推理时间，写定功能冻结时间、最终批处理起止时间和提交缓冲，回填 docs/agent/SPEC.md。
• 三类工作量分开估算再相加：评分数据（测试 240 条、开发 60 条）、趋势语料（unlabeled 1,733 条）、实验重跑；实测混入长材料。
每台机器吞吐 = 完成材料数 ÷ 完整流程耗时
预计总耗时 ≈ 材料总数 ÷ 各机器吞吐之和 + 合并、校验、重试及安全余量
Keep as-is:
• score.py 只调用，不修改。
Done when:
• 开发侧集合运行后，报告七项指标、composite 和正文覆盖范围。
• 传入测试集，或未开启开关就传入留出集时，评分段拒绝运行并给出明确提示。
• 正文缺失样本的引用有效性按规定处理，composite 的计算方式写入报告。
• 错误清单按七项指标分组，三类优先问题各有条目数。
• 第 9 小时基线的 composite、格式失败率、吞吐和冻结时间写入 docs/agent/SPEC.md，最终批处理开始时刻距截止超过 3 小时。

Execution controls:
- Owner: A；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 08, MR 11。
- Development order: 全部合并前置完成后开发。
- Repository adaptation: score.py 原始输出必须原样存 runs/<id>/score_raw.json，不手算 composite。成本缺输入写未计算，不能写零。C 审查分母/覆盖和诊断。正文 mismatch 的评分输入政策先在 MR 01 冻结并披露，不能暗改官方评分器。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR12.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

## Batch 5: Improve accuracy inside the dev subset
MR count: 3

### MR 13 — Implement the ten rulings with ablation switches
branch: codex/Signal-to-Dose-MR13
Files:
- src/rules/__init__.py（已有）
- prompts/examples/rulings.jsonl（新增）
- prompts/system.md（已有）
- docs/rule_checklist.md（已有）
- tests/test_rulings.py（已有）
- src/rules/r<N>_<slug>.py（新增模式，按裁定逐文件列入 PR）
What to change:
• 十条裁定以指南原文为准逐条实现，每条标注“编码”“示例”或“两者结合”。
• 明确、可判定的条件写成代码。计划中的例子（以指南原文为准）：试验注册记录归为 trial_update；单条不良事件报告的安全性封顶 −1；“no new safety signals”判 0。
• 依赖上下文的裁定写成提示词示例，示例只取开发子集。
• 每条裁定设独立开关，在开发子集内比较“编码”“示例”“两者结合”三种实现。
• 不实现任何裁定的基线只用于诊断；最终配置开启全部已确认的官方裁定，不因开发集分数下降取消任何一条。
• 消融按 MR 01 设定的时间上限执行，到时停止，沿用当前最优实现。
• 回填规则检查表裁定 1–10 的落实方式、实现位置、验证样例和结果。
Keep as-is:
• MR 06 的 schema 与 MR 07 的引用校验。
Done when:
• 每条编码裁定有命中、未命中和边界单元测试；封顶类规则覆盖超出封顶值、恰好等于封顶值、范围内三种分数。
• 消融结果表列出每条裁定各实现方式在开发子集上的 composite 与七项指标。
• 最终配置中十条官方裁定全部开启。
• 规则检查表裁定 1–10 全部填写，验证样例取自开发子集。

Execution controls:
- Owner: C；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 12。
- Development order: 全部合并前置完成后开发。
- Repository adaptation: C 先提交规则/测试/清单；A 在同一 MR 分支的独立 worktree 接续 prompt 与示例变更，交接时原写者停止写入；C 最终核对后合并。不开启额外主线 MR，不丢失 MR 13 的 prompt 范围。未授权 few-shot/消融时不能用任务文档自动启动。ruling 10 硬引用约束始终开启，消融开关不可关闭硬安全校验。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR13.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

### MR 14 — Fix aspect recall, citation location and speaker attribution
branch: codex/Signal-to-Dose-MR14
Files:
- prompts/system.md（已有）
- src/cite/slice.py（已有）
- src/pipeline/parse.py（已有）
- docs/reports/evaluation.md（新增）
- tests/test_citations.py（新增）
- tests/test_extract.py（新增）
- src/pipeline/run.py（已有）
What to change:
• 按 MR 12 错误清单修复三类问题：方面漏检、引用定位、发言者归属。
• 引用定位：句子 ID 正确但引文未逐字匹配时，在同一句内重新定位；结果必须是该句原文的连续切片，无法唯一定位时判为引用失败。
• 方面识别：同时监控精确率与召回率，以 composite 为最终依据；不靠只预测少数高把握方面抬高条件分数。
• 发言者归属：按标注指南的发言者定义补充提示词说明与开发子集示例。
• 每项修改附开发子集上修改前后的七项指标与 composite。
Keep as-is:
• MR 13 已开启的官方裁定。
• 评分 JSONL 字段。
Done when:
• 三类问题各有修改前后的条目数与七项指标对比，写入评估报告。
• 合入的每项修改在开发子集上 composite 不低于修改前。
• 重新定位的引文全部通过 MR 07 校验；无法唯一定位的样本判为失败，并有单元测试覆盖。
• 报告同时列出方面精确率与召回率。

Execution controls:
- Owner: A；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 12, MR 13。
- Development order: MR 12 后可与 MR 13 并行分析/开发；共享 prompt/cite 交接，合并等待 MR 13。
- Repository adaptation: A 负责 prompt、parse/run 和报告；C 为 slice.py/test_cite.py 提供接续提交，使用同一 MR 分支单写者交接。可以在 MR 12 后独立分析和开发，合并必须等待 MR 13，避免覆盖裁定。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR14.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

### MR 15 — Select and pin the model in two stages
branch: codex/Signal-to-Dose-MR15
Files:
- scripts/runs/compare_models.py（新增）
- config/models.json（新增）
- docs/reports/model-selection.md（新增）
- tests/test_compare_models.py（新增）
- config/default.json（已有）
What to change:
• 第一阶段：三个初选模型跑同一批 8–10 条开发侧样本，覆盖长材料、试验注册记录、不良事件报告等来源类型；各模型使用正确的聊天模板，指令与输出要求一致。
• 第二阶段：排名前两位的模型跑开发子集其余部分。
• 排名以 composite 为准，同时记录格式失败率和耗时。
• 只对胜出模型比较 Q8_0 与 F16：准确率、格式失败率、耗时。
• SmolLM3、Ministral 3 Reasoning 版本的推理模式作为可选实验单独记录。
• 留出集不参与比选；时间上限按 MR 01 设定，到时沿用当前最优模型。
• 选定模型后复核 MR 01 的分块阈值；config/models.json 标记最终模型及其量化版本、仓库、revision、哈希和 llama.cpp commit。
Keep as-is:
• 比选期间冻结 MR 13、MR 14 的提示词与规则。
Done when:
• 两阶段结果表列出每个模型的 composite、七项指标、格式失败率和耗时。
• 胜出模型的 Q8_0 与 F16 对比写入报告，最终量化版本有数据依据。
• config/models.json 只有一个模型标记为最终，其 revision、哈希、llama.cpp commit 与加载测试记录一致。
• 比选脚本只读取开发侧 ID，并有单元测试覆盖。

Execution controls:
- Owner: A；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 13, MR 14。
- Development order: 全部合并前置完成后开发。
- Repository adaptation: 模型比较前冻结 MR 13/14 的规则和 prompt，串行使用 M1 Max 模型服务或独立端口/目录；禁止两个实验共用可变配置与输出。选择结果回写唯一 config/default.json，候选清单 config/models.json 不成为第二个运行配置。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR15.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

## Batch 6: Build the minimum cards, trend report and UI
MR count: 3

### MR 16 — Aggregate sentiment trends with attribution and time rules
branch: codex/Signal-to-Dose-MR16
Files:
- src/cards/trends.py（新增）
- tests/test_trends.py（新增）
What to change:
• 以 MR 11 的内部记录为输入，按产品、方面、发言者、时间分组，取组内平均分，并给出 −2 到 +2 各分值的条数。
• 产品归属按官方 product 元数据统计 A、B 两组；product=both 按 MR 01 冻结的口径处理，同一方面分数不未经区分地同时计入双方；无法明确归属的材料单独展示。
• 日期优先读官方元数据；缺失时标为未知，不推测，不放入时间轴，单独显示数量。
• 时间粒度按 MR 01 冻结的结论。
• 未识别到的方面按缺失处理，不计为 0。
• 重复材料按去重标记只计一次；去重标记不进入评分输出。
• 每个趋势点给出样本数，并关联引文（材料 ID、句子 ID、原文切片）。
• 报告写明分组维度、汇总方式、产品归属口径、重复材料识别标准和各组有效材料数，并附结论边界说明。
Keep as-is:
• 评分 JSONL 与内部记录格式。
Done when:
• 缺失方面不进入平均值，也不计入 0 分条数。
• 同一材料的重复副本只计一次。
• product=both 样本按冻结口径归属；无法归属的样本出现在单独分组。
• 日期未知样本不出现在时间轴，单独计数正确。
• 每个趋势点的样本数等于其关联的去重后材料数。

Execution controls:
- Owner: B；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 11, MR 12。
- Development order: MR 11、12 后可与 Batch 5 及彼此并行；独立 worktree，不共享写者。
- Repository adaptation: 趋势纯函数独占 src/cards/trends.py；依赖 MR 11 内部记录，并在 MR 12 checkpoint 之后进入正式实现；先前可做接口内草稿。与 MR 17 独立 worktree 并行；不写 streamlit_app.py 或共同任务文档。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR16.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

### MR 17 — Generate insight cards bound to cited evidence
branch: codex/Signal-to-Dose-MR17
Files:
- src/cards/cards.py（新增）
- tests/test_cards.py（新增）
What to change:
• 每张卡片包含 headline、signal type、why it matters、citations、confidence；生成单位与提交形式按 MR 01 冻结的结论。
• signal type 取官方信号类别枚举。
• headline 与 why it matters 只写引文支持的内容；每张卡片至少关联一条通过 MR 07 校验的引文。
• confidence 有官方定义时按官方执行；没有时展示证据充分程度，并注明不是校准后的概率；模型不直接输出正确概率。
• 引文缺少支持时，卡片显示“证据不足”。
• 来源标题、URL、页码只在来源提供时补充，只用于展示。
Keep as-is:
• 评分 JSONL 不含卡片字段。
Done when:
• 每张卡片五个字段齐全，signal type 属于官方枚举。
• 无有效引文的候选不生成卡片，或显示“证据不足”。
• confidence 的展示文字与 MR 01 冻结的定义一致；非官方定义时带“非校准概率”说明。
• 卡片引文可回溯到材料 ID、句子 ID 和原文切片。

Execution controls:
- Owner: B；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 11, MR 12。
- Development order: MR 11、12 后可与 Batch 5 及彼此并行；独立 worktree，不共享写者。
- Repository adaptation: 卡片纯函数独占 src/cards/cards.py；与 MR 16 并行。无效证据不可包装为高置信；用证据充分程度而非正确概率。日期未知是单独组，不制造虚构时间点。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR17.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

### MR 18 — Add the offline Streamlit evidence UI
branch: codex/Signal-to-Dose-MR18
Files:
- src/app/data.py（新增）
- src/app/streamlit_app.py（新增）
- .streamlit/config.toml（新增）
- tests/test_app_data.py（新增）
- docs/UI.md（新增）
- tests/test_ui_data.py（新增）
What to change:
- 只提供本机界面，启动参数固定 --server.address 127.0.0.1；不新增公网服务或远程用户入口。未来远程暴露需另立权限契约，不以隐藏按钮代替访问控制。
- 保留旧B0的左连接契约：以输入item_id为主表，缺预测“未生成”、缺正文“正文未恢复”、未知日期单列；重复ID、无效预测和多余ID显式提示。
- 输入/预测路径由参数或配置传入，可切换replay样例或真实结果而不改代码；页面文字与引用安全转义。
• 页面包含卡片、趋势报告、结果表和原文证据面板；每个分数和每张卡片可展开原始引文。
• 统计与卡片规则复用 MR 16、MR 17 的函数，界面不重复实现。
• 证据从本地来源快照读取，断网时可展开。
• 不加载在线字体或脚本；在 .streamlit/config.toml 关闭使用统计（browser.gatherUsageStats = false）。
• 趋势页显示样本数、日期未知数量、无法归属分组和汇总口径说明。
• 只做最小版本，视觉美化延期。
Keep as-is:
• MR 16、MR 17 的输出结构。
Done when:
• 断网状态下页面加载，卡片和趋势点均可展开原始引文。
• 浏览器网络面板中没有外部域名请求。
• 趋势页显示每个点的样本数和汇总口径说明。
• 数据装配函数的单元测试覆盖空结果和日期未知分组。

Execution controls:
- Owner: B；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 16, MR 17。
- Development order: 全部合并前置完成后开发。
- Repository adaptation: 复用 MR 16/17 数据函数；空状态、错误状态、加载状态、已加载状态均有表现；安全转义正文，不把源文本当可执行 HTML。首次界面即只读本地并禁用遥测。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR18.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

## Batch 7: Time-boxed accuracy experiments
MR count: 2

### MR 19 — Compare fixed and BM25-retrieved few-shot examples
branch: codex/Signal-to-Dose-MR19
Files:
- src/pipeline/fewshot.py（新增）
- prompts/system.md（已有）
- docs/reports/evaluation.md（新增）
- tests/test_fewshot.py（新增）
- src/pipeline/prompt.py（已有）
What to change:
• 比较三种设置：无示例、固定示例、rank_bm25 检索的相似示例；以开发子集 composite 决定是否启用。
• 示例只来自开发子集，不从留出集检索。
• 评估开发样本自身时，排除它自身及近重复样本；近重复阈值复用 MR 08。
• BM25 效果不够时，可试 BGE-small-en-v1.5 + NumPy 余弦检索；模型提前下载到本地，不引入向量数据库。
• 启用后用 MR 11 重测吞吐，并复核 MR 12 写定的冻结时间。
Keep as-is:
• MR 13 的裁定开关与 MR 15 选定的模型。
Done when:
• 报告列出三种设置在开发子集上的 composite 与七项指标。
• 任一样本的检索结果不含其自身、近重复样本或留出侧 ID，并有单元测试覆盖。
• 启用与否的结论和依据写入报告；启用时附吞吐重测结果。

Execution controls:
- Owner: A；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 15。
- Development order: 全部合并前置完成后开发。
- Repository adaptation: 条件 MR：必须显式人工要求、MR 15 完成、预算已冻结，才启动。原计划备选 embedding 也只在本 MR 授权范围内准备，不默认增加依赖。未启动标记 skipped_optional，不能伪造实验结果。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR19.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

### MR 20 — Add self-consistency voting behind a flag
branch: codex/Signal-to-Dose-MR20
Files:
- src/pipeline/voting.py（新增）
- src/pipeline/parse.py（已有）
- tests/test_voting.py（新增）
- src/pipeline/run.py（已有）
What to change:
• 默认关闭；开启时先测 3 次投票，有提升再评估 5 次。
• 采样使用非零 temperature，记录每次的 seed。
• 信号分类、方面识别和情感分别聚合。
• 每个非空方面的最终 polarity + speaker + span 组合取自同一次有效候选，证据支持最终分数和发言者；不拼接不同候选的引文。
• 开启后用 MR 11 重测吞吐（实测包含投票），并复核冻结时间。
• 报告注明：相同配置在不同机器上不保证输出逐字一致。
Keep as-is:
• 关闭投票时的输出路径。
Done when:
• 关闭投票时，输出与合入前一致。
• 最终组合的分数、发言者和引文来自同一次有效候选，单元测试覆盖候选分歧样本。
• 报告列出 1 次与 3 次投票（测试 5 次时一并列出）的 composite、七项指标和耗时。
• 每次采样的 temperature 与 seed 写入内部记录。

Execution controls:
- Owner: A；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 19。
- Development order: 全部合并前置完成后开发。
- Repository adaptation: 条件 MR：MR 19 已完成且有人明确授权、预算足够才启动；不得和 MR 19 并行。关闭时行为一致，采样三元组从同一次有效候选整体选取。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR20.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

## Batch 8: Prepare the final batch, offline run and host reproduction
MR count: 3

### MR 21 — Shard the final batch by measured throughput and verify the merge
branch: codex/Signal-to-Dose-MR21
Files:
- scripts/runs/shard.py（新增）
- scripts/runs/merge_predictions.py（新增）
- tests/test_merge.py（新增）
What to change:
• 按各机器实测吞吐分配材料，不默认平分；两台 Air 以持续负载测试的吞吐为准。
• 三类工作量分开分配：评分数据（测试 240 条、开发 60 条）、趋势语料（unlabeled 1,733 条）、实验重跑。
• 合并检查：ID 无重复、无遗漏，全部记录通过 schema 校验，合并结果与输入集合逐 ID 比对。
• 各分片记录模型哈希、提示词哈希和配置哈希；哈希不一致的分片拒绝合并。
• 多机开发吞吐与最终单机运行吞吐分开记录，不混用。
Keep as-is:
• MR 11 的单机运行行为。
Done when:
• 分片方案按实测吞吐计算，各机器的材料数与预计完成时间写入记录。
• 人为制造的重复 ID、缺失 ID、哈希不一致分片均被合并检查拒绝。
• 合并后测试集预测为 240 条，ID 与输入集合完全一致，全部通过 schema 校验。

Execution controls:
- Owner: A；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 11。
- Development order: MR 11 后可提前开发工具；最终执行等待 Batch 5/6 和冻结。
- Repository adaptation: 代码可在 MR 11 后独立开发；最终分片执行必须在模型/提示词/依赖冻结后，且主线 Batch 5/6 完成。Air 只在实际许可/内存/持续负载测试通过后参与推理；fangyi 主责仍是测试，不强制分担模型推理。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR21.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

### MR 22 — Enforce network-off inference and record the evidence
branch: codex/Signal-to-Dose-MR22
Files:
- ops/offline/pf.conf（新增）
- scripts/check/run_offline.sh（新增）
- config/offline.env（新增）
- docs/offline-verification.md（新增）
What to change:
• 模型、依赖和语料提前下载，来源快照保存在本地；全部使用本地模型路径。
• 关闭遥测；设置 HF_HUB_OFFLINE=1 等离线环境变量；界面不加载在线资源；保留 localhost。
• macOS 上用系统自带的 pf 配置出站阻断并保留 loopback，或用 LuLu 按进程拦截。离线环境变量和关闭 Wi-Fi 都不单独作为断网证明。
• 断网后运行预测段和界面，并现场处理一份之前没有生成过结果的本地文档，作为视频片段。
• 记录模型名称、量化版本、文件哈希、推理耗时和验证方式。
Keep as-is:
• llama-server 与 Streamlit 之间的 localhost 通信。
Done when:
• 阻断规则生效时外网请求失败、localhost 请求成功，验证命令与输出写入文档。
• 断网状态下预测段完成开发侧样本推理，输出通过 schema 校验；界面可展开引文。
• 新本地文档在断网状态下完成处理，录屏包含阻断规则和推理过程。
• 文档记录模型名称、量化版本、文件哈希和推理耗时。

Execution controls:
- Owner: A；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 15, MR 18。
- Development order: 全部合并前置完成后开发。
- Repository adaptation: 开发可先准备可逆脚本，执行需人工 /offline-verify；系统防火墙由人在本机应用/撤销，不自动全局阻断网络。保留 loopback，设置恢复步骤；外网失败与 localhost 成功两项都留证。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR22.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

### MR 23 — Package the run for host hardware reproduction
branch: codex/Signal-to-Dose-MR23
Files:
- README.md（已有）
- pyproject.toml（已有）
- uv.lock（已有）
- docs/reproduce.md（新增）
What to change:
• 按 MR 01 核对的主办方操作系统、计算资源、运行入口和需要重跑的范围编写运行说明。
• 全部使用相对路径；现场重新生成预测，不依赖开发机绝对路径或预先生成的预测缓存。
• 交付全部必要代码、配置及本地依赖说明。
• README 写明模型名称、仓库、文件 revision、哈希和许可证；许可口径写为“软件栈开源，模型使用开放权重许可”。使用 Llama 3.2 时标注“Built with Llama”；使用 Qwen2.5-3B-Instruct 时注明 Qwen Research License 限于非商业用途。
• 在主办方环境完成加载与预测验证，单机吞吐单独记录，用于估算最终运行时间。
• 比赛数据包不随仓库发布。
Keep as-is:
• 预测段与评分段的入口参数。
Done when:
• 在全新目录按 README 运行，预测段完成加载并生成预测。
• 代码与配置中开发机绝对路径的扫描结果为零。
• 删除全部预测缓存后重跑，预测重新生成。
• 主办方环境的加载与预测验证通过，单机吞吐写入记录。
• README 的模型信息与 config/models.json 一致。

Execution controls:
- Owner: A；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 15, MR 22。
- Development order: 全部合并前置完成后开发。
- Repository adaptation: 复用 pyproject.toml、uv.lock，不另立 requirements.txt。主办方环境未拿到时标记阻塞，不用 Mac 证据代替；打包排除比赛数据、恢复文本、凭据与预测缓存。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR23.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。

## Batch 9: End-to-end verification and launch gate
MR count: 1

### MR 24 — Verify submission completeness, offline run and evidence
branch: codex/Signal-to-Dose-MR24
Files:
- tests/e2e/test_submission.py（新增）
- scripts/check/final_checks.py（新增）
- docs/reports/evaluation.md（新增）
- docs/rule_checklist.md（已有）
- docs/agent/SPEC.md（新增）
- docs/agent/STATUS.md（已有）
What to change:
自动验证：
• 测试集预测 240 条，ID 与输入集合完全一致，无遗漏、无重复。
• 评分 JSONL 通过 schema 校验，只含官方字段；不出现句子 ID、偏移、来源元数据、去重标记或错误状态。
• 全部引文通过 MR 07 校验，或使用官方允许的空值或状态。
• 每个趋势点和每张卡片都能回溯到原文切片。
• 十条官方裁定在最终配置中全部开启。
发布检查清单：
1. 按 MR 12 写定的时间功能冻结。
2. 按 MR 21 分片运行最终批处理：评分数据与趋势语料。
3. 合并检查通过。
4. 由人在外部验证目录开启显式开关，运行一次留出集评估并返回汇总回执写入报告；此后如继续修改，披露留出集已参与调参。
5. 生成卡片与趋势报告最小版，写明汇总口径和产品归属。
6. 汇总评估报告：官方评估、数据完整性、吞吐量与每 100 条成本。
7. 归档 MR 22 的断网录屏与 MR 23 的主办方环境验证记录。
8. 逐项核对最终提交与验收清单，2026-11-08 11:00 前上传。
人工抽查：
• 开发侧材料：长材料、试验注册记录、不良事件报告各至少 1 条，分别判定“原文中存在”与“支持结论”。
• 卡片：A、B 两组各至少 1 张；趋势：日期未知分组和 product=both 分组各至少 1 个点。
• 测试集不做人工判定。
性能与吞吐检查：
• 最终批处理实际耗时与第 9 小时估算对比，写入评估报告。
• 主办方单机吞吐与开发期多机吞吐分开列出。
Keep as-is:
- 官方评分、冻结配置、受限数据边界和所有已验收MR的公共接口。
Done when:
• pytest 全部通过，包括 tests/e2e。
• 测试集 240 条预测的 ID 校验通过。
• 评估报告包含七项指标、composite、正文覆盖范围、留出集一次性结果、数据完整性、吞吐量与每 100 条成本。
• 规则检查表 15 行全部填写验证样例与结果。
• 断网证明与主办方环境验证记录齐全。
• 抽查完成，发现的问题已记录并处理。
• 最终提交与验收清单 7 项全部达标后上传。

Execution controls:
- Owner: C；其余角色只按本节交接范围协作或等待，不重复实现。
- Depends on (merge): MR 13, MR 14, MR 15, MR 16, MR 17, MR 18, MR 21, MR 22, MR 23。
- Development order: 可提前准备检查清单，正式验收必须等待所有主线前置及外部证据。
- Repository adaptation: C 负责验证代码和清单；A 接续更新评估/运行报告与 STATUS，B 提供 UI 验收证据。留出集仅由人在外部目录执行一次并返回汇总，agent 永不读其正文/金标。最终上传由人完成；本任务不授权 Devpost 上传或合并。最终 MR 有真实验证脚本与清单变更，不开空 PR。
- Keep as-is (repository): 官方原件、现有公共入口及其他 MR 的文件归属；禁止顺手重构。
- Done when (repository): make check 通过；本 MR 的负向/边界用例通过；所有原文 Done when 有证据或明确阻塞记录。
- Evidence: docs/agent/evidence/MR24.md（新增，实际执行时填写），列提交号、命令、结果、来源哈希、限制；未验收不得标记 done。


## Launch blockers
提交前逐项排除以下情况：
• 测试集预测不足 240 条，或存在重复、遗漏 ID。
• 评分 JSONL 含官方 schema 以外的字段，或未通过 schema 校验。
• 任一已确认的官方裁定未在最终配置中开启。
• 引文不是同一句中的连续原文，或含省略号跨越、拼接片段。
• 正文缺失或哈希不匹配的材料被当作完整正文计算引用有效性。
• 测试集存在人工标签判定或人工修正。
• 留出集参与调参但未披露。
• 趋势统计把缺失方面计为 0、重复材料计算多次，或 product=both 的分数未经区分计入双方。
• 日期未知的材料出现在时间轴上。
• 卡片或趋势分数无法展开原始引文，或 headline、why it matters 超出引文支持的范围。
• confidence 以未经验证的概率形式展示。
• 推理依赖外网，或断网证据只有离线环境变量或关闭 Wi-Fi。
• 运行依赖开发机绝对路径或预先生成的预测缓存，或主办方环境验证未完成。
• 模型名称、revision、哈希或许可证信息缺失；使用 Llama 3.2 时缺少“Built with Llama”标注。
• 评估报告缺少官方评估、数据完整性、吞吐量或成本记录。
Explicitly deferred
以下内容不进入上述 24 个 MR：
• 银标签 LoRA 微调。作为延伸目标时，先用小规模数据跑通训练 → 融合 → 转 GGUF → 加载 → 官方评分；导出走 Hugging Face safetensors 与 llama.cpp 的 convert_hf_to_gguf.py，以小规模转换和加载测试为准。
• 视觉美化。
• SQLite 与额外的 API 服务。
• 跨文档 BM25 检索主线；检索只保留在 MR 19 的 few-shot 实验中。
• 自定义情感标签（favorable / unfavorable / mixed / neutral / insufficient evidence），以及判断对象、影响方向、判断依据、限制条件等字段。
• 自定义事件类型，以及模型抽取的药物、公司、适应症、生物标志物、治疗线次、事件日期等结构化字段。
• 30–50 条人工标注。
• 作为正式成绩的自定义指标：信号精确率和召回率、情感 macro-F1、人工检查的证据支持率。
• 段落级 ID。
• 五折交叉验证；有余力时只作稳定性分析，不替代固定拆分。
• 非英文文本、肺癌以外的场景、A/B 两组以外的产品。
