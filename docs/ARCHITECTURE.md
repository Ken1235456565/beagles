# Beagle 当前架构

本页对应 2026-11-08 的五页 Streamlit 工作台。评分抽取与交互复核共享官方模型契约，但产物分别保存；产品展示没有新增官方预测字段。

## 数据流与模块

```text
版本化 Item JSONL → pipeline/run.py 或 pipeline/batch.py → Prediction JSONL
                         ↓                                  ↓
                 meta / internal / run manifest       app/data.py
                                                        ↓
本地 rehydrated 快照 → 身份、元数据、正文哈希校验 → UIData / UIRecord
                                                        ↓
                         workspace_ui.py：任务、日期、产品、来源、speaker、搜索
                            ↓              ↓                 ↓
                       cards/cards.py   cards/trends.py   evidence_assistant.py
                            ↓              ↓                 ↑
                         概览／证据     趋势点／引文     assistant_queries.py 路由
                            ↓                                ↓
                     review_ledger.py               内置帮助／检索／本地选择器
                            ↓
                 outputs/review/ 版本记录 → Markdown / HTML 简报
```

| 位置 | 当前职责 |
| --- | --- |
| `src/app/streamlit_app.py` | Streamlit 启动入口；导入 `parse_paths` 和 `render`。 |
| `src/app/workspace_ui.py` | 五页布局、范围筛选、页面跳转、问答操作、复核表单与运行回执展示。 |
| `config/ui_data.json` | 正式默认输入与 verified 结果视图路径；不再默认加载测试夹具。 |
| `src/s2d/provenance.py` / `src/pipeline/verified_view.py` | 校验来源／运行／逐项模型调用，导出排除失败兜底的真实结果视图。 |
| `src/app/data.py` | JSONL 读取、输入主表左连接、错误与重复 ID 提示、已知快照恢复及聚合输入。 |
| `src/app/workbench.py` | 三主题候选门槛、speaker 展示副本、图表与相邻期比较、manifest 哈希匹配。 |
| `src/app/decision_views.py` | 判断依据、来源归属与获取信息、证据覆盖矩阵、发声者分面及发布日时间线。 |
| `src/app/branding.py` / `src/app/assets/beagle.png` | 本地品牌资源、页首、助手标识和状态展示。 |
| `src/app/evidence_path.py` | Finding → Quotations → Source materials → Human review 的导航对象与计数。 |
| `src/app/assistant_queries.py` | 中英文产品操作问题的确定性路由与内置能力说明。 |
| `src/app/evidence_assistant.py` | 范围绑定的提取包、词项与产品约束、可选本地模型选择及严格响应校验。 |
| `src/app/review_ledger.py` | 本地身份标签、修订冲突检查、版本历史、异议／适用性／决定、附件与导出。 |
| `src/cards/cards.py` / `src/cards/trends.py` | 复验方面引文、按既有 source-key 去重、卡片与趋势报告；不修改预测。 |
| `src/s2d/` / `src/cite/` / `src/rules/` / `src/pipeline/` | 官方契约、内部记录、逐字引文、裁定、抽取与批处理。 |

## 输入和展示范围

CLI 参数为 `--items` 和 `--predictions`，默认值来自 `config/ui_data.json`：官方 240 条输入与 `outputs/predictions/verified/20261108-verified-model-results.jsonl`。该视图只保留 238 条有模型凭据的结果（188 ok、50 partial）；NW-0050 和 PM-0015 保留原材料并显示推理失败，无结果，不用空白兜底代替。测试 fixtures 只用于自动化检查，正式界面拒绝 replay 预测。只有支持的原输入集合路径会自动查找对应 `data/rehydrated/` 快照；拒绝的快照不会替换原输入。缺失、无效、重复及多余预测均显式报告；用于卡片和趋势的输入排除不可安全关联的 ID。

`Briefing task` 选择全部信号或给药、生存、管理主题。关键词候选名单与主题引文门槛分开计算。默认 52 周窗口以快照最新有效发布日期为终点；周／月、来源、speaker、搜索等共同组成当前 scope。speaker 筛选只遮罩展示副本里的方面贡献，完整冻结标签仍可审计。`Method & quality` 的质量数字覆盖全快照。

趋势按 product × aspect × speaker × period 聚合有效方面分数；`both` 单列，缺方面不填零，未知日期单列。去重采用内部 `dedupe_key`，并不识别独立临床事件。图点显示 n 与分布，缺失期断开；变化仅和相邻日历期比较。覆盖矩阵计数代表有精确引文的材料数量。

## 正式结果来源门禁

`workspace_ui.verify_loaded_predictions` 在分析渲染前调用 `s2d.provenance.inspect_run(repo, predictions, inputs)`。它核对 `runs/<prediction-stem>/manifest.json`、原始与恢复输入、每条正文哈希、model/config/prompt/rulings 绑定、分片及 internal 回执哈希、逐条模型调用与输出、失败 ID 记账和引文合法性。缺少回执、回放、篡改、不完整来源或未解释的缺结果会停止分析；通过表示本地来源与执行记录相符，不表示临床结论正确。

`pipeline.verified_view.export_view` 从经过核验的历史批次另建只含成功／partial 结果的文件与 manifest，排除失败 EMPTY 行并保留 parent_run。原冻结提交文件不被改写。此视图不是完整提交文件，失败项仍须按比赛输出规则单独处理。

当前默认结果缺失时界面保留来源且不自动代用 fixtures；对其他输入省略预测也只读来源。正式显示预测需要本地完整正文与逐项调用回执。测试中的 `ui_fixture_data` 明确隔离数据、账本和真实性测试替身，生产没有同名绕过开关。

## 三条问答路径

1. 可识别的产品能力、更多数据、格式导入、容量或离线问题：返回内置说明，不检索临床材料、不调模型。
2. 证据问题：在当前 scope 构建 bounded packet。自由问题须满足具体词项与产品约束；选择材料本身不能绕过相关性门槛。未匹配时不提供候选，模型按钮禁用。
3. 显式本地模型操作：仅向 loopback 选择器发送包内提取，接受受约束的 ID 选择；未知 ID、改字引文和额外自由论述被拒绝。失败时明确回退到确定性结果。

包绑定问题、意图、筛选、选择、来源／预测与检索规则版本；改变范围会使旧答失效。`source_context` 没有已评分 aspect、polarity 或 speaker。词项匹配是保守检索门槛，不是语义相关性评分。模型不能还原原抽取未保存的事件级理由。

## 写入、复核与导出

审阅文件名由实际有效输入与预测文件 SHA-256 前 12 位组成：`outputs/review/<input-prefix>-<prediction-prefix>.json`，旁有锁文件。账本用文件锁、原子替换和 `expected_revision` 防止旧版本覆盖；保留原始判断、历次快照、时间与本地 actor/role 标签。换用新输入／预测对会进入另一份账本，不自动迁移审阅。

新增异议或附加确切来源语境会重开审阅并清除当前决定与缺口确认；新附件还将四项适用性重置为 Unknown。附件须同时符合当前与已保存的范围。接受异议只记录人工决定，不回写官方 Prediction。Markdown／独立 HTML 下载由用户选择；HTML 的审计附录默认折叠且打印隐藏，PDF 由浏览器打印生成。

## 本地服务和验证

| 用途 | 默认端口 | 入口 |
| --- | --- | --- |
| 浏览器工作台 | 8501 | `streamlit run src/app/streamlit_app.py` |
| 批量抽取 | 8080 | `make serve MODEL=...` |
| 可选证据选择器 | 8092 | `scripts/runs/serve_assistant.sh`，启动前核验冻结权重哈希，单 slot。 |
| 演练／离线脚本自有服务 | 8091 / 8599 | `scripts/check/run_offline.sh`，只清理自己启动的进程。 |

`.streamlit/config.toml` 固定 loopback 并关闭使用统计；界面资源为本地文件。原始来源外链只有显式点击时才离开本地。查看服务健康不等于验证模型权重或网络隔离。

`make check` 包含 UI 装配、五页 AppTest、主题／图表、账本、品牌、证据路径、问题路由与检索校验等测试。真实推理和系统级断网另按 [OFFLINE_DEMO](OFFLINE_DEMO.md) 验证；已有回执须匹配实际运行源码哈希。新增来源门禁通过 `pipeline.offline_view` 接入断网脚本，实际检查结果见 [断网 UI 集成与在线演练](agent/evidence/offline-ui-provenance.md)：dev/new 两批保留各自输入和逐项凭据，组合视图经生产校验后渲染；父回执检查 ui_model_provenance 并绑定 20 文件源码哈希。系统级离线仍待人工隔离后的新回执。官方效果数字继续来自 [原始评分报告](reports/evaluation.md)。
