# 共同决策入口

唯一维护者：kaining（A 集成分支）。不设确认人。此文件通过 Git 同步，不提供实时协同。
提交问题：各角色在requests/A-001.md / B-001.md / C-001.md 并 push，通知 kaining 汇总。
依赖问题也按此路径提交，由 A 汇总 deps_requests.md；不要多人抢写共享文件。

## 分流
模块内部可逆实现和普通报错自行处理；公共接口、跨范围修改、依赖、数据政策、技术栈、
官方语义歧义进入队列。只暂停受影响工作，继续独立批次。

## 状态
待讨论 → 已决定 → 已实施。记录结论即生效；否决/撤回也保留理由。
已决定事项写 decisions.md；涉及接口须同步 CONTRACTS.md，实施后写提交号并通知各机同步。

## CONTRACT-001：三机协作基线
- 状态：已决定（2026-11-07，取消负责人确认流程后生效）；提出日期：2026-11-07。
- 问题：确认 WORKFLOW.md、CONTRACTS.md 和 A/B/C 任务文档作为执行基线。
- 建议：保留现有 pipeline/规则签名，A 独占集成与依赖，B/C 以模块分支交付。
- 影响：三个角色；A/B/C 可先阅读、环境准备、现有接口内开发。
- 最终结论：WORKFLOW.md、CONTRACTS.md 与 A/B/C 任务文档为执行基线。

## 新问题模板
- ID / 提出角色 / 日期 / 状态：
- 来源分支与提交 / 相关文件：
- 问题及阻塞范围：
- 方案、代价与推荐：
- 等待期间可继续任务：
- 最终结论：
- 生效契约版本 / 实施提交 / 同步通知：

## MR-BASELINE-001：来源适配与待冻结项
- 状态：已决定（适配基线）；待冻结数值由负责实施的 MR 按 SPEC 冻结点写入并记录依据，不允许代理隐式填数。
- 已按用户确认保留三机分工；24个MR的职责/顺序见MR_PLAN.md。
- 已存在39/21拆分，完整60条和外部留出检查由人执行；禁止agent重分或解除保护。
- 待冻结：both归属、时间粒度、confidence、卡片单位/提交形式、去重标准、重试上限、分块token阈值/重叠、
  近重复阈值证据、实验预算、功能冻结/批处理/缓冲、主办方硬件/时区、失败预测合法写出政策。
- 冻结时间与取值依据逐项见SPEC原文表；记录结论、日期、理由、实施MR，不允许代理隐式填数。
- 15条人工复核材料分布、拆分前暴露和全量恢复汇总由人提供，不要求agent读取外部目录。

## MR-REVIEW-001：MR Breakdown 评审修订五项
- ID / 提出角色 / 日期 / 状态：MR-REVIEW-001 / A（kaining）/ 2026-11-07 / 已决定。
- 来源分支与提交 / 相关文件：codex/Signal-to-Dose-MR01；SPEC.md“评审修订”R1–R5。
- 问题及阻塞范围：非官方 composite 路径（MR 01/12）；失败兜底未闭合（MR 06/11/24）；主办方验证过晚（MR 04/23）；
  MR 10/11 接口依赖与第 9 小时硬条件（MR 09–12）；MR 13–15 超出时间盒（MR 13–15）。
- 方案、代价与推荐：按 SPEC R1–R5 执行。代价：MR 09 需先冻结 extract_item 接口；第 9 小时检查点条件变严。推荐采纳。
- 最终结论：R1–R5 全部生效（2026-11-07）。
- 生效契约版本 / 实施提交 / 同步通知：待填写。

## DEDUPE-001：重复材料识别标准（MR 05 实施前冻结）
- ID / 提出角色 / 日期 / 状态：DEDUPE-001 / A（kaining）/ 2026-11-07 / 已决定。
- 来源分支 / 相关文件：codex/Signal-to-Dose-MR05；src/s2d/records.py `dedupe_key`。
- 取值依据（仓库内 2,012 条：dev_subset 39、test 240、unlabeled 1,733）：比赛包无去重字段；
  (source, source_id) 无重复；同 text_sha256 只出现在 fda_event（31 组 136 条，安全报告 ID 各不相同，是模板化的不同报告）；
  同标题非 FAERS 条目为同一说明书的不同版本（v10/v11/v12，正文不同）、不同 PMID 或新闻对论文的报道（正文不同）。
- 结论：dedupe_key = fda_event 用 `source:source_id`（每份安全报告单独计）；其他来源用 `source:text_sha256`
  （同来源同正文才算同一材料）。跨来源不合并；标签不同版本不合并。按此标准当前语料重复组 0 个。
- 影响：MR 05 写入内部记录；MR 16 趋势按 dedupe_key 只计一次；不进入评分 JSONL。
- 实施提交：MR 05。

## CHUNK-001：分块阈值与重叠（MR 10 实施前冻结，MR 15 选定模型后复核）
- ID / 提出角色 / 日期 / 状态：CHUNK-001 / A（kaining）/ 2026-11-07 / 已决定。
- 来源分支 / 相关文件：codex/Signal-to-Dose-MR10；config/default.json `chunking`；src/pipeline/chunking.py。
- 取值依据（SmolLM3-3B Q8_0 自带分词器，llama-server /tokenize，`-c 8192`，max_tokens 768）：套模板后的系统提示
  1,602 token；按句子 ID 渲染的正文（`[s000] 句子` 行）在仓库内 2,012 条材料中最长 2,433 token（U-NW-00034），
  dev_subset 最长 2,158（NW-0051），test 最长 2,329（NW-0034），p99 约 2.1–2.3k。
  8,192 − 1,602 − 768 = 5,822 可用于正文；留约 1.7k 给条目头、分块/裁决说明及 MR 13/14 的规则与 few-shot 增量。
- 结论：threshold_tokens = 4096（正文 token ≤ 4096 走 MR 09 单次调用，> 4096 分块）；overlap_tokens = 256
  （向前取整句直到 ≥ 256 token，约 2–3 句，保留跨块的发言者/否定/限定语；新句放不下时缩减重叠）。
  计数对象为渲染后的正文，使用所服务模型的分词器；无分词器的后端（replay）用 UTF-8 字节数 / 3 的高估值。
- 影响：当前语料在此阈值下没有材料分块（分块是上下文安全网）；MR 15 换模型或改上下文时按同一公式复核。
- 实施提交：MR 10。

## RETRY-001：重试上限（MR 11 合并前冻结，第 9 小时复核）
- ID / 提出角色 / 日期 / 状态：RETRY-001 / A（kaining）/ 2026-11-07 / 已决定。
- 来源分支 / 相关文件：codex/Signal-to-Dose-MR11；config/default.json `batch.max_retries`；src/pipeline/batch.py。
- 取值依据：MR 09 真实 5 条 + MR 10 真实 3 条（10 次调用）+ MR 11 真实 dev 39 条 + 分块 3 条，状态 error 均为 0；
  温度 0 下格式失败重试多半复现，重试主要覆盖服务中断、超时、分词端点不可达等瞬时错误；
  MR 11 实测 1,258 条/小时（无分块）、328 条/小时（2/3 分块），每条多 2 次尝试对 240 条测试集的最坏额外耗时
  远小于提交缓冲；与 .claude/skills/batch-run“at most 2 retries”一致。
- 结论：max_retries = 2（每条最多 3 次尝试），只对 status=error 的条目重试；partial 有官方记录，不重试。
  续跑默认不重跑已耗尽的失败条目，修复后用 `--retry-failed` 重跑。
- 实施提交：MR 11。

## FALLBACK-001：兜底比例上限（MR-REVIEW-001 R2 新增数值项，执行位置 MR 11、24）
- ID / 提出角色 / 日期 / 状态：FALLBACK-001 / A（kaining）/ 2026-11-07 / 已决定。
- 来源分支 / 相关文件：codex/Signal-to-Dose-MR11；config/default.json `batch.fallback_max_ratio`；src/pipeline/batch.py。
- 取值依据：R2 规定兜底固定为 score.py 的 EMPTY 记录（MR 06 已冒烟确认合法且得分等同缺失）；
  上述真实试跑失败率 0/50；测试集 240 条，每条 EMPTY 拉低 signal/aspect 指标，故只容忍极少量。
- 结论：fallback_max_ratio = 0.02（兜底条目数 ÷ 本次运行条目数；测试集 ≤ 4 条）。重试耗尽的条目写 EMPTY 并进
  failures.jsonl 以保证 ID 完整；超过上限时 predict.py 退出码 3、meta.submittable=false，先修复或 `--retry-failed`。
- 实施提交：MR 11。MR 24 最终提交前复核。

## NEARDUP-001：近重复判定方式（MR 08 合并时冻结；来源 requests/C-001.md）
- ID / 提出角色 / 日期 / 状态：NEARDUP-001 / C（经 A 汇总）/ 2026-11-07 / 已决定（用户选定方案 1）。
- 来源分支 / 相关文件：codex/Signal-to-Dose-MR08；src/s2d/split.py `NEAR_DUP_GROUPS`；SPEC.md“MR 08 回填”“NEARDUP-001 回填”。
- 取值依据：既有冻结组（NW-0008/NW-0031、NW-0046/NW-0057）无法由仓库内可测文本阈值复现（开发侧词 3-gram Jaccard
  最大 0.303 为不同 FAERS 报告，冻结组 NW-0008/NW-0031 仅 0.112）。对 MR 13 examples 变体做的诊断性重评（score.py，
  分别排除 5 条示例 / 示例 + NW-0031 / 再加 Jaccard ≥ 0.3 的 FDA-0040、FDA-0016）三种集合下相对 all_on 的增益差异 < 0.005，
  方案选择不改变结论；该重评未入 runs/，正式数字由 MR 19 产生。
- 结论：近重复以显式 ID 组冻结，判定方式为“人工判定的同一事件/转载”，不设数值相似度阈值；`NEAR_DUP_GROUPS` 为唯一来源。
  新增或改动分组需新决策。
  NW-0008/NW-0031 分组理由（事后复核，2026-11-07）：两条均为 jnj.com 关于 MARIPOSA 总生存期结果的新闻稿，NW-0031 转述 NW-0008 的疗效结论（金标 efficacy 均为 company/+2），属同一事件重复报道；文本 3-gram Jaccard 0.112，阈值法无法识别。原始分组原因无从考证，如有人知道可随时补充并覆盖此条。
- 影响：MR 08 阈值项关闭；MR 19 评估开发样本时排除示例自身及其所在 `NEAR_DUP_GROUPS` 组的全部条目（无数值阈值可复用）。
- 实施提交：MR 08（分组已在 split.py）；MR 19 按此执行排除。

## CARDS-NONE-001：signal_type="none" 的材料是否出卡（MR 18 最终验收前冻结；来源 requests/A-004.md 问题 2）
- ID / 提出角色 / 日期 / 状态：CARDS-NONE-001 / A（kaining）/ 2026-11-07 / 已决定（用户选定方案 1）。
- 来源分支 / 相关文件：main `e0f8d62`；src/cards/cards.py `generate_cards` / `CardReport`；src/app/streamlit_app.py；tests/test_cards.py。
- 取值依据：现行实现只要有一条有效引文，`signal_type="none"` 的材料也会出卡，UI 卡片区混入“无信号”材料；
  `none` 是官方枚举，规格未禁止，所以这是产品决定，不是正确性修复。选方案 1 的理由：
  1. 两种情况分开统计：none 表示材料里没有信号；“证据不足”表示有信号，但引文支撑不够。MR 17 规定 headline / why it matters
     只写引文支持的内容，无信号条目写不出有实际内容的卡片；两类都放进 `insufficient_evidence_ids`，证据不足的数量会偏高，
     真正需要补引文的条目反而不显眼。
  2. 只增不改：`no_signal_ids` 是新加的字段，评分 JSONL 和趋势（MR 16）不受影响，符合 MR 17“评分 JSONL 不含卡片字段”
     和 MR 18“保持 MR 16、MR 17 输出结构”；改动只涉及 `cards.py` 和 UI。
  3. 条目仍可追溯：不删除，UI 单列数量和 ID，评审可逐条核对。
- 结论：`signal_type="none"` 不生成洞察卡；`CardReport` 新增 `no_signal_ids: tuple[str, ...]`（按 item_id 排序，在去重之后、
  引文复验之前判定），只追加，不改现有字段。MR 18 UI 在卡片区下方单独列出无信号材料的计数和 ID。
- 影响：卡片数减少，无信号材料仍可追溯；`insufficient_evidence_ids` 不再包含 none 材料。
- 实施提交：B ff9ccc0（集成 4e72f73，2026-11-07），A 复核通过（make check 547 passed）。
- 实施：B（MR 17/18 单写者，src/cards/cards.py、tests/test_cards.py、src/app/streamlit_app.py），连同 A-004 问题 1 一起做；
  落地事项：
  - `test_cards.py` 三个断言：none 条目（含有效引文）不出卡；在 `no_signal_ids` 中；不在 `insufficient_evidence_ids` 中。
  - `insufficient_evidence_ids` 计数会下降：检查 UI 及其他用到该计数的代码，由 `tests/test_app_data.py` 覆盖。
  - 官方如对无信号条目另有展示要求，以官方为准，在 `src/app/streamlit_app.py` 调整。

## UI-DOC-20261108：当前前端行为回填

- 状态：已记录既有实现；用户要求按当前前端更新项目文档，不新增功能决策。
- 运行基线：`fdcb366`；同步前文档 HEAD：`f2a4e14`，分支 `codex/beagle-query-relevance`。
- 已同步：Beagle 名称、五页工作流、主题／时间／speaker 范围、both 单列、独立审阅账本、Markdown／HTML 导出、产品帮助路由及词项／产品相关性门槛。
- 同期另一个真实性核查任务新增 config/ui_data.json、s2d/provenance.py 和 pipeline/verified_view.py；正式默认改为有逐项模型凭据的 238 条结果，两个失败项无结果，测试夹具不进入正式页面。文档已随之修订；该实现及其测试不由本文档任务修改。
- 公共入口与实现关系见 CONTRACTS.md、PATH_MAP.md、docs/ARCHITECTURE.md。先前“UI 完全只读”“仅四页”“契约／fixtures 待实现”的描述不再代表当前状态。
- 官方输出字段、冻结预测、模型／提示词／配置和历史评分未改。系统级离线、主办方复现和最终提交不因此获得通过状态。
- 验证记录：evidence/documentation-sync.md。未执行 push、合并或部署。

## OFFLINE-UI-PROVENANCE-20261108：断网临时视图接正式来源校验

- 用户已授权补齐脚本、合并并验证 main，随后仅提供人工断网操作说明。
- `pipeline.offline_view` 组合本次 dev/new 真实流水线结果，保留两批原始输入、meta 和逐项调用凭据；显式分片输入绑定补入 CONTRACTS，并有篡改／replay／缺失凭据负向检查。
- 正式预测、模型、提示词、默认推理配置和历史分数不变；本次不重新生成 240 条提交文件。
- 系统断网由人手动实施／恢复。在线 rehearsal 与 make check 不能充当新构建断网通过证据。
