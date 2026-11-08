# 依赖请求（A 汇总）

只有 A 编辑本文件及 pyproject.toml、uv.lock；B/C 在requests/角色-NNN.md写请求并 push。
A 在每批集成时处理；阻塞问题立即处理，不必等整点。

| ID | 来源任务/提交 | 包名与版本要求 | 用途与离线影响 | 状态 | 处理提交 |
| --- | --- | --- | --- | --- | --- |
| DEP-001 | B 首批 UI | streamlit>=1.67.0（锁定 1.67.0） | 审核 UI；关闭 telemetry（B 在 .streamlit/config.toml），运行不访问外网 | 已添加，uv lock --check 已接入 make check；其他机器 uv sync --locked | codex/Signal-to-Dose-MR06 |

A 操作：uv add → uv lock --check → make check → 提交两文件；其他机器 uv sync --locked。
冻结后新增依赖需共同决策并重新验证。不要用 pip 临时安装掩盖依赖缺失。
