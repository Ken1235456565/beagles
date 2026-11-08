# 原文路径 → 仓库路径

原文快照不修改，执行版路径按以下映射。2026-11-08 重新核对实际文件；“已有”仅表示文件已存在，不替代该 MR 的验收证据。

| 原文 | 执行路径 | 状态 |
| --- | --- | --- |
| docs/rule-checklist.md | docs/rule_checklist.md | 已有/增强 |
| src/signal_to_dose/integrity.py | src/s2d/integrity.py | 已有；复用现有模块 |
| src/signal_to_dose/rehydration.py | src/s2d/rehydration.py | 已有；复用现有模块 |
| src/signal_to_dose/ingest.py | src/s2d/ingest.py | 已有；复用现有模块 |
| src/signal_to_dose/records.py | src/s2d/records.py | 已有；复用现有模块 |
| src/signal_to_dose/schema.py | src/s2d/models.py | 已有/增强 |
| src/signal_to_dose/writer.py | src/s2d/writer.py | 已有；复用现有模块 |
| src/signal_to_dose/citations.py | src/cite/slice.py | 已有/增强 |
| src/signal_to_dose/split.py | src/s2d/split.py | 已有；复用现有模块 |
| src/signal_to_dose/llm_client.py | src/pipeline/backends.py | 已有/增强 |
| src/signal_to_dose/extract.py | src/pipeline/parse.py | 已有/增强 |
| src/signal_to_dose/chunking.py | src/pipeline/chunking.py | 已有；复用现有模块 |
| src/signal_to_dose/batch.py | src/pipeline/batch.py | 已有；复用现有模块 |
| src/signal_to_dose/evaluation.py | src/s2d/evaluation.py | 已有；复用现有模块 |
| src/signal_to_dose/rulings.py | src/rules/__init__.py | 已有/增强 |
| src/signal_to_dose/trends.py | src/cards/trends.py | 已有；复用现有模块 |
| src/signal_to_dose/cards.py | src/cards/cards.py | 已有；复用现有模块 |
| src/signal_to_dose/fewshot.py | src/pipeline/fewshot.py | 已有；复用现有模块 |
| src/signal_to_dose/voting.py | src/pipeline/voting.py | 已有；复用现有模块 |
| configs/models.yaml | config/models.json | 已有；复用现有模块 |
| configs/offline.env | config/offline.env | 已有；复用现有模块 |
| prompts/extract.md | prompts/system.md | 已有/增强 |
| prompts/examples/rulings.jsonl | prompts/examples/rulings.jsonl | 已有；复用现有模块 |
| app/streamlit_app.py | src/app/streamlit_app.py | 已有；复用现有模块 |
| data/splits/dev_holdout.json | splits/split_manifest.json | 已有/增强 |
| scripts/rehydrate_and_classify.py | scripts/prepare/rehydrate_and_classify.py | 已有；复用现有模块 |
| scripts/load_test.py | scripts/prepare/load_test.py | 已有；复用现有模块 |
| scripts/check_package.py | scripts/check/check_package.py | 已有；复用现有模块 |
| scripts/predict.py | scripts/runs/predict.py | 已有；复用现有模块 |
| scripts/score_dev.py | scripts/runs/score_dev.py | 已有；复用现有模块 |
| scripts/compare_models.py | scripts/runs/compare_models.py | 已有；复用现有模块 |
| scripts/shard.py | scripts/runs/shard.py | 已有；复用现有模块 |
| scripts/merge_predictions.py | scripts/runs/merge_predictions.py | 已有；复用现有模块 |
| scripts/run_offline.sh | scripts/check/run_offline.sh | 已有；复用现有模块 |
| scripts/final_checks.py | scripts/check/final_checks.py | 尚未实现；仍为计划路径 |
| docs/spec.md | docs/agent/SPEC.md | 已有/增强 |
| requirements.txt | pyproject.toml 与 uv.lock | 已有；复用现有模块 |
| dev.jsonl | data/dev_subset.jsonl | 已有/增强 |
| tools/rehydrate.py | data/official/tools/rehydrate.py | 已有，只调用 |

完整dev.jsonl不是data/dev_subset.jsonl的等价替代；前者60条由人外部核查，后者39条是agent唯一金标来源。原文替换后的60条要求按SPEC组合回执实现。

## 当前前端扩展路径（2026-11-08）

| 路径 | 用途 |
| --- | --- |
| src/app/streamlit_app.py → src/app/workspace_ui.py | 稳定启动入口 → 当前五页布局与操作。 |
| src/app/data.py、workbench.py、decision_views.py | 加载／关联、范围／主题／图表、判断与来源展示（均位于 src/app/）。 |
| src/app/assistant_queries.py、evidence_assistant.py | 产品问题路由与有范围的证据检索／本地选择（均位于 src/app/）。 |
| src/app/review_ledger.py | 审阅修订、异议、适用性、决定与 Markdown／HTML 导出。 |
| src/app/branding.py、evidence_path.py、assets/beagle.png | 本地品牌与证据路径（均位于 src/app/）。 |
| scripts/runs/serve_assistant.sh | 可选单 slot 8092 模型服务，启动前核验权重。 |
| config/ui_data.json、src/s2d/provenance.py、src/pipeline/verified_view.py | 正式默认数据、逐项模型凭据核验、排除失败兜底的展示视图。 |
| outputs/review/ | 输入／预测哈希绑定的本地账本与锁文件；不是评分预测。 |
| docs/UI.md、MEDICAL_STORY.md、BRAND.md、ARCHITECTURE.md | 当前产品、演示、品牌与架构说明（均位于 docs/）。 |

`src/trends/` 和根目录 `app/` 不是当前模块位置；聚合位于 `src/cards/`，UI 位于 `src/app/`。`scripts/check/final_checks.py` 目前不存在，不能把原计划路径写成可执行命令；最终验收按已实现的脚本、技能及实际回执核对。
