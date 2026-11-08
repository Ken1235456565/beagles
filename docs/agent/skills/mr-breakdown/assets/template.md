# <Feature Name> — Merge Request Breakdown

结论：建议拆为 <N> 个 Batch、<M> 个 Merge Request。每个 MR 只处理一个可独立理解、审阅和验证的职责。

## Batch 1: Freeze product and implementation decisions
MR count: 1

### MR 01 — Record blocking decisions
branch: feature/<Feature-Name>-MR01

Files:
- docs/features/<feature-spec>.md

What to change:
写入 MR 关系图、锁定范围、主要参考、决策记录和数值上限。

Recommended dependencies

```text
Batch 1
  ├─→ Batch 2 ─→ Batch 3
  └─→ Batch 4

Batches 2 + 4 ─→ Batch 5
Batch 5 ─→ Batch 6
Batch 6 ─→ Batches 7 and 8 in parallel
Batches 3 + 7 + 8 ─→ Batch 9
```

<并行说明：哪些 Batch 在何时可以并行开发；上线需要等待哪些 Batch 全部完成。>

Production launch:

```text
Batch <last> complete
+ <数据迁移或历史回填已执行>
+ <人工抽查已通过>
```

Locked scope
以下内容在整个实施期间保持不变：
- <范围边界：只开发什么；相邻功能只做哪些最小改动>
- <权限：复用哪个现有函数或规则，以其判断结果为准>
- <数据来源与查询方式的硬性约束>
- <加载方式与性能的硬性约束>
- <明确不开发的内容>

主要参考：
- [需求文档](<path>)
- [现有规格](<path>)
- [<关键源码文件>](<path>)

决策记录：

| 决策项 | 结论 | 日期 | 原因 | 影响的 MR |
|---|---|---|---|---|
| <决策项> | <选定方案> | <YYYY-MM-DD> | <依据> | MR <NN> |

数值上限：

| 项目 | 数值 | 单位 | 计算方式 | 取值依据 | 执行位置 |
|---|---|---|---|---|---|
| <例：单次输入数量上限> | <待定> | 个 | 去重前计数 | <历史分布 + 合理编辑需求> | SQL + TypeScript |

冻结时间点：MR <NN> 实施前。

Keep as-is:
- <已锁定、后续 MR 不再重新讨论的规则>

Done when:
- 每个决策项都有明确结论、日期和原因。
- 不再由开发者在实现中隐式决定 <关键规则>。
- 决策已写入规格，相关实现与验收标准一致。

## Batch 2: <English title>
MR count: <n>

<MR NN 和 MR NN 可以并行开发。>（仅在适用时写）

### MR 02 — <English imperative title>
branch: feature/<Feature-Name>-MR02

Files:
- <path>
- <path>（新增）
- <test path>

What to change:
- <行为或契约>
- <输入校验与失败处理>
- <权限与安全要求>
- <跨 MR 复用：复用 MR <NN> 的 ...>

Keep as-is:
- <不改动的现有行为、存储格式或相邻功能>

Done when:
- <正常路径结果>
- <未授权或非法输入被拒绝>
- <边界：上限内、恰好等于上限、超限>
- <重跑、并发或失败回滚的结果>

<按同样结构继续后续 Batch 与 MR。>

## Batch <last>: End-to-end verification and launch gate
MR count: 1

### MR <M> — Verify <key properties, e.g. permissions, completeness and loading behavior>
branch: feature/<Feature-Name>-MR<M>

Files:
- tests/e2e/<feature>.spec.ts
- <必要的 unit tests>
- docs/features/<feature-spec>.md

What to change:
自动验证：
- <权限：页面、API、缓存命中均不可绕过>
- <核心功能路径与模式>
- <跨层一致性：数据库与应用层规则使用同一组样本>
- <缓存、刷新、失效行为>

发布检查清单：
1. <应用 migration>
2. <执行回填 dry run>
3. <执行正式回填>
4. <比对源数据数、派生数据数和失败数>

人工抽查：
- <样本数量与类型：不同规模、新旧数据形式、无结果场景>

性能与网络检查：
- <可观测指标、测量条件和证据形式>

Done when:
- <类型检查或构建命令> 通过。
- 相关 unit tests 和 E2E tests 通过。
- <回填成功且失败记录已处理。>
- 抽查完成，发现的问题已记录并处理。
- 需求文档中的每条验收标准都有对应证据。

## Launch blockers
以下任一项未完成时不能发布：
- <关键规则尚未确定>
- <页面或 API 只有前端隐藏，没有服务端权限检查>
- <派生数据尚未完成历史回填>
- <每条关键验收标准的典型失败形态>

## Explicitly deferred
以下内容不进入上述 <M> 个 MR：
- <非目标>
- <刻意推迟的抽象或重构>
