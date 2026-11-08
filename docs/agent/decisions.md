# Decisions (settled — agents keep to these; propose changes via the AGENTS.md maintainer)

| Date | Decision | Why |
| --- | --- | --- |
| 2026-11-07 | ~3B instruction model | runs on judges' offline hardware; cost per 100 items low |
| 2026-11-07 | GGUF Q8_0 by default | near-fp16 quality at 3B; fits laptop RAM |
| 2026-11-07 | llama.cpp `llama-server` on 127.0.0.1 | self-hosted, offline, OpenAI-compatible API, grammar/JSON support |
| 2026-11-07 | JSONL in/out | matches the official format and scorer |
| 2026-11-07 | Streamlit UI | fast to build; telemetry can be switched off |
| 2026-11-07 | Python 3.12 via uv, Pydantic + JSON Schema | one contract shared by all modules |
| 2026-11-07 | Dev split 39 dev-subset / 21 holdout, stratified by (source, human_reviewed), near-duplicates kept on one side (NW-0008/NW-0031, NW-0046/NW-0057) | holdout stays honest; reprints would leak text |
| 2026-11-07 | Spans re-sliced by offsets; unlocatable span → aspect dropped | invented quotes score 0 on citation_validity |
| 2026-11-07 | Provisional default model: SmolLM3-3B Q8_0 (`ggml-org/SmolLM3-3B-GGUF@4965cb6`), served `-c 8192 --jinja --reasoning off` | only candidate passing `make smoke` unconstrained (MR 04, n=1); Apache-2.0. Winner re-decided in MR 15; runs before this are not comparable |
| 2026-11-07 | Chunking (CHUNK-001): split when the rendered sentence-ID body exceeds 4,096 model tokens; 256-token whole-sentence overlap | ctx 8192 − templated system 1,602 − output 768 leaves 5,822; longest item in the repo is 2,433 tokens, so chunking is a safety net. Re-check in MR 15 |
| 2026-11-07 | Model (MODEL-001, MR 15): final model SmolLM3-3B Q8_0 (ggml-org/SmolLM3-3B-GGUF @ 4965cb60, sha256 8aa8cc74…, llama.cpp cd959bae9); reasoning off; CHUNK-001 re-checked, unchanged | Two-stage dev selection: 39-item composite 0.6628 vs Qwen2.5 0.565; F16 0.6593 at 1.38× time. docs/reports/model-selection.md |
| 2026-11-07 | Few-shot (FEWSHOT-001, MR 19): BM25-retrieved few-shot on by default — `prompt.fewshot_mode` bm25, k 3, example input ≤ 1,800 chars, pool = 39 dev-subset gold items, each item excludes itself and its NEAR_DUP_GROUPS group | Dev 39-item composite: none 0.6628, fixed 0.6452, BM25 0.7128 (aspect_f1 0.5769 → 0.449 traded for signal/actionable/qwk/span). Throughput 1,049 → 982 items/h; MR 12 freeze holds. docs/reports/evaluation.md MR 19 |
| 2026-11-07 | Voting (VOTING-001, MR 20): self-consistency voting implemented behind config `voting` (n, temperature, base_seed), **off** by default | Dev 39-item composite: 1 vote 0.7027, 3 votes 0.7156 (1.82× time), 5 votes 0.7098 (2.99×); gains inside the ±0.01 run-to-run noise of temperature 0 (MR 19 same config 0.7128). docs/reports/evaluation.md MR 20 |

协作契约记录见 DECISION_QUEUE.md；CONTRACT-001 已于 2026-11-07 生效，不再等待负责人确认。

## 人员与设备分配（用户已确认，2026-11-07）

- M1 Max：kaining / Claude 账号 1 / A，模型、推理、评估与集成。
- M3 Air：kaining / Codex / B，UI、卡片、趋势与演示。
- M4 Air：fangyi / Claude 账号 2 / C，规则、引用、自动测试与集成验证；不承担 UI 开发。
- 2026-11-07：取消所有负责人审核/确认流程；契约与决策记录即生效，MR verified 后直接合并。

工具分配于2026-11-07按用户新指令调整：B改为Codex，C改为Claude账号2；A保持Claude账号1。MR分工与顺序不变。

## 前端既有实现记录（2026-11-08 同步）

以下汇总后续用户要求已经实现的行为，不改变原抽取配置、官方 schema 或历史成绩。

| 范围 | 现行行为 | 实施／证据 |
| --- | --- | --- |
| 产品与任务 | Beagle；Medical Affairs 分析师准备可追溯简报；全部信号与三个主题任务并存。 | docs/UI.md、docs/MEDICAL_STORY.md、evidence/reviewable-launch-brief.md。 |
| 趋势与范围 | 默认快照截止的 52 周、周粒度；支持月粒度；both 单列；缺失不填零、仅相邻期比较。 | workspace_ui.py、workbench.py、cards/trends.py、test_decision_views.py。 |
| 人工工作流 | 独立版本账本，不改冻结结果；异议和新附件重开审阅；本地角色无身份认证。 | review_ledger.py、evidence/brief-review-ledger.md。 |
| 证据助手 | 确定性词项检索与可选本地提取选择分离；不生成新临床判断。 | evidence/scoped-evidence-assistant.md、evidence/beagle.md。 |
| 问题相关性 | 功能问题内置帮助；内容问题具体词项／产品门槛，无候选禁用模型；结果称候选。 | c064141、fdcb366、evidence/ask-beagle-relevance.md。 |
| 品牌 | 本地 Beagle 图像与暖白／炭灰／棕色；证据路径可导航，不代表置信度。 | docs/BRAND.md、evidence/beagle.md。 |
| 正式数据入口 | config/ui_data.json 指向 238 条真实结果视图；s2d/provenance.py 核验逐项凭据，两个失败项无结果；fixtures 仅用于隔离测试。 | 当前并行真实性核查实现；原冻结预测保留。 |
| 验收口径 | 在线演练与真实模型成功不等于系统级断网；按实际运行源码哈希和回执解释。 | docs/OFFLINE_DEMO.md。 |
