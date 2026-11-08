# 项目文档索引

更新基线：2026-11-08，当前 Beagle 五页工作台、Ask Beagle 问题路由及正式数据来源门禁。产品名为 Beagle；Signal-to-Dose 保留为比赛与技术项目名。当前文档说明现有行为，历史记录说明当时验证过什么，两者用途不同。

## 产品与演示

| 文档 | 内容 |
| --- | --- |
| [项目入口](../README.md) | 产品定位、快速启动、模型服务与主要限制。 |
| [UI](UI.md) | 五页工作流、筛选、证据与趋势联动、复核、导出和问答行为。 |
| [医疗用户故事](MEDICAL_STORY.md) | 虚构分析师 Maya → 医学负责人 → MSL 的精准场景与三分钟演示。 |
| [品牌](BRAND.md) | Beagle 名称、视觉、证据路径与状态文案。 |
| [架构](ARCHITECTURE.md) | 源码入口、数据流、文件写入边界、问答路由和测试入口。 |
| [离线演示](OFFLINE_DEMO.md) | 真实模型演练、人工网络隔离步骤、回执与验收边界。 |

## 开发与协作

| 文档 | 内容 |
| --- | --- |
| [AGENTS](../AGENTS.md) / [CLAUDE](../CLAUDE.md) | 编程工具共用约束及 Claude 专用入口。 |
| [当前状态](agent/STATUS.md) | 当前实现、冻结产物、待验证项及历史进度。 |
| [接口契约](agent/CONTRACTS.md) | 官方输出、UI 数据装配、问答、复核账本与聚合接口。 |
| [路径映射](agent/PATH_MAP.md) | 计划路径到现有仓库路径的映射及尚未实现项。 |
| [工作流](agent/WORKFLOW.md) / [机器设置](agent/MACHINE_SETUP.md) | 角色分工、共享文件、分支与本机启动。 |
| [决策](agent/decisions.md) / [共同队列](agent/DECISION_QUEUE.md) | 生效决策、依据及实施记录。 |
| [CI](agent/CI.md) | 快速检查、回放评分和真实模型检查的边界。 |
| [规格](agent/SPEC.md) / [MR 计划](agent/MR_PLAN.md) | 原始需求适配、24 个 MR 的依赖和验收标准；完成情况另查 STATUS 与证据。 |
| [规则检查表](rule_checklist.md) | 官方裁定的实现和验证索引。 |

## 证据与历史资料

[当前数据来源审计](reports/data-provenance-audit.md) 记录正式入口的 240 条来源、238 条有模型凭据的结果、两个失败项和逐项校验。原预测、派生统计、模板说明与人工记录的来源分开解释；这份审计由同期真实性核查任务提供。

[验收证据索引](agent/evidence/README.md) 连接当前功能记录及 MR 历史。最近的问答路由、真实模型与在线演练记录见 [ask-beagle-relevance](agent/evidence/ask-beagle-relevance.md)。它对应新增来源门禁之前的构建，不等于当前构建重新推理或系统级断网已通过。来源门禁下的新一轮完整在线演练及本地 CI 见 [断网 UI 集成](agent/evidence/offline-ui-provenance.md)；正式数据入口和逐项模型回执要求见架构页。

[评测报告](reports/evaluation.md)、[模型比选](reports/model-selection.md)、[完整性](reports/data-integrity.md)、[文本恢复](reports/data-integrity-rehydration.md)、[日期分布](reports/date-distribution.md) 和 [负载测试](reports/load-test.md) 均保留原运行的范围与数值。`runs/<id>/` 的报告、`agent/evidence/` 的旧回执、`agent/sources/` 的原文快照及其哈希索引是历史证据，不把旧数字改写成当前构建的成绩。

文档同步不修改官方包、金标、录制响应、冻结预测或已有人工复核记录。新增数据需另建版本化输入／预测对；界面没有任意文件导入功能。
