# A-pipeline：模型、推理与集成

负责人 kaining；电脑 M1 Max；执行 Claude 账号 1；分支 codex/pipeline。
范围：src/pipeline/、prompts/、config/、scripts/、Makefile、依赖文件、schema 契约检查和 UI fixture 交付。
共享文件由本分支统一维护；不在 B/C 尚未交付的分支上直接修改它们的模块。

## 执行规则
先读 AGENTS.md、docs/agent/WORKFLOW.md、docs/agent/CONTRACTS.md、
docs/agent/DECISION_QUEUE.md、docs/agent/decisions.md、docs/agent/STATUS.md。
所有文件路径均相对仓库根目录。
遵循 WORKFLOW 的同步、文件归属、决策、分批提交和交付模板。禁止覆盖未提交工作。
当前任务状态不自动代表验收通过；每批记录真实提交、命令与结果。

## 授权边界
本文是执行规范，不自动启动其他角色，也不授权 PR 合并、外部发送、holdout 访问或正式提交。
现有 manual-only 技能继续有效：需要人明确调用对应技能；未调用时记录待授权并继续独立工作。
不得因这份文档自行启动 eval-dev、batch-run、offline-verify、submit-check、正式 predict 或 few-shot/LoRA。

## 临时问题与交付记录
待决问题格式：角色编号、问题、影响、方案、建议、可继续工作、来源提交。
push 后交 A 汇总共同队列；只有生效结论才能改变共享接口。
- 当前批次 / 起始提交 / 分支 / 执行者：待填写。
- 完成项 / 检查 / 产物 / 交付提交：待填写。
- 待做 / 依赖 / 决策请求：待填写。

## 批次 A0：公共基线（不等待模型）
- 核对实际接口，组织两位负责人确认 CONTRACT-001；先进行范围内准备工作。
- 初次建立 Prediction.model_json_schema() 快照检查，提交快照供人工评审；不改变官方文件或旧 expected。
- 为 make check 接入离线 uv lock --check；保持快检不访问外网。
- 汇总 DEP-001，添加 Streamlit 并锁定依赖；按 MACHINE_SETUP 处理本机设置。
- 为 B 交付 tests/fixtures/ui/，输入来自 dev_subset，预测由 replay pipeline 生成；
  记录来源 item_id、输入与输出哈希、生成命令及边界覆盖缺口，不能手写伪造预测。
  缺预测场景可用输入多于预测的派生集合表示；不要求失败 pipeline 伪装成功。
- 验收：make check；快照已评审/待评审如实记录；UI fixture 可加载且来源明确。

## 批次 A1：真实模型最短链路
- 如尚未得到人工 /model-bringup 调用，记录待授权，继续 A0；获得调用后遵循对应 SKILL.md。
- 按约定下载约 3B Q8_0、登记版本哈希、启动 localhost llama-server、执行一条 smoke。
- 验收：真实 JSONL 通过 scripts/check/validate_predictions.py，meta 无失败、计数一致；
  配置完整、原文引用合法。将结果路径和输入哈希交 B，忽略文件通过明确的文件交付方式传递。

## 批次 A2：评估与逐批集成
- 人工明确调用 /eval-dev 后运行技能；基线可先于全部规则完成。
- 每批审核 B/C 提交，协调合并；集成运行 make check；prompt/模型改变后再 smoke。
- 分数只引用 runs/<id>/score_raw.json；记录覆盖率和失败数，不混用旧配置结果。
- C 交付的 prompt 需求由 A 实施并保持 RULING_N 开关行为；未授权 few-shot 不启动。
- A 汇总 C 的 pending evaluation、依赖与决策；更新 STATUS/decisions/CONTRACTS。

## 批次 A3：冻结与交付
- 固定模型、依赖、代码提交和数据版本，记录耗时及每 100 条成本依据。
- 协调 B 真实结果人工演示，C 审查；只有明确人工调用后执行长任务与验收技能。
- 完成标准：检查通过、端到端可运行、真实 UI 可展示、授权验收有证据；未完成项明确报告。
