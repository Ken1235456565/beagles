# 三机协作流程（统一执行入口）

人员分工：kaining（A pipeline、B UI、集成与依赖），fangyi（C rules 与测试）。不设负责人审核或确认环节。
三台电脑、三个 agent 使用同一远程：https://github.com/Ken1235456565/hackathon-nov7 。
设备分配固定如下；不需要自动代理调度。

| 电脑 | 负责人 / 工具 | 执行文档 | 主要职责 |
| --- | --- | --- | --- |
| M1 Max | kaining / Claude 账号 1 | tasks/A-pipeline.md | 模型、推理、评估、依赖与集成 |
| M3 Air | kaining / Codex | tasks/B-ui.md | Streamlit、卡片、趋势与演示 |
| M4 Air | fangyi / Claude 账号 2 | tasks/C-rulings.md | 规则、引用校验、自动测试与集成验证 |

M4 Air 的 make check 使用 replay，不加载模型。真实 smoke/dev 评估主要在 M1 Max 执行；
C 产出测试证据，不承担 UI 开发。模型实际运行能力仍由 A 的 bringup 验证。

## 当前产品与文档入口（2026-11-08）

当前产品为 Beagle 五页简报工作台；最新 UI 与问答扩展不在原 24 MR 清单中自动重编号。工作前先查 [STATUS](STATUS.md)、[CONTRACTS](CONTRACTS.md)、[产品说明](../UI.md) 与 [架构](../ARCHITECTURE.md)，按实际源码和对应 evidence 接续。历史 MRNN 证据只证明其记录的构建，不能沿用为新 UI 的验收。

“只读 UI”现在指原输入和冻结预测不被写回；Review queue 会写独立本地账本，Ask Beagle 可在显式操作后请求本地 8092 提取选择器。它们均不改变 pipeline 的预测。系统级断网、主办方复现与提交仍须独立回执。

## 如何调用
- A：执行 `docs/agent/tasks/A-pipeline.md`。
- B：执行 `docs/agent/tasks/B-ui.md`。
- C：执行 `docs/agent/tasks/C-rulings.md`。
每份任务都继承本文件、AGENTS.md、CONTRACTS.md 和生效决策。无需重新粘贴流程。
“执行文档”启动该角色的工作，包括所需的评估、批量预测和离线验收。

## 首次开工（约 15 分钟）
1. 阅读 AGENTS.md、STATUS.md、CONTRACTS.md、DECISION_QUEUE.md、decisions.md。
2. CONTRACTS.md 即生效契约；改公共接口时直接更新契约与对应检查，并在 DECISION_QUEUE.md 记结论。
3. 各机独立 clone，提交本地已有工作后，`git fetch origin`，从最新 main 创建角色分支：
   每个 MR 独立使用 `codex/Signal-to-Dose-MRNN` 分支与 worktree。
   旧角色分支仅用于导航；不得将多个并行 MR 堆在一个工作目录。
4. 按 MACHINE_SETUP.md 完成本机设置。不要同步 .venv、模型或本地权限文件。
5. MR证据文档记录实际分支、起始提交号、执行者和当前批次。

## 每批工作循环
1. 开始会话、每批交付后、进入下一阶段前：先保存并提交本角色工作，再 fetch，
   在对应 MR 分支 merge origin/main，检查共同决策和接口版本；不 reset、不覆盖他人改动。
2. 在文件归属内完成一个可验收批次；普通内部报错自行修复。
3. 公共接口、依赖、数据政策、技术栈或跨角色文件修改进入决策流程；继续不受影响的工作。
4. 运行任务要求的检查；提交、push 自己的分支；在 docs/agent/evidence/MRNN.md 记录交付（单写者）。
5. MR 达到 verified（Done when 证据齐全、make check 通过）后快进合并到 main，合并后在 main 运行 make check。
   不强推、不绕过 hook。接口变更合并后通知其他机器同步。
6. Git 不提供实时通知；同步检查点和人工通知仍然必要。

## 决策与共享文件写入
- 共同入口：DECISION_QUEUE.md。kaining 唯一编辑队列、STATUS.md、CONTRACTS.md、
  decisions.md、deps_requests.md；fangyi 在独立 requests/C-NNN.md 记录请求，由 kaining 汇总。
- A/B 同属 kaining，仍只由 A 的集成分支改共享文件；B/C 各自在 requests/角色-NNN.md 交付请求，C 在 MR 证据中交付待评估行。
- 修改公共契约：更新 CONTRACTS.md 与对应检查，在队列记录结论与实施提交，不需要额外确认。
- 分支上的请求只有 push 后才可被其他机器发现；不要求先合并才能讨论。
- 决策生效后更新契约或任务，再写 settled decisions；队列记录实施提交。

## MR 执行门禁（取代旧 A0/B0/C0 批次）
唯一执行清单为 MR_PLAN.md、mr-index.json 和 SPEC.md。三个角色入口各自包含全部24个MR。
C：02→07→08→13→24 严格顺序；A：04/06与数据线可并行，10/11、13/14仅隔离开发后顺序集成；
B：16/17可并行，18等待两者。完整合并依赖见 mr-index.json，不能仅按编号或旧批次盲目推进。

每个 MR 的状态：planned → ready → in_progress → verified → merged；
可选19/20可为skipped_optional；等待证据为blocked。不得把草稿、已有骨架或文档编写标记为功能完成。
ready要求开发前置与决策满足；verified要求Done when证据齐全；merged必须有实际合并提交。
合并前自检：文件范围、来源条款覆盖、make check、负向/边界测试、前置合并提交与证据。
文档一致性命令：`python3 scripts/check/check_agent_docs.py`。
分支推送和合并按实际用户授权执行；本文不授予额外权限。

跨角色共享文件由MR主责发起单写者交接，记录交接提交号、文件、接收者；不同时改一个worktree。
MR13：C规则→A提示词→C验证；MR14：A编排/提示词与C引用接续；MR24：C验证与A报告接续。
任何接口变更记入共同决策文档。

## 阶段依赖与验收
| 阶段 | A | B | C | 退出条件 |
| --- | --- | --- | --- | --- |
| 接口基线 | 核对入口、准备 UI fixtures | 明确展示需求 | 核对现有规则接口 | 契约提交已在 main |
| 并行首批 | 模型 bringup、单条 smoke | replay 样例 UI | ruling 清单、首批规则 | 单条真实预测可校验、UI 可展示 |
| 集成与评估 | 合并规则、eval-dev | 接真实预测、筛选与趋势 | 分批规则、引用校验 | make check 通过、真实结果 UI 人工检查 |
| 冻结与交付 | 配置和耗时记录、协调提交 | 演示与启动说明 | 审查和缺口报告 | 离线验收与提交检查完成 |
模型下载和规则开发不阻塞 UI 样例开发；首轮基线评估不必等十条规则完成。
Hour-9 是原计划检查点，不因重启代理而重新计时；截止时间见 STATUS.md。

## 交付记录模板（写在 docs/agent/evidence/MRNN.md）
- 批次 / 状态 / 起始 main 提交 / 交付提交或 PR：
- 改动文件与行为：
- 检查命令、结果、产物相对路径：
- 已完成 / 待做 / 请求 ID / 集成依赖：
- 失败或限制：如实记录，不把待检查写成通过。

原文、逐行覆盖、技能与路径适配见 sources/README.md、SOURCE_COVERAGE.md、skills/mr-breakdown/SKILL.md、PATH_MAP.md。
