# 固定接口契约

状态：生效；2026-11-08 按当前 Beagle 前端同步。CONTRACT-001 已于 2026-11-07 生效。本文记录现有接口，不把规划或旧验收结果视为当前实现；公共接口变更须同步检查并在 DECISION_QUEUE.md 记录。

## 1. 官方输出与抽取

- 官方规范：`data/official/schema/prediction.schema.json`；共享实现：`src/s2d/models.py`。Prediction 只含 item_id、signal_type、actionable、五方面和可选 comment；展示、人工决定和助手结果不进入评分 JSONL。
- schema 快照已在 `tests/fixtures/prediction.schema.json`，校验见 `tests/test_schema.py`；官方文件只读。快照与录制响应的更新遵循既有审阅流程。
- 单条 CLI：`python -m pipeline.run --items ... --out ...`；后端 llama 或 replay，replay 需 `--recording`；支持 `--config`、`--limit`、`--ids`。默认配置 `config/default.json`，默认服务 loopback 8080。
- 输出为 `<out>`、`<out>.meta.json`、`<out>.internal.jsonl`。内部记录保存处理状态与引用检查，不混入官方字段。可续跑批处理由 `scripts/runs/predict.py` / `src/pipeline/batch.py` 提供。
- CLI 退出或 JSON 合法不等于所有条目成功；检查失败清单、条数、输入／预测哈希、partial/fallback 和 submittable。评测、模型与阈值见 STATUS、decisions 和原运行目录。
- UI 读取已有抽取结果，不自动启动批处理。可选 Ask Beagle 调用属于下述提取选择接口，不生成新 Prediction。

## 2. UI 数据入口

- `src/app/data.py`：`load_ui_data` → `UIData`；`assemble_ui_data(items, predictions, *, issues=())` 按 item_id 以输入为主表左连接；`analysis_inputs(data)` 返回可安全聚合的 InternalRecord / Prediction。
- 缺预测、缺正文、无效 JSON/字段、重复输入或预测 ID、多余预测均显式记录；重复预测不静默取最后一条，歧义 ID 不进入分析输入。
- `src/app/streamlit_app.py` 为启动入口；实际五页渲染与 `parse_paths` 位于 `src/app/workspace_ui.py`。CLI 为 `--items` / `--predictions`；默认路径来自 `config/ui_data.json`，当前是官方 test 输入与 238 条 verified 结果视图。
- fixture 输入派生自 dev_subset，预测由合成响应 replay 经 pipeline 生成，仅用于测试，不再作为正式默认。`tests/conftest.py::ui_fixture_data` 隔离 UI 测试并替换来源门禁；正式加载不存在绕过开关。新 fixture 不借用 holdout/test 文本。
- 已知原集合可加载对应本地 rehydrated 快照；只有身份、元数据与文本哈希通过后才在内存恢复正文。拒绝快照保留原输入并提示。界面不联网恢复或下载正文。
- `product=both` 单列；未知 published 不推断。内部状态保留原标签，当前可见工作区采用英文说明。
- 正式预测还须通过 `src/s2d/provenance.py::inspect_run`：匹配运行清单、原输入／恢复正文、配置／模型、分片和逐条 llama 调用凭据，逐行结果一致且失败项记账明确。replay、篡改、fallback 或缺凭据均拒绝；无预测时只浏览来源。`pipeline/verified_view.py` 另建剔除失败兜底的结果视图，不改原批次。当前 NW-0050 / PM-0015 为无结果的推理失败，视图非完整提交。
- 断网验收组合视图由 `pipeline.offline_view.build_view` 从 dev/new 两批真实输出生成，使用独立 `runs/offline-<attempt>-ui/manifest.json`。分片可显式声明 `items_file/items_sha256`，须与原 `meta.json` 及实际输入哈希一致；每条输入与组合视图逐字段相同，原凭据保持只读。旧同输入分片仍使用原一致性门槛。`ui_model_provenance` 纳入父回执必过项。
- 检查：`test_provenance.py`、`test_ui_data.py`、`test_app_data.py`、`test_streamlit_page.py`、`test_workbench.py`。

## 3. 卡片、趋势与展示范围

- 官方 Item / Prediction → `src/s2d/records.py` 内部记录 → `src/cards/cards.py::generate_cards` / `src/cards/trends.py::aggregate_trends`。CardReport、InsightCard、TrendReport、TrendPoint 是独立展示契约。
- 卡片最多一份去重材料一张；优先保留有有效引文的代表。signal_type=none 单列，不计入证据不足。卡片标题、来源陈述、后续解释和局限分开；confidence 表示单来源证据充分度，不是准确率或概率。
- 趋势按 product × aspect × speaker × week/month 计入复验通过的方面；both 不复制到 A/B，缺方面不填 0，未知日期单列。去重使用既有 dedupe_key，不证明临床事件独立。
- UI 默认周粒度、Last 52 weeks，窗口终点是快照最新发布日期。日期、产品、来源、speaker、任务和搜索组成 scope；speaker 筛选只修改展示副本。Method & quality 使用完整快照。
- 主题候选关键词名单与支持摘要的主题引文门槛分开。趋势固定 −2…+2、n<3 空心、缺期留空；仅比较相邻日历期。覆盖矩阵的颜色代表材料数。
- 检查：`test_cards.py`、`test_trends.py`、`test_workbench.py`、`test_decision_views.py`、`test_briefing_workflow.py`。

## 4. Ask Beagle

- `src/app/assistant_queries.py::route_question(question)` 返回内置 capability 帮助或 evidence 路由；可识别的中英文更多数据、导入、容量、离线与功能问题不调用临床检索或模型。它不是训练出的分类器。
- `src/app/evidence_assistant.py::build_packet(rows, question, *, intent, selected_item_ids, cards, points, scope, max_excerpts)` 只使用调用者给定的过滤后材料；校验来源／预测关联与正文哈希。问题长度 1–2000 字符，max_excerpts 为 1–20，UI 最多取 4 条。
- intent 为 why / contrary / applicability / open。自由问题匹配具体概念和明确产品约束；已选材料只是排序因素。明确 ID／完整标题查找与选中材料的复核快捷问题有专用规则。未知中文内容及未匹配问题无候选，不允许模型操作。
- scored_aspect_quote 遵守 scope 的 aspect / speaker allowlists；source_context 无评分方面、极性或发声者，标为未评估。引文与匹配上下文共享包长度上限。
- scope_hash 绑定问题、意图、选择、筛选、材料／预测快照与检索规则版本。范围变化使旧答失效。候选须展示 selection basis 和 matched terms；词项门槛不声称语义相关性已验证。
- `answer_question(packet, backend=None)` 为确定性模式；显式模型操作使用 `ScopedLlamaBackend`。默认 loopback 8092，可由 S2D_ASSISTANT_URL 配置；禁止外部地址、代理和重定向。
- 模型只能选择包内 evidence ID 与不改字的引文；额外论述、未知 ID、不一致状态被拒，显示回退。不能生成临床建议、重建原抽取未保存的事件理由或自动确认适用性。
- `scripts/runs/serve_assistant.sh [existing.gguf]` 启动前核验冻结权重哈希，固定 8092、单 slot，不下载。`local_model_status` 只查端点状态；不证明真实推理、正确权重或断网。
- 检查：`test_assistant_queries.py`、`test_evidence_assistant.py`、`test_beagle_workflow.py`；实际运行证据见 `evidence/ask-beagle-relevance.md`。

## 5. 本地人工复核与导出

- `src/app/review_ledger.py` 是账本实现；workbench 保留兼容包装。`save_review(path, key, note, *, expected_revision, actor, role)` 以文件锁、原子替换和版本冲突拒绝旧写入；`load_reviews` 读取／迁移，不自动保存。
- `outputs/review/<有效输入SHA前12位>-<预测SHA前12位>.json` 保存独立审阅记录及 history；无预测时文件名后段为 no-results。换输入／预测对不自动迁移旧审阅。冻结字段不得在普通编辑中覆盖。
- 状态：Needs review / In review / Changes requested / Approved / Reviewed；角色 analyst / reviewer 均为本地未认证标签。Approved、Changes requested 及接受／拒绝异议需 reviewer 和理由；有未决缺口的批准另需确认知晓，缺口仍保留。
- 四项适用性 region / population / line / route 使用 Unknown / Supported / Not applicable。非 Unknown 需理由与本记录已有材料引用；引用存在不等于医学充分。
- 新异议重开审阅；附加确切来源语境还需匹配当前和已保存范围，并重置四项适用性。先前决定保留在历史中。接受异议不修改官方输出。
- `briefing_markdown` / `briefing_html` 仅导出显式选择项；approved_only 不包含 Reviewed。引用、局限、未决事项与本地身份说明保留；审计附录默认折叠，HTML 打印隐藏附录。浏览器负责打印／存 PDF，无自动发送。
- 检查：`test_review_ledger.py`、`test_briefing_workflow.py`、`test_beagle_workflow.py`、`test_evidence_path.py`。

## 6. 规则、依赖与文件归属

- 规则签名保持 `Item, Prediction -> Prediction`；`@ruling(N)`、REGISTRY、enabled、switches、apply_rulings 按编号调用。位置在解析后、最终校验前；纯函数，不新增评分字段、不做文件／网络 IO。`test_rulings.py` 与 `docs/rule_checklist.md` 保留逐条验证。
- 依赖以 pyproject.toml / uv.lock 为准，由 A 维护；B/C 请求写独立 requests。`make check` 已接入 `UV_OFFLINE=1 uv lock --check`，不再标记待实现。各机 hook／权限的实际检查单独记录，不能由文件存在推断已部署。
- 原 24 MR 文件归属、完整清单与依赖仍见 MR_PLAN.md、mr-index.json、SPEC.md。后续 UI 扩展按实际功能分支与 evidence 记录，不伪装成原 MR 的历史验收。
- 官方输入、冻结预测、模型、提示词、配置和录制响应的修改继续遵守既有边界。用户要求的本轮文档同步不更改这些运行产物。

## 检查落地状态

| 项目 | 现状与依据 |
| --- | --- |
| 官方 schema 快照、writer、UI fixtures | 已实现；MR06、test_schema.py、tests/fixtures/ui/README.md。 |
| UI 左连接、缺失／重复／多余 ID | 已实现；MR18、test_ui_data.py、test_streamlit_page.py。 |
| 裁定、引用与开关 | 已实现范围见 rule_checklist、MR07/13/14；语义质量仍需评测与人审。 |
| 锁文件一致性 | 已接入 Makefile 的 check。 |
| 五页、证据路径、账本、问答路由 | 代码与上述测试已覆盖；真实交互证据另见 evidence 索引。 |
| 系统级断网、主办方环境、最终上传 | 不由单元测试或在线演练证明，按 STATUS / OFFLINE_DEMO 的实际回执处理。 |
