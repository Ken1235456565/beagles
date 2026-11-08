# B-ui：离线审核界面与证据卡片

负责人 kaining；电脑 M3 Air；执行 Claude 账号 2；分支 codex/review-ui。
独占新增 src/app/、src/cards/、tests/test_ui*.py、tests/test_cards*.py 和 UI 使用说明 docs/UI.md。
不修改 pipeline、规则、共享契约、依赖与官方文件。所需依赖写本任务文档，由 A 汇总。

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

## 批次 B0：样例先行
- 先核对 Item/Prediction 与 replay fixtures；不等模型下载。
- Streamlit 尚未安装时提出依赖请求，可先实现纯 Python 加载/关联逻辑及测试；不临时 pip install。
- 默认使用 A 交付的 tests/fixtures/ui/；未交付时明确使用现有 replay_items/replay_expected，
  两个路径由参数或配置传入，不改代码也能切换真实文件。
- 输入为主表按 item_id 左连接；Prediction 校验；缺预测、正文缺失、未知日期、both 产品、
  多余/重复 ID、无效记录均有可理解提示，不静默丢失或覆盖。
- 验收：数据加载与连接检查通过，记录现有 fixture 未覆盖的边界并请求 A 补充。

## 批次 B1：可演示 UI
- 原文、signal_type、actionable、五方面与准确 span 高亮；安全转义原文，不把正文当 HTML。
- 增加产品/来源/方面筛选、证据卡片、空状态；基础趋势排除未知日期，both 避免误读重复计数。
- 只读取本地文件，关闭 Streamlit telemetry，不加载外部脚本/字体/服务。
- 暂不做实时推理按钮；后续需求走决策，通过 pipeline 入口调用。
- 验收：make check、页面人工检查；docs/UI.md 写清实际启动命令、路径参数与离线设置。

## 批次 B2：真实结果验收
- A 交付 smoke/dev 预测后核对输入哈希与 item_id，切换文件路径验证，不改数据契约。
- 真实引用高亮、缺失提示与趋势人工检查；第 9 小时检查点前争取完成，延迟如实记录。
- 向 A 交付演示步骤、检查结果、提交和已知限制。
