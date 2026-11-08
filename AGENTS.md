# Beagle / Signal-to-Dose — agent instructions

Shared by every coding tool (Claude Code, Codex, …). Keep under 200 lines; multi-step procedures live in
`.claude/skills/`, module-specific rules in `.claude/rules/`. Maintained by one person.

## 1. Project

Product: **Beagle** (*Follow the evidence.*), a local Medical Affairs launch-briefing workspace.
Signal-to-Dose is the competition/technical name. Current behavior: `docs/UI.md`; architecture:
`docs/ARCHITECTURE.md`; documentation index: `docs/README.md`. Keep historical source snapshots and run receipts intact.

HACK1984 Track 1 (Within3). For each public evidence item about Tagrisso (A) or Rybrevant/Lazcluze (B):
`signal_type`, `actionable`, and five aspects (efficacy, safety, convenience, access_cost, evidence_quality),
each null or `{polarity -2..2, speaker, span}` with a verbatim quote. Spec: `data/official/LABELING_GUIDE.md`
(incl. 10 official rulings), `data/official/README.md`.

- Deliverables: (1) test predictions JSONL, one line per item in `data/official/data/test_inputs.jsonl`;
  (2) code + self-hosted model (name or weights) that runs offline, plus the review UI.
- Scored by `data/official/scoring/score.py`: signal_macro_f1, actionable_f1, aspect_f1, polarity_qwk,
  speaker_accuracy, span_f1, citation_validity; `composite` = plain mean. Judges also weigh usefulness,
  privacy (network off) and cost per 100 items.
- **Submission deadline: 2026-11-08 11:00.** Current phase, owners and blockers: `docs/agent/STATUS.md`.
  Settled decisions: `docs/agent/decisions.md`. Read STATUS.md at session start; A updates it from role handoffs.

## 2. Commands

| Command | What | When |
| --- | --- | --- |
| `make check` | pytest on replayed model responses (no model), schema/field/citation/ID/hash/few-shot/network/path checks; seconds | after **every** code change |
| `make smoke` | 1 real inference via local llama-server (`make serve MODEL=...` first) | after model/prompt changes |
| `make eval-dev` | dev subset → official scorer → `runs/<id>/` | when needed |
| `make predict` | test-set predictions → `outputs/predictions/test/` | when needed |
| `make score PRED=...` | official scorer on a dev-subset prediction file, raw output | as needed |
| `make record` | new recordings → `tests/recordings/_new/` + diff; review the diff, then replace | after model/prompt changes |
| `make runs-summary` | `runs/SUMMARY.md`, grouped by comparability key | after eval runs |

Python: `uv` (3.12), `PYTHONPATH=src` is set by the Makefile. Modules: `src/s2d` (contracts, checks),
`src/cite` (span slicing), `src/rules` (rulings, `RULING_N` switches), `src/pipeline` (prompt, backends, parse, run).

## 3. Constraints

### Hard constraints (machine-checkable; each has a check)
- Scored JSONL contains only official fields; enums, value ranges and comment length (≤20 words) follow
  `data/official/schema/prediction.schema.json` and the Pydantic models in `src/s2d/models.py`.
- Spans are sliced from the source text by character offsets (`src/cite`), within one sentence, exact case,
  no normalization, never an ellipsis.
- Inference and UI make no external network calls; no hard-coded dev-machine paths (`/Users/<name>`,
  `/home/<name>`); runtime paths come from arguments, config or env vars.
- Predictions are produced only by the pipeline; official files match `data/official.sha256` (tag
  `baseline-official`); few-shot examples and test fixtures come only from `data/dev_subset.jsonl`.

### Process conventions
- Scores are the raw output of `score.py`, saved verbatim; never recompute or hand-edit a metric.
- Network downloads and the official PubMed rehydration happen only in `scripts/prepare/`.
- Never write in missing item text yourself. Expected results and recordings are updated via `make record`;
  check the diff and note the reason in the commit.
- Never touch the external validation directory, holdout data or anything outside this repo.

### Semantic requirements (dev-subset evaluation + human spot checks, not checkable by code)
- The quote supports the conclusion; polarity is reasonable; speaker attribution is correct.

## 4. Scope

Out of core scope (copied from 《Signal-to-Dose 最终执行计划》"移出核心范围的内容"; do not build unasked):
- SQLite.
- 跨文档 BM25 检索（仅用于已决定的 few-shot 模式）。当前 Ask Beagle 的确定性词项检索与产品问题路由
  已按后续用户请求实现，不把它当成 BM25、语义检索或自由医学问答。
- 自定义情感标签（favorable / unfavorable / mixed / neutral / insufficient evidence），以及判断对象、影响方向、
  判断依据、限制条件等字段，作者语气与上市影响分开存储的设计。
- 自定义事件类型，以及由模型抽取的药物、公司、适应症、生物标志物、治疗线次、事件日期等结构化记录字段。
  官方 product 元数据、来源日期、来源元数据和去重标记保留为内部字段，供卡片和趋势报告使用，不进入评分 JSONL。
- 30–50 条人工标注。
- 用作正式成绩的自定义指标：信号精确率和召回率、情感 macro-F1、人工检查的证据支持率。方面精确率、召回率等
  可以保留为内部诊断指标；推理耗时继续记录。
- 段落级 ID。
- Deferred (extension goals): silver-label fine-tuning / LoRA on `unlabeled.jsonl`.
- Few-shot, voting/self-consistency and LoRA start **only when a task explicitly asks**, in the order the
  plan gives.
- Stack is fixed (`docs/agent/decisions.md`): ~3B model, Q8_0 GGUF, llama.cpp `llama-server`, JSONL, Streamlit.

## Current UI contracts
- Entry `src/app/streamlit_app.py` delegates to `src/app/workspace_ui.py`; five pages: Overview, Trends,
  Evidence library, Review queue, Method & quality. Defaults come from `config/ui_data.json`, using verified real-model results; replay fixtures are test-only.
- Production result loading requires `s2d.provenance.inspect_run`; reject replay, changed files and fallback rows.
  Recorded inference failures remain missing results. llama.cpp serves SmolLM3 weights, not Meta Llama.
- Frozen inputs/predictions stay read-only. Local reviews write separately to `outputs/review/`, with revisions,
  objections and applicability checks. Local roles are unauthenticated; approval is not medical signoff.
- `both` is a separate trend group; missing aspects stay missing. Clinical eligibility is never inferred from task keywords.
- Ask Beagle routes recognized product questions to built-in help; evidence inspection is deterministic.
  Optional model selection uses loopback 8092; no candidates means no model action. Candidate matches are not verified relevance.
- Pipeline port 8080, optional assistant 8092, offline script owned ports 8091/8599. Runtime and offline claims
  must match saved source hashes and actual receipts; an online rehearsal is not offline acceptance.

## 5. Definition of done
- `make check` passes.
- A change that implements a ruling also updates `docs/rule_checklist.md` (use `/add-ruling`).
- Evaluation results live in their own `runs/<id>/`; cite that directory when reporting an improvement.
- After any prompt, model or config change, old results are not reused as current numbers.

## Skills (`.claude/skills/`)
All skills are auto-usable: `/eval-dev`, `/model-bringup`, `/batch-run`, `/offline-verify`, `/submit-check`,
`/error-analysis`, `/add-ruling`, `/verify`. Tools other than Claude Code: read the SKILL.md and follow it.

## Multi-machine
One agent per module, each on its own branch or git worktree. Interfaces first: Pydantic models in
`src/s2d/models.py` and function signatures are the contract between modules. Runs are per-directory
(`runs/<time>-<host>-<commit>/`), so branches never append to a shared file.

## 文档驱动三机协作
- 统一流程：`docs/agent/WORKFLOW.md`；角色入口：`docs/agent/tasks/A-pipeline.md`、
  `B-ui.md`、`C-rulings.md`。kaining 在 M1 Max 负责 A、M3 Air 负责 B，fangyi 在 M4 Air 负责 C；三个 agent 执行。
- 固定接口见 `docs/agent/CONTRACTS.md`：只用既有官方字段；通过现有 pipeline 调本地模型；
  UI 读取 JSONL 按 item_id 关联；规则沿用 `Item, Prediction -> Prediction`，在解析后、最终校验前调用。
- 只有 A 修改依赖与锁文件，汇总 `docs/agent/deps_requests.md`；B/C 在独立 `docs/agent/requests/角色-NNN.md` 提出请求。
- 共同决策入口 `docs/agent/DECISION_QUEUE.md`；各角色先在独立 `docs/agent/requests/角色-NNN.md` 提交问题，由 A 汇总。
  修改公共接口直接更新 CONTRACTS.md 与对应检查，在 DECISION_QUEUE.md 记结论后生效。
- A 独占共享状态/契约/决策文件写入；C 的 pending evaluation 行交 A 汇总，替代直接编辑 STATUS。
- 开始会话、每批交付后、换阶段前同步 main 并读决策；本机权限见 `docs/agent/MACHINE_SETUP.md`。
- 评估、批量预测、离线验收等长任务按任务需要直接执行，在证据中记录运行目录。

## MR 级强制执行
- 先读 `docs/agent/SPEC.md`、`MR_PLAN.md`、`mr-index.json`；A/B/C入口均含全部24个MR，不只列主责子集。
- C主责按MR02→07→08→13→24顺序；A/B只按清单允许的MR隔离并行，每MR独立codex/Signal-to-Dose-MRNN分支/worktree。
- 同文件单写者交接；每MR自带测试，证据写docs/agent/evidence/MRNN.md；前置和验收未满足不能标完成。
- 三个来源标签全文在docs/agent/sources/，覆盖见SOURCE_COVERAGE.md；按SPEC显式处理旧路径/全dev检查冲突。
- 文档门禁：python3 scripts/check/check_agent_docs.py；技能规范：docs/agent/skills/mr-breakdown/SKILL.md。
