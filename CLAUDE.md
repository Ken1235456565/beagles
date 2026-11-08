@AGENTS.md

## Claude Code specifics
- Hooks (`.claude/settings.json`): writes to official files, predictions, runs and splits are
  blocked; when blocked, use the pipeline or ask a human — do not work around it via Bash.
- The Stop hook runs `make check`; if it fails, fix the cause.
- Before a commit, `/verify` runs `make check`.

## 当前前端入口
Beagle 五页工作台的说明见 `docs/UI.md`，模块和写入边界见 `docs/ARCHITECTURE.md` 与 `docs/agent/CONTRACTS.md`。
`src/app/streamlit_app.py` 只保留启动入口；实际布局在 `workspace_ui.py`。本地 review 账本独立于冻结预测，
问答分内置产品帮助、确定性检索和显式本地模型选择；历史四页 UI 回执不能当当前构建验收。

## 角色入口
执行指定的 docs/agent/tasks/ 文档；先读 docs/agent/WORKFLOW.md 和 CONTRACTS.md。
临时跨模块问题写本人任务文档，交 A 汇总 DECISION_QUEUE.md；不自行改共享接口。
