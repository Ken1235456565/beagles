# 当前前端文档同步

日期：2026-11-08。用户要求按当前前端更新项目相关文档。同步前分支 `codex/beagle-query-relevance`，HEAD `f2a4e14`；运行实现基线 `fdcb366`。本轮只修改说明文件，不执行提交、推送、合并或部署。

## 对齐内容

- README 与文档索引统一 Beagle 名称、Medical Affairs 用户、小场景、启动命令与五页工作流。
- 架构、接口、路径映射与模块规则按现有源码回填，修正四页／完全只读 UI、both 重复计入 A/B 和 fixtures／schema／锁检查尚未落地等旧说明。
- UI、品牌、医疗用户故事与离线演示补齐内置产品帮助、无匹配时的行为、词项／产品约束、候选措辞、模型服务分工和新数据版本化流程。
- 复核账本、未认证角色、附件重开、适用性、版本冲突和 Markdown／HTML 导出边界一致。
- STATUS 与决策回填当前实现；MR 计划及 A/B/C 完整目录增加现行入口说明，保留原依赖、条款与来源覆盖。
- 评测与原 MR16–18 记录仅补当前导航／范围说明，不重写历史成绩或通过结论。
- 同期真实性任务修改正式默认数据和来源门禁后，跟进修订全部相关启动／fixture 说明，并链接其 data-provenance-audit 报告；新运行功能及产物由该任务负责。

## 验证

初次 make check 与另一任务修改源码／测试同时发生，得到 808 passed、25 failed，涉及当时正在调整的默认数据／来源门禁和测试隔离；文档门禁与锁检查通过。随后重新运行 `PYTHONDONTWRITEBYTECODE=1 make check`：**846 passed，1 warning，16.48 秒**。warning 来自预期的外部 socket 阻断测试；文档来源保护、24 MR／角色目录一致性、锁检查及回归均通过。

`git diff --check` 通过。**111 个本地 Markdown 链接均可解析**，无缺失目标；文档开发机路径检查通过；原需求快照、官方文件、历史评分和角色 MR 目录内容保留。

另通过 `inspect_run` 只读核对当前默认产物：240 条来源、238 条结果（188 ok、50 partial），失败 ID 为 NW-0050／PM-0015，与文档一致。未调用模型。

## 原产物保护核对

同步开始时已有未提交修改：`outputs/review/278bcbc9b531-c071ebf06b16.json`。本轮不编辑这份人工记录；结束时复核哈希与开始时一致，SHA-256 为 `abfa1f79720f523c5ab2abd0e5ff8ce4ad6fdce73b5db4e57b039473d48128e2`。

冻结最终测试预测 SHA-256：`c071ebf06b16796eac9b5028a2f0470926cff152b86de4ede7fc827fa8356672`。已核对它是仓库内已提交产物，结束时哈希不变；本地恢复摘要仍不随仓库发布。

同步开始时已有 `outputs/scratch/offline/beagle-query-release/evidence.json` 的 16 个运行源码哈希相符，mode=rehearsal、rehearsal_passed=true、passed=false。随后另一个任务新增真实默认数据／来源门禁，workspace_ui 已改变，旧回执不再匹配当前构建。这里只复核现有回执，没有重新推理／评测或修改网络，不能据此宣告系统级断网、MR23、MR24、主办方复现或最终提交完成。
