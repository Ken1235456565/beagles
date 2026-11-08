# Signal-to-Dose agent指南

Nov 7, 2026 · @Kaining Tian

> 原文：`hack1984.docx`（5 页），转为 Markdown 存入仓库。

## 当前实现入口（2026-11-08）

本文件保留原 agent 工作指南。当前产品名为 Beagle，五页工作台入口是 `src/app/streamlit_app.py`，实际渲染在 `src/app/workspace_ui.py`。人工复核账本、证据助手和产品问题路由的接口已在 [CONTRACTS](CONTRACTS.md) 回填；当前行为见 [UI](../UI.md) 与 [架构](../ARCHITECTURE.md)。历史建议路径与“后续落地”措辞不代表这些文件仍未实现，路径现状见 PATH_MAP.md。

## 适用范围与总原则

本指南约束仓库中的编程工具（Claude Code、Codex 等）如何工作，不涉及产品本身的 agent 功能。规则按能否被程序检查分三层落地：

- 可程序判定的硬约束：写成测试、校验脚本、hook 和权限设置，agent 违反时被拦下或检查失败。
- 每次会话都要用到的事实、命令和边界：写进 AGENTS.md。
- 多步骤、按需使用的流程：写成 skills。

说明文件属于上下文，不是强制配置。需要人工确认的事项写成流程约定；引文是否支持结论、情感是否合理等语义要求，由开发集评估和人工抽查确认。

阻止与检测分开处理。hook、权限、沙箱和文件权限各自只拦截特定入口，哈希只负责检测变化，任何一项都不能单独证明文件从未被人为修改。

## 文件布局

agent 相关文件集中在仓库根目录、`.claude/`、`scripts/prepare/`、`runs/` 和 `docs/`；完整开发集与留出金标放在工作区之外的独立验证目录。具体路径按 starter repo 的实际结构调整。

| 路径 | 用途 |
| --- | --- |
| `AGENTS.md` | 主说明，各编程工具共用 |
| `CLAUDE.md` | 一行 `@AGENTS.md` 导入，加 Claude Code 专用补充 |
| `Makefile` | check / smoke / eval-dev / predict / score / record |
| `.claude/settings.json` | hooks 与 permissions |
| `.claude/rules/*.md` | 按路径加载的模块规则 |
| `.claude/skills/*/SKILL.md` | 多步骤流程 |
| `data/official/` | 比赛包原件（不含完整 dev.jsonl）：任务书、指南、裁定、schema、score.py、测试集、unlabeled；只读，按基准哈希核对 |
| `data/dev_subset.jsonl`、`splits/` | 开发子集与划分清单 |
| `scripts/prepare/` | 需要联网的下载与官方允许的文本恢复 |
| `outputs/predictions/` | 流水线生成的预测 |
| `runs/<run_id>/` | 每次运行的 manifest 与 score.py 原始输出 |
| `docs/agent/STATUS.md` | 当前阶段、任务认领、阻塞项 |
| `docs/agent/decisions.md` | 已定决策及理由 |
| `docs/rule_checklist.md` | 规则检查表（执行计划文末附表） |
| 工作区外的验证目录 | 完整 dev.jsonl、留出金标、验证与泄漏扫描脚本 |

Claude Code 新版本可以直接读取 AGENTS.md，但同一路径上已有 CLAUDE.md 时默认只读 CLAUDE.md。在 CLAUDE.md 中用 `@AGENTS.md` 导入，内容只维护一份，也不会被重复读取（[来源](https://code.claude.com/docs/en/claudemd)）。

## AGENTS.md 内容

AGENTS.md 只放五块内容，控制在 200 行以内。这是 Claude Code 文档的建议值，文件越长越占上下文、遵从度越低；多步骤流程和只涉及部分代码的内容移到 skill 或按路径加载的规则（[来源](https://code.claude.com/docs/en/claudemd)）。

1. 项目概要：两项交付物、score.py 七项指标与 composite、提交截止 2026 年 11 月 8 日 11:00，当前阶段见 STATUS.md。
2. 标准命令：`make check` 回放录制的模型响应，不加载模型，秒级完成；`make smoke` 跑 1 条真实推理；`make eval-dev` 跑开发子集；`make predict` 与 `make score` 分开。每次改完代码先跑 `make check`。
3. 硬约束、流程约定与语义要求：见下方片段。
4. 范围边界：直接复制执行计划中“移出核心范围的内容”；few-shot、投票、LoRA 只在任务明确要求时启动，顺序按计划执行；开发集评估、批处理、断网验收等耗时任务只在人工要求时运行。
5. 完成标准：`make check` 通过；涉及裁定时同步更新规则检查表；评估结果写入独立运行目录；提示词、模型或配置变化后不复用旧结果。

第 3 块写入 AGENTS.md 的片段：

```markdown
## 硬约束（可程序判定，均有对应检查）
- 评分 JSONL 只含官方字段；枚举、分值、comment 长度以 JSON Schema 和校验为准
- 引文按字符偏移从原文切片，同句连续，不规范化，不用省略号
- 推理与界面运行时不访问外网；不硬编码开发机路径，运行路径通过参数或配置传入
- 预测只由流水线生成；官方文件与基准哈希一致；few-shot 示例只取自开发子集
## 流程约定
- 分数只取 score.py 原始输出，不重算；联网下载与官方允许的文本恢复只在 scripts/prepare/ 中进行
- 不补写缺失正文；不靠重新录制或修改预期结果让测试通过，预期结果变更交人工确认
## 语义要求（开发集评估 + 人工抽查）
- 引文是否支持结论、情感是否合理、发言者归属是否正确
```

模块级细节放进 `.claude/rules/`。带 `paths` 字段的规则只在 agent 读取匹配文件时加载（[来源](https://code.claude.com/docs/en/claudemd)）：

- `src/cite/**`：引文切片与校验规则。
- `src/trends/**`、`src/cards/**`：product=both 的归属、缺失不计 0、未知日期不进时间轴、重复只计一次、confidence 不表述为概率。
- `app/**`：关闭 Streamlit 的 gatherUsageStats，不引用在线字体和脚本。

## Skills

七个项目级 skill 封装多步骤流程，放在 `.claude/skills/<name>/SKILL.md` 并随仓库提交。目录名或 frontmatter 的 `name` 即斜杠命令，`description` 决定 Claude 何时自动加载；设置 `disable-model-invocation: true` 后，Claude 不能自行调用，只能手动用 `/name` 启动（[来源](https://code.claude.com/docs/en/skills)）。

该字段属于 Claude Code 在 Agent Skills 标准之上的扩展，其他工具不一定遵守。（2026-11-07 起所有 skill 均可自动调用，不再设“仅人工启动”。）SKILL.md 保持精简，脚本和参考资料放在 skill 目录中，并在正文里引用。

| skill | 封装的流程 | 调用 |
| --- | --- | --- |
| eval-dev | 开发子集预测后调用 score.py，原样保存输出到运行目录；正文覆盖范围和不可计算项只写进报告说明，不重算分数 | 自动 |
| error-analysis | 按七项指标拆错，优先查方面漏检、引用定位、发言者归属；只用开发子集 | 自动 |
| add-ruling | 落实一条裁定：实现、快速检查、更新规则检查表，结果标“待评估” | 自动 |
| model-bringup | 新 GGUF 加载测试：记录仓库、revision、sha256、llama.cpp commit、聊天模板与参数，一条样本结构化输出通过后再登记 | 自动 |
| batch-run | 按 ID 断点续跑、重试上限、失败清单、多机合并检查（无重复、无遗漏、全部过 schema） | 自动 |
| offline-verify | 系统层断网验收：pf 或 LuLu 阻断规则、保留 localhost、证据记录 | 自动 |
| submit-check | 按提交清单逐项核对，显式运行 make check，含模型许可与 README | 自动 |

所有 skill 均为自动（不设 `disable-model-invocation`）。add-ruling 示例：

```markdown
---
name: add-ruling
description: 落实 10 条官方裁定中的某一条时使用：实现、加开关、补测试、更新规则检查表
---
1. 从 data/official/ 读取该裁定原文，不凭记忆转述
2. 选定落实方式（编码 / 示例 / 两者结合），代码放 src/rules/，示例放 prompts/examples/
3. 增加开关 RULING_N（默认开启），在 tests/test_rulings.py 加开发子集验证样例
4. 运行 make check，在 docs/rule_checklist.md 填写落实方式、实现位置、验证样例，结果栏标“待评估”
5. 在 STATUS.md 登记待评估项；开关消融由下一次人工启动的 /eval-dev 完成并回填结果
```

## 检查、hooks 与文件保护

`make check` 是秒级的主检查入口；hook、权限、沙箱和文件权限只拦截特定入口，哈希负责检测变化。

`make check` 内容：pytest（回放录制响应）、Pydantic 与 JSON Schema 校验、字段白名单、引文切片比对、ID 集合比对、预测哈希与运行清单一致、官方文件与基准哈希一致、few-shot 示例 ID 属于开发子集、快速测试中的网络限制、开发机路径扫描。规则检查表的“验证样例”列可以直接转成测试用例。

| 对象 | 阻止特定入口 | 检测变化 |
| --- | --- | --- |
| 官方文件（`data/official/`、score.py、schema） | PreToolUse hook 拦截 Edit、Write，并提示改走流水线 | 步骤 1 的基准哈希存入带 tag 的提交（如 `baseline-official`），检查与提交阶段对照核对 |
| 预测文件（`outputs/predictions/`） | 只由流水线生成；同一 hook 拦截 Edit、Write | 输出哈希写入运行清单，提交前核对 |
| 必须禁写的目录 | 设为只读防误写（同一用户可以改回）；`permissions.deny` 的 Edit 规则管内置文件工具，sandbox 的 `filesystem.denyWrite` 管 Bash 及其子进程 | 哈希核对 |

Claude Code 的 sandbox 只包住 shell 命令及其子进程；内置文件工具按 permissions 规则执行，hooks 和本地 MCP 服务运行在 sandbox 之外（[来源](https://code.claude.com/docs/en/sandboxing.md)）。三类入口分别配置；本项目不需要 MCP 服务，不启用即可。

hooks，写在可提交的 `.claude/settings.json`（[来源](https://code.claude.com/docs/en/hooks)）：

- PreToolUse：匹配 `Edit|Write`，拦截写入 `data/official/**`、score.py、官方 schema 和 `outputs/predictions/**`。拦截必须用退出码 2，stderr 中的原因会反馈给 Claude；其他非零退出码不阻止操作。保护类 hook 设 `onFailure: "block"`（v2.1.295 起），脚本缺失、出错或超时时同样拦截。
- Stop：只跑快速检查，显式设置 timeout，并检查 `stop_hook_active` 防止循环；未通过时退出码 2 让 Claude 继续修复。它只提供即时反馈，最终验收由 submit-check、系统层断网运行和独立验证入口完成。

git pre-commit：每台机器单独安装（如设置 `core.hooksPath`）后，对正常本地提交生效。`--no-verify` 可以跳过它，所以 submit-check 中显式运行一次 `make check`。Claude Code 中另有一项补充：会话开始时存在名为 verify 的项目 skill，Claude 会在每次提交前运行它（文档和测试改动除外，v2.1.286 起），可让它调用 `make check`（[来源](https://code.claude.com/docs/en/skills)）。

## 留出集边界

留出集采用操作边界：开发工作区只提供开发子集，留出数据由独立验证入口提供，调优期间不向 agent 暴露。同一用户的进程通常仍能读取工作区外的文件，因此这不属于强隔离。

- 开发工作区：只放开发子集和划分清单（开发子集 ID 加整份划分的哈希）。
- 独立验证目录：完整 dev.jsonl、留出金标和验证脚本放在工作区之外。方案冻结后由人工启动，对冻结的 commit 现场生成留出集预测并调用 score.py。
- 泄漏扫描：冻结前由验证入口扫描 few-shot 文件、测试夹具、运行记录和日志，确认没有夹带留出 ID、原文或标签。
- 结果使用：留出集结果只用于最终验证；如果据此继续修改，需要披露它已参与调参。

## 网络与测试分层

联网按阶段区分：准备阶段需要联网，推理与界面运行路径不访问外网。准备阶段包括下载模型与依赖、按官方允许方式恢复缺失文本，集中在 `scripts/prepare/` 中执行，并记录来源、版本与哈希。

| 检查 | 能证明什么 | 时机 |
| --- | --- | --- |
| 快速测试中的网络限制（如 pytest-socket） | 测试进程内被覆盖的 Python 代码没有通过 socket 访问外网 | 每次 `make check` |
| 系统层断网运行（pf 或 LuLu，保留 localhost） | 包括 llama-server 和 Streamlit 在内的实际推理流程在无外网条件下可以完成 | 17–21 小时断网验收 |

测试按用途分三类：

- 固定回归样例：包括已知错误、边界情况和预期结果，人工确认后入库。
- 模型响应录制：记录模型、提示词、配置和输入哈希，用于验证解析、校验和流程稳定性，不代表预测正确。提示词变化后，旧录制仍可作为解析与校验的回归输入保留。
- 真实效果：通过 smoke 和开发集 score.py 验证。

`make record` 只生成新录制和差异报告，人工审阅后再替换，新输出不自动成为预期结果。路径检查只扫描源码和配置中的开发机路径（如 `/Users/<name>`），用户输入路径和临时目录不受影响。

## 运行记录与可比性

每次运行生成独立目录 `runs/<时间>-<机器>-<commit 短哈希>/`，内含 manifest.json、score.py 原始输出和预测哈希，再由脚本汇总成表。多分支不再共同追加同一份 JSONL，合并时不会冲突。

manifest.json 记录四组字段：

- 代码与配置：commit、提示词哈希、裁定开关、解码参数与 seed。
- 模型与运行时：模型仓库、revision、文件哈希、量化版本、llama.cpp commit、聊天模板及参数。
- 数据与评分：输入文本哈希、划分清单哈希、评分器哈希、样本范围、正文覆盖范围。
- 耗时与成本：完整流程耗时、每 100 条成本及其计算口径。

输入文本、划分清单、评分器三项哈希和正文覆盖范围都一致时，两次成绩才直接比较，汇总表按这四项分组。“当前最优方案”以汇总表为准，agent 报告提升时引用对应的运行目录。

## 多机协作

三台机器上的 agent 通过状态文件、决策记录和固定接口并行推进。

- STATUS.md：对照 24 小时时间表记录当前阶段、任务认领和阻塞项，按人分段；agent 开工先读，收工更新。一个 agent 负责一个模块，各用独立分支或 git worktree。
- decisions.md：记录已定决策（3B 级模型、默认 Q8_0、llama.cpp、JSONL、Streamlit）及理由，agent 据此沿用现有技术栈。
- 接口先行：先定各模块的 Pydantic 模型和函数签名（导入分句 → 推理 → 校验 → 汇总 → 界面），配好固定测试数据，各模块可以并行开发。
- 共享文件维护：AGENTS.md 由一人维护，其他人通过评审提出修改；运行记录按次独立存放。

## 落地顺序

脚手架分三批落地，第一批在 0–2 小时阶段内完成，建议控制在 45 分钟以内。

1. 0–2 小时：AGENTS.md、CLAUDE.md、`make check` 与 `make smoke`、两个 hook、开发工作区与独立验证目录、官方文件基准哈希。
2. 第 9 小时检查点前：eval-dev、model-bringup、add-ruling、运行记录与汇总脚本。
3. 13 小时之后：batch-run、offline-verify、submit-check。

此后按需增补：同一个错误出现第二次时，再把对应规则写进说明文件（[来源](https://code.claude.com/docs/en/claudemd)）。

## 需要留意

以下五项需要提前安排，每项都有对应处理。

| 挑战 | 处理 |
| --- | --- |
| 说明文件变长会降低遵从度 | 主文件保持精简，细节下沉到 rules 和 skills |
| 完整开发集评估耗时较长 | Stop hook 只跑快速检查，评估保持人工启动 |
| 人工步骤增加：差异审阅、独立验证、各机器安装 pre-commit | 集中安排在第 9 小时检查点和冻结节点，并指定负责人 |
| 缺失文本恢复后，输入文本哈希变化，此前成绩不再直接可比 | 恢复工作尽量在步骤 1 内完成 |
| starter repo 的 git 历史若已包含完整 dev.jsonl，工作区副本和历史记录都会暴露留出数据 | 用不含该文件历史的新仓库作为 agent 工作区 |

## 参考

Claude Code 相关说明来自以下官方文档，查阅日期为 2026 年 11 月 7 日；项目规则来自《Signal-to-Dose 最终执行计划》。

- [How Claude remembers your project（CLAUDE.md、AGENTS.md、rules）](https://code.claude.com/docs/en/claudemd)
- [Extend Claude with skills](https://code.claude.com/docs/en/skills)
- [Hooks reference](https://code.claude.com/docs/en/hooks)
- [Configure the sandboxed Bash tool](https://code.claude.com/docs/en/sandboxing.md)


## MR级执行规范补充
三个来源标签完整保留于sources/，24个MR执行清单见MR_PLAN.md，仓库适配与数据边界见SPEC.md。
角色任务入口各含全部24个MR；旧A0/B0/C0描述、角色分支和共享状态写法以WORKFLOW.md最新MR门禁为准。
并行任务按独立MR分支/worktree执行；请求写requests/角色-NNN.md，证据写evidence/MRNN.md，禁止争写任务入口。
check_agent_docs.py已接入make check；文档计划不代表功能实现，也不授权读取外部holdout。
