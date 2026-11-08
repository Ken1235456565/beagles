# CI 方法（三层）

本文件固化 CI 的做法。维护者：A。层 1、2 在 GitHub 托管的 `ubuntu-latest` 上随每个 PR 和每次推送 main 运行；
层 3 在本地 MacBook 的自托管 runner 上手动或每周运行。三层都只用开发子集；留出集只由仓库外人员打分，
不进入任何 workflow；测试集没有标签，不做门槛。

| 层 | 内容 | 触发 | 运行位置 | 需要模型 | 文件 |
|---|---|---|---|---|---|
| 1 | `make check`（单元测试、文档门禁、锁文件一致） | PR、push main | ubuntu-latest | 否 | `.github/workflows/check.yml` |
| 2 | `make replay-check`：回放固定模型输出 → 全管线 → score.py → 门槛 | PR、push main | ubuntu-latest（同一 job） | 否 | `ci/replay/default.json`、`ci/baseline.json`、`scripts/check/check_gate.py` |
| 3 | live 模型跑开发子集 → score.py → 门槛 | 手动 / 每周一 02:00 UTC | 自托管 runner（MacBook，标签 `dev-model`） | 是 | `.github/workflows/live-eval.yml` |

层 1 验证代码逻辑；层 2 在模型输出不变的前提下验证整条管线（解析、引用校验与重新定位、来源规则、
裁定、评分）没有退步；层 3 验证真实模型的表现，并在提示词或模型配置变化后为层 2 重新录制。

## 层 1：make check

- 环境：Python 3.12（`.python-version`），依赖由 `uv sync --frozen` 按 `uv.lock` 安装（不用 pip / requirements）。
- `make check` 不调用模型、不连本地推理端口、不需要 `data/rehydrated/`。依据：在不含 rehydrated 数据的全新克隆上
  （2026-11-07，main facb9e5）`make check` → 407 passed, 1 skipped。测试数会随 MR 合并增加，文档不写死数字。
- 网络：只有安装依赖一步联网；之后 `make check` 以 `UV_OFFLINE=1` 运行，pytest-socket 只放行回环地址。

## 层 2：回放评分门槛

**原理**：温度 0、seed 0 下基线模型输出是确定的（MR 14：live 与回放逐项一致）。把 `config/default.json`
对应的原始模型输出录成 `ci/replay/default.json`，CI 用它代替模型调用，走 `scripts/runs/predict.py` →
`scripts/runs/score_dev.py`（官方 score.py 原样输出）→ `scripts/check/check_gate.py`。

**正文覆盖决定门槛值**：PubMed 摘要不可再分发（`.gitignore`：rehydrated 文本只留在本地），GitHub runner 上只有
官方 `data/dev_subset.jsonl`：17 条 PubMed 无正文，其方面因无法校验被置空、R2/R4 依赖正文的分支不生效，
分数与完整正文时不同。两种覆盖各自确定，因此 `ci/baseline.json` 按 manifest 的 `text_coverage` 分别给门槛：

| 覆盖 | 场景 | composite_min | 来源 |
|---|---|---|---|
| `22/39 text` | GitHub runner（无 PubMed 正文） | 0.7322 | 回放 ci/replay/default.json，无 data/rehydrated（MR 19 合并） |
| `39/39 text` | 有本地 rehydrated 正文的机器（层 3、本地 `make replay-check`） | 0.7128 | runs/20261107-213057-lady-PdeMacBook-Pro-fd8e651 |

MR 19（FEWSHOT-001）起默认启用 BM25 few-shot，示例池只含有正文的开发条目：有完整正文时 39 条，GitHub runner 上
22 条（PubMed 无正文被跳过），所以两种覆盖的提示词哈希不同。`ci/baseline.json` 的 `prompt_sha256` 对应 39/39，
`prompt_sha256_by_coverage["22/39 text"]` 对应 22/39；门槛 1 按覆盖取对应哈希（`check_gate.expected_prompt`）。
回放录音始终来自完整正文的 live 运行。

`22/39` 的分数**不是成绩**，只用于发现退步；正式数字只来自完整正文的运行目录。

**门槛（全部满足才通过）**：
1. 提示词哈希（`prompt_sha256`，含 system、few-shot、输出 schema）与基线一致；不一致说明回放已失效，
   报错“prompt or output schema changed: replay is stale, re-record it from a live run”，不给分数。
2. 模型文件 sha256 与解码参数与基线一致（换模型同样需要重录）。
3. composite ≥ 该覆盖的 `composite_min` − `tolerance`（0.0005，只为吸收打印舍入；回放是确定的）。
4. 失败率 ≤ 2%（FALLBACK-001）。
5. 覆盖不在基线表里 → 失败（不猜测门槛）。

**分数提高时**：同一个 PR 里更新 `ci/baseline.json` 对应覆盖的 `composite_min`（以及 `source_run`），
让门槛上移，防止后续改动悄悄退回。分数下降的 PR 不能靠下调门槛通过，除非在 PR 中写明原因并经 A 同意。

**命令**：`make replay-check`（输出写到 gitignored 的 `outputs/scratch/replay-check/`，不进 runs/）。

## 层 3：live 模型运行

- runner：仓库 Settings → Actions → Runners → New self-hosted runner → macOS，按页面命令下载并
  `./config.sh --url <仓库地址> --token <页面给出的 token> --labels dev-model`，再 `./svc.sh install && ./svc.sh start`
  装成后台服务。**注册令牌只由人操作**，agent 不输入、不保存。
- runner 机器的前置条件（在 runner 目录的 `.env` 中设置，不进仓库）：
  - `S2D_REHYDRATED_DIR=<本机 rehydrated 目录>`：workflow 把它链接为 `data/rehydrated`；缺失则任务失败。
  - llama-server 已用 `make serve MODEL=...` 在 127.0.0.1:8080 运行；workflow 先查 `/health`，不通则失败，
    不自己下载或启动模型。
- 触发：只有 `workflow_dispatch` 和 `schedule`，**不加 `pull_request`**，避免任何 PR 代码在 MacBook 上执行。
  另在 Settings → Actions → General 把外部贡献者 PR 的 workflow 设为需审批。
- 结果：`make live-check` = predict（llama）→ score_dev → check_gate（`39/39` 门槛）；运行目录作为 artifact 上传，
  不自动提交。要引用的结果由人或 A 按常规流程提交到 `runs/`。

## 重新录制回放（提示词、输出 schema、模型或解码变化后）

1. 本地或层 3 跑一次 live 开发子集（完整正文），确认 composite 与失败率可接受。
2. `make record-replay WORK=<该次 predict 的 work-dir>`：从 internal 记录生成 `ci/replay/default.json`
   （只含原始模型输出，与已提交的预测文件同一级内容；不含正文）。
3. 用新回放在本地跑 `make replay-check` 得到 `39/39` 值，在无 rehydrated 的克隆里得到 `22/39` 值，
   更新 `ci/baseline.json` 的哈希、两档门槛和 `source_run`。
4. 同一个 PR 提交，评审能看到分数变化的依据（运行目录）。

## 分支保护

层 1、2 合入 main 后，在 Settings → Branches（或 Rules → Rulesets）为 main 要求状态检查 `check` 通过。
私有仓库在 GitHub Free 计划下不能启用分支保护 / 规则集（需要 Pro 或公开仓库）；不可用时以“PR 上 check 为绿再合并”
作为约定执行。层 3 不设为必需检查。

## 不在托管 runner 上跑 live 模型的原因

标准 runner 为 2 核 CPU、无 GPU，3B 推理慢；每次需下载数 GB 权重；确定性是在 MacBook（Metal）上验证的，
换到 Linux CPU 后浮点差异可能改变输出，结果无法与已有运行对比；私有仓库长时间运行会耗尽免费额度。

## 实施记录

- 2026-11-07：本文件、层 1–3 的 workflow、门槛脚本与测试在分支 `ci/make-check` 上提交；见对应 PR。

## 当前前端检查范围（2026-11-08）

`make check` 已包含正式来源／逐项模型凭据核验（test_provenance.py），以及五页工作台的加载／关联和 AppTest、主题和趋势范围、修订账本与导出、Beagle 品牌／证据路径、产品问题路由、词项／产品相关性门槛和严格模型响应校验。入口分别为 `test_streamlit_page.py`、`test_ui_data.py`、`test_app_data.py`、`test_workbench.py`、`test_decision_views.py`、`test_review_ledger.py`、`test_briefing_workflow.py`、`test_branding.py`、`test_evidence_path.py`、`test_beagle_workflow.py`、`test_assistant_queries.py` 和 `test_evidence_assistant.py`。

这些快速检查不请求真实模型，也不构成医学语义正确、浏览器网络隔离或主办方环境复现的证明。真实模型和浏览器结果在 `evidence/ask-beagle-relevance.md`；人工隔离步骤在 `docs/OFFLINE_DEMO.md`。前端文档／品牌／本地账本修改不更新官方分数或降低评分门槛；模型／提示词／解码配置变化继续遵守上方重新录制流程。
