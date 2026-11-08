# 每台机器开工清单

每机独立执行：M1 Max = kaining / A / Claude 1；M3 Air = kaining / B / Codex；
M4 Air = fangyi / C / Claude 2。角色由对应任务文档确定。本文件仅提供步骤，不修改本机权限。

1. clone 共同仓库，确认 origin、角色分支、AGENTS.md 和本机 Python/uv；uv sync --locked。
2. 人工运行 scripts/setup_machine.sh <validation_dir>；外部验证目录由人提供，agent 不读取它。
   若 .claude/settings.local.json 已存在，脚本退出；人工合并已有配置，不覆盖 holdout 防护。
3. 检查 git config --get core.hooksPath 为 .githooks；本地 hook 不随 clone 自动启用。
4. .gitignore 已包含 .claude/settings.local.json、.venv/、models/、data/rehydrated/；确认未跟踪本机文件。
5. Claude 本机配置合并下面权限；保留原 deny/hooks/sandbox。重启会话并查看有效规则。
   Codex 同样遵循文件归属，但这些 Claude 配置不约束 Codex。
6. make check；A 另核对模型和本地服务。B/C 初期无需模型，可用 replay。
7. 在独立 requests/角色-setup.md 记录已检查项和未完成项；A 汇总 STATUS.md。

## Claude 本机权限建议
所有 Claude 机器合并：
```json
{"permissions":{"ask":["Edit(/src/s2d/models.py)"]}}
```
C（M4 Air / Claude 2）另合并以下 deny；B（M3 Air / Codex）遵循同一文件归属和评审约束，Claude 配置不作用于 Codex：
```json
{"permissions":{"deny":[
  "Edit(/pyproject.toml)", "Edit(/uv.lock)",
  "Bash(uv add *)", "Bash(uv remove *)", "Bash(uv lock *)",
  "Bash(uv pip install *)", "Bash(pip install *)"
]}}
```
B/C 若需运行只读锁检查，交 A 执行或由人精确调整规则；不要绕过 deny。
项目根相对路径使用 / 前缀；deny 优先于 ask/allow。Edit 规则不阻止 Bash 修改，
上述命令模式也不覆盖所有变体；它们是误操作防护，不是完整隔离。
共同契约要求比工具权限更严格：不能通过其他工具绕过，也不能把 ask 提示当作两人确认记录。

参考：[Claude 权限](https://code.claude.com/docs/en/permissions)、
[uv 命令](https://docs.astral.sh/uv/reference/cli/)。
uv sync --locked 遇到过期锁文件应失败而非重写；uv lock --check 只检查一致性，不证明修改权限。

## 当前 Beagle 工作台启动（2026-11-08）

- Python 3.12、`uv sync --frozen` 后，从仓库根目录运行 `uv run --frozen streamlit run src/app/streamlit_app.py --server.address 127.0.0.1 --server.port 8501`。不带应用参数时按 `config/ui_data.json` 打开真实结果视图，无需正在运行的模型；正式结果必须有匹配的本地来源／模型调用凭据，不再默认使用 fixtures。
- 用其他资料时指定 `-- --items <items.jsonl> --predictions <matching.jsonl>`；已知集合可恢复现有本地快照，界面不下载正文。缺少来源、预测或凭据时准备实际匹配产物；正式预测不接受 replay/fallback。无预测时只显示来源，不代用样例，不复制他机虚拟环境或受限数据。
- 可选助手：已有冻结权重与 llama-server 后运行 `scripts/runs/serve_assistant.sh [existing.gguf]`，核验哈希并监听 8092。另一 loopback 地址可在启动 UI 前设置 `S2D_ASSISTANT_URL`。抽取 pipeline 默认 8080，离线脚本自有 8091/8599，注意端口与单客户端占用。
- 本地复核保存在 `outputs/review/`；换输入／预测哈希会进入另一账本。已有记录可能含原文与本地身份标签，机器交接前单独核对实际需要，不把它当冻结预测。
- UI、架构与在线／断网验收分别见 `docs/UI.md`、`docs/ARCHITECTURE.md`、`docs/OFFLINE_DEMO.md`。服务健康和默认样例打开不证明正式断网通过。
