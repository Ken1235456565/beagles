# C-rulings：官方规则、引用校验与验证

负责人 fangyi；电脑 M4 Air；执行 Codex；分支 codex/rulings。
范围 src/rules/、必要的 src/cite/、tests/test_rulings.py、tests/test_cite.py、docs/rule_checklist.md。
不修改 pipeline、prompt、依赖、官方文件或现有测试期望；共享文件变更交 A。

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

## 批次 C0：规则核对
- 阅读官方 LABELING_GUIDE 的十条 ruling 和 .claude/skills/add-ruling/SKILL.md；遵循技能。
- 核对已有 apply_rulings 调用位置和 RuleFn；沿用现有接口，不创建另一个返回 tuple 的接口。
- 与 A 在契约中确认；按规则判断代码/提示词/两者实现方式，不做缺乏证据的语义硬修正。
- 更新 rule_checklist 的真实缺口；prompt 需求写在本任务文档交 A。

## 批次 C1：逐条交付
- 规则纯函数，按 @ruling(N) 注册并导入，保留 RULING_N 开关；不增加评分字段。
- 每条规则用 dev_subset 来源条目验证，记录来源；覆盖启用/禁用、schema 合法、引用仍来自原文。
- 修改引用逻辑时保留精确大小写和单句切片约束；不能伪造正文或编辑 expected 掩盖失败。
- 每批 make check；清单标记实现位置、验证样例、待评估。
- add-ruling 要求的 STATUS pending 行写在本任务交付记录，由 A 汇总，避免共同文件冲突。
- 不启动评估；A 在人工授权的后续 eval-dev 中填写结果。

## 设备与验证分工
- 本机负责 replay 自动测试、规则与引用检查，不需要加载模型，不承担 UI 开发。
- 真实模型 smoke/dev 评估由 A 在 M1 Max 执行；本机核查结果、输入哈希、失败项和测试证据。
- UI 功能由 B 开发；本机可以审查引用正确性，发现问题交 B/A 修复。

## 批次 C2：集成审查
- A 合并后同步最新 main，复查规则加载、开关、引用和 pipeline 校验兼容。
- 核查 B 的引用展示遵守契约；跨文件问题提交请求，不直接越权修改。
- 报告每条 ruling 状态、未评估项和失败证据；不把代码测试通过称为指标提升。
