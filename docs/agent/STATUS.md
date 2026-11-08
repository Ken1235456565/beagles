# STATUS — read at session start, update at session end

Deadline: 2026-11-08 11:00. Timeline: see 24-hour schedule in the execution plan.

## 当前状态（2026-11-08 集成验证）

本节是当前入口；下方 2026-11-07 的阶段、角色和 MR 记录保留为历史。本轮集成交付见 [PR #7](https://github.com/Ken1235456565/hackathon-nov7/pull/7)，代码及后续修复已通过 PR #7 / #8 进入 main（`0c20c40`）。当前真实演练从 `76f6752` 开始，回执完成于仅文档变化后的 `438fe5b`；20 个运行源码哈希与 main 一致。manifest 的 time_cost 与缺字段诊断均已补齐，完整在线流程通过。正式断网仍由人手动隔离／恢复后执行；当前构建不据在线演练宣告离线通过。

| 范围 | 当前事实 | 依据 |
| --- | --- | --- |
| 产品 | Beagle 医学事务简报工作台；Signal-to-Dose 保留比赛名。 | README、docs/UI.md、docs/BRAND.md。 |
| 页面 | Overview / Trends / Evidence library / Review queue / Method & quality。 | src/app/workspace_ui.py、test_streamlit_page.py。 |
| 用户流程 | 任务与时间窗 → 主题／全部信号 → 发声者趋势与原文 → 异议／适用性 → 本地复核 → Markdown／HTML。 | docs/MEDICAL_STORY.md、docs/ARCHITECTURE.md。 |
| 证据问答 | 产品操作问题返回内置帮助；证据问题受范围、具体词项与产品身份约束；无候选不调模型。 | assistant_queries.py、evidence_assistant.py、evidence/ask-beagle-relevance.md。 |
| 本地复核 | 独立账本、版本冲突检查、历史、四项适用性、异议与审阅决定；未认证角色。 | review_ledger.py、test_review_ledger.py。 |
| 正式数据入口 | config/ui_data.json 默认 240 条来源／238 条有凭据的模型结果（188 ok、50 partial）；两个失败项无结果，fixtures 仅测试。 | provenance.py、verified_view.py、test_provenance.py、[来源审计](../reports/data-provenance-audit.md)；保留原冻结批次。 |
| 模型与配置 | SmolLM3-3B Q8_0；默认 BM25 few-shot k=3；voting 默认关闭。 | config/default.json、decisions.md；前端同步不改变抽取配置。 |
| 冻结测试预测 | 240/240；2 个最终 fallback，0.83%；SHA-256 `c071ebf06b16796eac9b5028a2f0470926cff152b86de4ede7fc827fa8356672`。 | MR21 原记录及本地冻结文件；这不是测试集准确率。 |
| 当前在线演练 | 39 条 dev：24 ok / 15 partial / 0 failed / 0 fallback，176 秒；新材料 U-NW-00003 为 partial、0 failed，11 秒；助手真实选择 2.142 秒；组合视图 40/40 来源校验及五页 UI 通过。 | outputs/scratch/offline/query-merge-final-rehearsal-20261108/；[集成证据](evidence/offline-ui-provenance.md)。 |
| 网络关闭验收 | **尚未验证**；上述记录 mode=rehearsal、rehearsal_passed=true、passed=false。 | 外网探测仍可达；按 docs/OFFLINE_DEMO.md 人工隔离后执行。 |

本轮修复后 `make check` 为 856 passed；`make replay-check` 的官方回放评分门槛通过。GitHub Actions 在 job 启动前失败、无日志且拒绝重试（原分支也存在同类失败）；按用户要求在本地执行 CI，不把它记为远端 CI 通过。历史 833／846 项检查和旧回执保持原样；当前证据见 `evidence/offline-ui-provenance.md`。

### 尚待证据的交付项

- 当前构建的人工网络隔离、浏览器网络观察与正式断网回执；脚本的来源衔接和在线功能验证已完成。
- 主办方硬件／运行入口的复现记录，以及比赛截止时区确认；应用显示时区不等于主办方确认。
- MR23 打包、MR24 最终完整验收、外部留出验证和最终上传，须逐项核对实际记录；本轮不宣告完成。
- 新增任意文档导入、认证身份、自动通知或实时监测均未实现；数据规模上限未做基准测试。

### 历史阶段清单（2026-11-07，非当前待办）

- 已建脚手架与官方基准哈希；PubMed 本地恢复记录见 MR02/03。
- 模型 bringup、首次开发评估、模型选择、few-shot／投票实验和最终 240 条预测已分别有下方 MR 证据。
- 模型加载的跨机器实测、外部验证与正式离线／提交验收仍按各自实际记录判断。

## 历史协作基线（2026-11-07）
- 角色入口：tasks/A-pipeline.md（kaining / M1 Max / Claude 1）、tasks/B-ui.md（kaining / M3 Air / Codex）、
  tasks/C-rulings.md（fangyi / M4 Air / Claude 2）。统一流程 WORKFLOW.md，固定接口 CONTRACTS.md。
- CONTRACT-001 已生效（不设负责人确认）；契约测试与 UI fixtures 后续已交付，见当前 CONTRACTS.md；各机权限仍按单机记录核对。
- 共同问题进入 DECISION_QUEUE.md；A 汇总 STATUS、依赖和生效决策，B/C 维护各自任务交付记录。

## MR 计划集成状态
- 已导入Google Docs“要求/计划/mr划分”三个标签全文，revision见sources/manifest.json。
- 已建立9 Batch / 24 MR执行版及三个完整角色入口；这是文档交付，24个功能MR均未据此验收。
- A主责01/03/04/05/06/09/10/11/12/14/15/19/20/21/22/23；B主责16/17/18；C主责02/07/08/13/24。
- 既有脚手架、恢复和拆分状态保留；各MR需逐项核查Done when，不能因已有文件而自动done。
- 原角色分支已改为逐MR独立分支；共享问题写requests/角色-NNN.md，证据写evidence/MRNN.md。
- 原规划待定项后续按逐项证据回填；CONTRACT-001、both 独立分组、周／月趋势和非概率 confidence 已落地。主办方环境／时区等无回执项保持未验证。

## Repository
- GitHub remote configured (2026-11-07): `https://github.com/Ken1235456565/hackathon-nov7` (private).
- Initial scaffold pre-push verification: `make check` — 33 passed（历史数字，不是当前测试数量）。

## 历史角色分配（one agent per module; own branch/worktree）
| Module | Owner (person / machine) | Branch | State |
| --- | --- | --- | --- |
| pipeline (prompt, parse, backends) | kaining / M1 Max / A / Claude 1 | 逐MR分支（见mr-index.json） | 后续交付见 MR 进度与当前证据 |
| rules (rulings 1–10) | fangyi / M4 Air / C / Claude 2 | 逐MR分支（见mr-index.json） | 后续交付见 MR 进度与当前证据 |
| trends / cards | kaining / M3 Air / B / Codex | 逐MR分支（见mr-index.json） | 后续交付见 MR 进度与当前证据 |
| app (Streamlit) | kaining / M3 Air / B / Codex | 逐MR分支（见mr-index.json） | 后续交付见 MR 进度与当前证据 |
| batch / offline / submission | kaining / M1 Max / A | 逐MR分支（见mr-index.json） | 后续交付见 MR 进度与当前证据 |

## MR 进度
- MR01 merged（2026-11-07，main aec9ff5）：待核对项回填、MR-REVIEW-001 入队；证据 evidence/MR01.md。
- MR02 merged（2026-11-07，main d149629）：应用户要求在 M1 Max 执行，独立预审无阻塞；证据 evidence/MR02.md，
  报告 docs/reports/data-integrity.md。待：外部回执（完整 dev 60 ID、留出集 9 条缺失正文 ID）。
- MR03 merged（2026-11-07，main aa9dcb7）：仓库内 1,016 ok / 1 hash_mismatch（U-PM-00790）/ 0 missing + 留出 9 = 1,026；报告第二部分 docs/reports/data-integrity-rehydration.md；请求 A-001（C 在第一部分加链接）。
- MR06 merged（2026-11-07，main 5a0b4dc）：Pydantic 与官方 schema 一致（StrictInt）、s2d.writer、streamlit 已锁定（其他机器 uv sync --locked）、UI fixtures；schema 快照 tests/fixtures/prediction.schema.json。
- MR05 merged（2026-11-07，main 3b33931）：内部记录与句子 ID（python -m s2d.ingest）；DEDUPE-001 已冻结；日期分布 docs/reports/date-distribution.md（全部日期已知，2025-01—2026-10）；请求 A-002（分句器缩写过度切分，交 C / MR 07）。
- MR04 merged（2026-11-07，main 3d300fd）：应用户要求先合并以解除 MR 09 前置；暂定默认 SmolLM3-3B Q8_0；
  Done when 中 M3/M4 Air 内存实测仍阻塞（需操作者运行 load_test.py），不标 done。证据 evidence/MR04.md。
- MR07 已合并（514476a）。
- MR08 closed（2026-11-07；合并 726a023，人工回执 e763dcb）：外部全量核查 holdout 21、full_split_problems 0，
  split_full.json 哈希与 manifest 一致；C-001 → NEARDUP-001 已决定。披露：拆分前无人查看留出样本；拆分后 kaining
  于 2026-11-07 看到留出 21 条整条记录（含金标），MR 24 留出成绩须注明非完全盲测。证据 evidence/MR08.md。
- MR09 merged（2026-11-07，main 7a99727）：单次调用抽取（句子 ID 提示、MR 06 派生 schema 约束、显式错误状态、
  内部记录 <out>.internal.jsonl 含模型/量化/解码/seed）；SmolLM3 真实 5 条 dev 均合法，质量未评估。证据 evidence/MR09.md。
  下一步 A：MR 10 / MR 11（run.py 单写者，合并顺序 10→11）、MR 12。
- MR10 merged（2026-11-07，main 3e81669）：分块阈值冻结为 CHUNK-001（4096 / 256 token，
  模型分词器）；超阈值按整句重叠分块、按条合并、冲突一次裁决；当前语料无超阈值材料。证据 evidence/MR10.md。
  run.py 交 MR 11 接续（合并顺序 10→11）。
- MR11 merged（2026-11-07，main 21e607d）：可续跑批处理 scripts/runs/predict.py
  （pipeline.batch）；冻结 RETRY-001（max_retries 2）、FALLBACK-001（EMPTY ≤ 2%）；真实 dev 39 条中断续跑 39/39，
  M1 Max 1,258 条/小时（无分块）、328 条/小时（含分块样本）。证据 evidence/MR11.md。下一步 A：MR 12。
- MR12 merged（2026-11-07，main 92ae271）：评分段 scripts/runs/score_dev.py（s2d.evaluation），拒绝测试集与未开开关的留出集；
  第 9 小时基线 runs/20261107-183920-lady-PdeMacBook-Pro-eec1c75：score.py composite 0.531，正文 39/39，格式失败 0/39，
  1,208 条/小时。冻结（时区未确认，按 11:00 UTC 排期）：功能冻结 11-08 02:00 EST，最终批处理 02:00–约 05:00 EST。
  优先问题：方面漏检 23、引用定位 14、发言者 6（交 MR 13/14）。证据 evidence/MR12.md。
  下一步：C 开始 MR 13（前置 MR 12 已满足）；A：MR 14（等 MR 13）、MR 21（只依赖 MR 11，可先做）。R3 主办方环境验证仍阻塞。
- MR21 merged（2026-11-07，main d33406e）：scripts/runs/shard.py 按实测吞吐分片、merge_predictions.py 拒绝重复/缺失/哈希不一致/
  被改动的分片。真实测试集同机两片合并 240/240，fallback 3/240（FDA-0008、FDA-0060 schema_invalid，PM-0030 invalid_json，交 MR 14/15），
  runs/20261107-185833-lady-PdeMacBook-Pro-ddcc7b5。最终分片执行等 Batch 5/6 与 02:00 EST 冻结。证据 evidence/MR21.md。
  下一步 A：MR 14（等 C 的 MR 13）；Air 参与推理需先做持续负载测试。
  最终分片执行 done（2026-11-07 22:14–22:43 EST，main 3efe449）：用户选择提前冻结，冻结点 22:14 EST（早于 02:00）。单机 M1 Max 240/240，
  runs/20261107-224258-MacBookPro-3efe449，outputs/predictions/test/20261107-224258-MacBookPro-3efe449.jsonl（sha256 c071ebf0…6672，未提交 git）；
  首轮 13 条 HTTP 500（根因：与 MR 20 评估并发，4 slot 共用 8,192 KV 缓存挤满上下文；重跑时只允许一个客户端）+ 2 条 invalid_json，`--retry-failed` 后剩 NW-0050、PM-0015，fallback 0.83%，submittable true。
  冻结后如改模型/提示词/配置/裁定，此结果作废须重跑。下一步：MR 22/23，然后 C 做 MR 24。
- MR13 merged（2026-11-07，main 3ef01a8；规则代码 1b0ef20 已先随 MR14/18 进入 main）：裁定 1–5、7–9 编码规则 + RULING_n 开关
  （默认全开），10 为硬约束；示例 prompts/examples/rulings.jsonl 仅在 config/mr13-examples.json，不进默认配置。
  M1 Max 开发子集消融（SmolLM3 Q8_0，39/39 正文）：all_on composite 0.558（runs/20261107-185345-lady-PdeMacBook-Pro-1b0ef20）
  vs all_off 0.531；单独有贡献 R5 −0.0143、R7 −0.0076、R2 −0.0065，其余单关无变化；examples 0.6919 为样本内泄漏，不作为结论
  （留给 MR 19）。另修 check_prediction_files 跳过 run.py 的 .internal.jsonl 旁车文件。证据 evidence/MR13.md。
  待 C/人确认：NW-0031 金标（company, efficacy +2）与裁定 9 字面冲突，现按 R9 只作用于 fda_notice/fda_label 处理。
  下一步 A：MR 14（前置 MR 13 已满足）。
- MR14 merged（2026-11-07，main d3ba164）：发言者按来源确定性赋值（news 除外）、fda_event safety span 取反应词、
  not_verbatim 引文在所给句内重新定位（不唯一判失败，有单测）。开发子集 composite 0.558 → 0.6628
  （runs/20261107-195326-lady-PdeMacBook-Pro-0d9a7ad）；speaker 0.5714 → 1.0，span_f1 0.1893 → 0.4492。
  两个提示词变体在 dev 上否决，prompts/system.md 与 MR 13 相同。方面漏检 23 → 22 基本未解决，空方面二次调用（成本约 ×2）待单独决定。
  报告 docs/reports/evaluation.md，证据 evidence/MR14.md。
- MR15 merged（2026-11-07，main 2dd3a8d）：两阶段比选（仅开发侧 39 条，时间上限 90 分钟，实用约 15 分钟）。阶段 1（10 条）
  SmolLM3 0.7311 > Qwen2.5 0.7181 > Ministral 0.7136 > Granite 0.6998；阶段 2（39 条）SmolLM3 0.6628
  （runs/20261107-210109-lady-PdeMacBook-Pro-e33bdf3）vs Qwen2.5 0.565；F16 0.6593、耗时 ×1.38 → 最终 SmolLM3 Q8_0（MODEL-001），
  config/default.json 未变，config/models.json 标 final。CHUNK-001 复核不变（最长 2,433 token）。全部 0 格式失败。
  reasoning on 在 JSON schema 约束下不产生推理 token，无效。runs/20261107-205408-…-8adbbc5 无效（已在证据注明）。
  报告 docs/reports/model-selection.md，证据 evidence/MR15.md。下一步 A：MR 19（few-shot，前置 MR 15 已满足，预算允许时）。
- MR16 done（2026-11-07，实现 c28bb0a，集成 0fd002c，A 补充核查 9736b57；B / M3 Air / Codex）：src/cards/trends.py 按产品 × 方面 × 发言者 × 月聚合，
  缺失方面不计 0、按 dedupe_key 去重、both 独立分组（B-001）、日期未知单列、引文按 MR 07 复验；MR 18 复用 TrendReport。
  M1 Max 复核（2026-11-07）：make check 419 passed，test_trends 7/7。限制：product 由 schema 限定 A/B/both，
  unassigned_product_count 恒 0 为结构保证（负向测试交 B，A-003）。补充核查：语料日期未知为 0，只能合成覆盖；both 在真实 test
  预测（MR21 ddcc7b5，仅结构检查）中 5 个点、未重复计入 A/B；dev 6 条 both 因模型未抽出方面而无点。负向测试 A-003 交 B，不阻塞 done。证据 evidence/MR16.md。
- MR19 merged（2026-11-07，A / M1 Max）：few-shot 三设置开发侧 39 条 none 0.6628 / fixed 0.6452 / BM25 0.7128
  （runs/20261107-21{2526,2826,3057}-lady-PdeMacBook-Pro-fd8e651）→ FEWSHOT-001 默认启用 BM25 k 3（aspect_f1 0.577 → 0.449 为代价）。
  吞吐 982 vs 1,049 条/小时，MR 12 冻结不变（02:00 → 约 05:04 EST）。CI 回放重录、门槛 39/39 0.7128、22/39 0.7322（分覆盖提示词哈希）。
  多机分片需各机有相同本地开发子集正文。证据 evidence/MR19.md。下一步 A：MR 20 投票（条件 MR，需明确授权）或 MR 22/23。
- MR20 merged（2026-11-07，A / M1 Max）：投票实现于 config `voting` 之后，VOTING-001 默认关闭。开发侧 39 条单客户端背靠背：
  1 票 0.7027 / 3 票 0.7156（耗时 ×1.82）/ 5 票 0.7098（×2.99）（runs/20261107-22{4400,4657,5216}-MacBookPro-e545a63），
  增益在温度 0 运行间波动（±0.01，同配置 MR 19 0.7128）内。冻结与最终预测不受影响（default.json 未改）。
  HTTP 500 根因由服务端日志确认：4 slot 共享 8,192 token KV，并发长提示超限；已靠单独重跑补救，配置未改，根因未消除 →
  推理期间服务器同一时间只允许一个客户端。证据 evidence/MR20.md。
- C-001 已决定为 NEARDUP-001（2026-11-07，方案 1）：近重复按 split.NEAR_DUP_GROUPS 显式 ID 组，不设数值阈值；
  MR 19 排除示例自身及其所在组。examples 去泄漏诊断重评增益约 +0.12，与排除方案无关；aspect_f1 下降来自 efficacy 漏检，交 MR 19。
- A-004 / CARDS-NONE-001 done（2026-11-07，B 实现 ff9ccc0，证据 696f156，集成 4e72f73）：去重组优先选有有效引文的成员，
  都无效时回退最小 item_id；signal_type=none 不出卡，CardReport 追加 no_signal_ids，UI 在卡片下方单列计数和 ID，
  不计入证据不足。A 复核：test_cards 新增 4 个测试、test_app_data 新增 2 个，A-004 两个复现在 main 上均已修复，make check 547 passed。
- 文档硬编码路径 done（2026-11-07，A，784b775）：MR16–18 证据改为 `make check UV=uv`；新增 `check_doc_dev_paths`（de052de），
  docs 与根目录 *.md 出现真实 /Users|/home 用户路径时 make check 失败，`DOC_PATH_PENDING` 为空。B 的 card-fix MR 不再处理这三行。
- 负责人确认流程已取消，MR-REVIEW-001、CONTRACT-001 已生效；待人工：主办方硬件、时区、卡片/趋势验收、评审权重。

## Blockers
- Each machine: run `scripts/setup_machine.sh <validation_dir>` (pre-commit hook, read-only official dir,
  local deny rules). Done on `lady-PdeMacBook-Pro` (2026-11-07); other two machines unconfirmed.

## Pending evaluation (filled by /add-ruling, cleared by /eval-dev)
| Item | Switch | Added | Result run |
| --- | --- | --- | --- |

## 历史文档基线验证（初建计划时）
- 三标签全文与revision/哈希保留；1,346个非空来源行已建立覆盖索引。
- make check：文档门禁通过、33项现有测试通过；缺MR、反向依赖、来源漂移负向检查均能拒绝。
- 本轮未运行模型、dev评估、批量预测或离线验收。

## 最新工具分配
- 用户更新：M1 Max / kaining / Claude 1执行A；M3 Air / kaining / Codex执行B；M4 Air / fangyi / Claude 2执行C。
- MR归属、依赖、C串行和A/B受限并行规则保持不变；来源历史快照保持原样。
