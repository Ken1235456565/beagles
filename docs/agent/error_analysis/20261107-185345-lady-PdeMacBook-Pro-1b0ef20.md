# MR 14 错误分析 — aspect / span / speaker（开发子集 39 条）

- 基线运行：`runs/20261107-185345-lady-PdeMacBook-Pro-1b0ef20`（MR 13 all_on，SmolLM3-3B Q8_0，commit 1b0ef20）。
  score.py：aspect_f1 0.549、speaker_accuracy 0.5714、span_f1 0.1893、composite 0.558（`score_raw.json` 原值）。
- 这三项在 MR 13 全部非泄漏变体（all_off、R1–R9_off）中不变：规则只改已有方面，不新增方面、不改 span/speaker。
- 数据：仅 `data/dev_subset.jsonl` 金标、`data/rehydrated/dev_subset.full.jsonl` 正文、该运行的预测与
  `.internal.jsonl`（含模型原始输出）。未接触测试/留出标签。
- 下文“预估”是按 score.py 公式对单条差异的手算，用于排序，**不是成绩**；改动后的真实值以新 run 的 `score_raw.json` 为准。

## 1. 总量

| 指标 | 值 | 说明 |
|---|---|---|
| 金标非空方面 | 37 | 预测非空 14，命中 14，**多检 0，漏检 23**（内部诊断：P 1.00 / R 0.378） |
| 按来源（金标/预测） | press_release 8/0，pubmed 20/7，fda_event 6/6，fda_label 1/0，news 2/1，ctgov 0/0 | 新闻稿一个方面都没抽到 |
| 发言者 | 14 个命中方面中错 6 | 6 条全是 fda_event |
| span_f1 | 14 个命中方面平均 0.19 | 其中 fda_event 6 条合计 1.02，pubmed/news 8 条合计 1.61 |

## 2. 逐条清单（每个金标或预测非空的方面一行）

| item | 来源 | 方面 | 结果 | 金标 speaker / span | 预测 speaker / span | span_f1 |
|---|---|---|---|---|---|---|
| FDA-0005 | fda_event | safety | TP 发言者错 引文低 | hcp / “Hepatotoxicity” | regulator / “Serious: yes; outcome: other serious” | 0.00 |
| FDA-0014 | fda_event | safety | TP 发言者错 引文低 | hcp / “Rash, Ocular toxicity” | regulator / “Serious: yes; outcome: other serious” | 0.00 |
| FDA-0016 | fda_event | safety | TP 发言者错 | hcp / “Electrocardiogram QT prolonged, Torsade de pointes, Cardiac arrest” | researcher / “Reactions: Electrocardiogram QT prolonged, Torsade de pointes, Cardiac…” | 0.82 |
| FDA-0028 | fda_event | safety | TP 发言者错 引文低 | hcp / “Death, Cytokine release syndrome, Pneumonitis” | regulator / “Serious: yes; outcome: death, hospitalization.” | 0.20 |
| FDA-0039 | fda_event | safety | TP 发言者错 引文低 | hcp / “Inappropriate antidiuretic hormone secretion, Loss of consciousness” | regulator / “Serious: yes; outcome: hospitalization.” | 0.00 |
| FDA-0040 | fda_event | safety | TP 发言者错 引文低 | patient / “Cardiac arrest” | regulator / “Serious: yes; outcome: other serious” | 0.00 |
| FDA-0047 | fda_label | convenience | 漏检 | regulator / “may switch to an every 4-week dosing regimen” | — | — |
| NW-0007 | press_release | efficacy | 漏检 | company / “TAGRISSO continues to demonstrate improved overall survival trend” | — | — |
| NW-0007 | press_release | safety | 漏检 | company / “an effective, safe and convenient treatment” | — | — |
| NW-0007 | press_release | convenience | 漏检 | company / “an effective, safe and convenient treatment” | — | — |
| NW-0008 | press_release | efficacy | 漏检 | company / “statistically significant and clinically meaningful OS improvement ove…” | — | — |
| NW-0010 | news | efficacy | TP 引文低 | media / “Adding Dato-DXd After Progression on Osimertinib Improves PFS” | media / “data from patients assigned to receive second-line therapy with osimer…” | 0.20 |
| NW-0019 | news | efficacy | 漏检 | media / “statistically significant and clinically meaningful OS benefit over th…” | — | — |
| NW-0031 | press_release | efficacy | 漏检 | company / “unmatched overall survival benefit” | — | — |
| NW-0031 | press_release | safety | 漏检 | company / “significantly reduces administration-related reactions” | — | — |
| NW-0031 | press_release | convenience | 漏检 | company / “reduces administration time from hours to minutes” | — | — |
| NW-0051 | press_release | access_cost | 漏检 | company / “being granted an expanded Pharmaceutical Benefits Scheme (PBS) listing” | — | — |
| PM-0004 | pubmed | efficacy | TP | researcher / “First-line osimertinib showed comparable OS to earlier-generation EGFR…” | researcher / “CONCLUSION: First-line osimertinib showed comparable OS to earlier-gen…” | 0.78 |
| PM-0004 | pubmed | evidence_quality | 漏检 | researcher / “retrospective cohort study” | — | — |
| PM-0022 | pubmed | efficacy | 漏检 | researcher / “frontline ACP was superior to common RW treatments” | — | — |
| PM-0022 | pubmed | evidence_quality | 漏检 | researcher / “retrospectively analyzed” | — | — |
| PM-0029 | pubmed | efficacy | TP 引文低 | researcher / “the regimen of "CT + AMI" ranked the best” | researcher / “ranked second, third, and fourth, respectively” | 0.13 |
| PM-0029 | pubmed | safety | 漏检 | researcher / “⩾3AEs was highest in "CT + AMI + LAZ,"” | — | — |
| PM-0029 | pubmed | evidence_quality | 漏检 | researcher / “did not reach statistical significance, possibly due to immature data” | — | — |
| PM-0034 | pubmed | safety | TP 引文低 | researcher / “EPD is an exceptional and severe adverse event of amivantamab” | researcher / “severe erosive pustular dermatosis (EPD) affecting more than 50% of he…” | 0.12 |
| PM-0039 | pubmed | efficacy | 漏检 | researcher / “identified several acquired resistance mechanisms to amivantamab” | — | — |
| PM-0050 | pubmed | efficacy | 漏检 | researcher / “Amivantamab plus lazertinib significantly improved progression-free an…” | — | — |
| PM-0050 | pubmed | safety | 漏检 | researcher / “reduced the incidence of DAEIs with amivantamab-lazertinib” | — | — |
| PM-0066 | pubmed | efficacy | 漏检 | researcher / “Re-challenging with osimertinib rapidly improved symptoms” | — | — |
| PM-0081 | pubmed | efficacy | TP 引文低 | researcher / “demonstrated PFS benefit over placebo” | researcher / “PFS hazard ratio 0.16; 95 % confidence interval (CI): 0.10-0.24; p < 0…” | 0.11 |
| PM-0081 | pubmed | safety | 漏检 | researcher / “a manageable safety profile” | — | — |
| PM-0089 | pubmed | efficacy | TP 引文低 | researcher / “amivantamab-treated patients had significantly improved PFS” | researcher / “showed durable response and manageable safety in the CHRYSALIS study p…” | 0.05 |
| PM-0089 | pubmed | safety | 漏检 | researcher / “manageable safety” | — | — |
| PM-0096 | pubmed | efficacy | TP 引文低 | researcher / “developed concurrent SCT and HER2 amplification during treatment with …” | researcher / “achieved clinically meaningful and radiographic response (Response Eva…” | 0.07 |
| PM-0123 | pubmed | efficacy | TP 引文低 | researcher / “significantly improved progression-free survival” | researcher / “Presented at the 2026 World Conference on Lung Cancer, two phase III t…” | 0.15 |
| PM-0123 | pubmed | evidence_quality | 漏检 | researcher / “high crossover rates prevented them demonstrating an overall survival …” | — | — |
| PM-0125 | pubmed | safety | 漏检 | researcher / “bilateral conjunctival granulation tissue formation associated with am…” | — | — |

另有一处多检被引用校验拦下：PM-0046 efficacy（金标为空），因 not_verbatim 被置空，碰巧避免了一个 FP。

## 3. 按错误类型分组

### A. 方面漏检（23 条）— 根因在模型输出本身

`.internal.jsonl` 的 raw_output 显示，23 条漏检中 **21 条是模型根本没输出该方面**，只有 2 条是输出后被引用校验置空：

| 类型 | 条数 | 条目 | 说明 |
|---|---|---|---|
| A1 新闻稿整条不出方面 | 8 | NW-0007(×3)、NW-0008、NW-0031(×3)、NW-0051 | 公司口径的 “safe and convenient”、“OS improvement”、“reduces administration time”、PBS listing 都漏；NW-0007 的 efficacy 其实输出了但被 A4 拦下 |
| A2 pubmed 只给一个方面 | 6 | PM-0004 eq、PM-0029 safety+eq、PM-0081 safety、PM-0089 safety、PM-0123 eq | 已输出 efficacy，未补第二个方面；evidence_quality（“retrospective”、“immature data”、“high crossover”）漏 3 次，“manageable safety” 漏 2 次 |
| A3 pubmed 整条不出方面 | 7 | PM-0022 eff+eq、PM-0039、PM-0050(×2)、PM-0066、PM-0125 | 多为病例报告/耐药机制/对比结论，模型判 trial_update 后不再给方面 |
| A4 引文校验置空 | 1（+1 已计入 A1） | NW-0019 efficacy（outside_sentence：span 不在模型所给的 s001 内）；NW-0007 efficacy（not_verbatim：模型丢了 “®”，已计入 A1） | MR 14 原文要求的“同句内重新定位”只能救这类 |
| A5 fda_label 方便性 | 1 | FDA-0047 convenience（“every 4-week dosing regimen”） | 提示词已写 dosing-burden→convenience，模型未执行 |

结论：问题是**召回**，不是精确率（FP=0）。引用重新定位最多救 2 条；主体要靠抽取提示词让模型逐个方面检查，
必要时加第二次“补漏”调用（只问首轮为空的方面）。

### B. 引文定位（命中 14 条中 span_f1 < 0.5 有 12 条）

| 类型 | 条数 | 条目 | 说明 |
|---|---|---|---|
| B1 fda_event 选错字段 | 6 | FDA-0005/0014/0016/0028/0039/0040 | 金标 span = `Reactions:` 后的反应词；模型 5 条取了 `Serious: yes; outcome: …`，1 条带了 `Reactions:` 前缀和句号。指南原文 “Span = the reaction words”，文本模板固定 |
| B2 整句过长 | 4 | PM-0089（34 词）、PM-0123（48 词）、PM-0034（23 词）、PM-0004（14 词，含 “CONCLUSION:”） | 金标 4–10 词；方向对但被长度稀释 |
| B3 选错句/选了非评价句 | 4 | NW-0010、PM-0029、PM-0081（取了 HR 数字）、PM-0096 | 同一方面引了不支持结论的句子；PM-0081/PM-0096 的极性也因此反了 |

预估：B1 用确定性规则取反应词（截到第一个 off label use / product use issue 之前，保持连续切片），6 条 span_f1 由合计 1.02
升到约 5.2，span_f1 约 0.19→0.49。B2/B3 只能靠提示词（“3–15 词，不要整句，不要节标题”）和示例。

### C. 发言者（6 条，全部 fda_event）

| 类型 | 条数 | 条目 |
|---|---|---|
| C1 fda_event 判成 regulator | 5 | FDA-0005/0014/0028/0039（金标 hcp）、FDA-0040（金标 patient，Reporter: consumer） |
| C2 fda_event 判成 researcher | 1 | FDA-0016 |

核对：开发子集 37 个金标方面里，**除 news 外全部与指南的来源→发言者表一致**（pubmed→researcher、ctgov/press_release→company、
fda_label/notice→regulator、fda_event 按 `Reporter:` 字段 physician/pharmacist/other→hcp、consumer→patient），0 例外。
模型原始输出里还有 NW-0007（press_release）给了 hcp，只是被引用校验挡掉没进评分。
预估：按来源确定性赋值后命中方面的 speaker 14/14，speaker_accuracy 0.57→1.0；news 保留模型判断。

## 4. 改哪一环（建议顺序，每步单独跑 dev 并以 composite 不降为合入条件）

| 顺序 | 环节 | 改动 | 影响 | 预估 composite 变化 |
|---|---|---|---|---|
| 1 | 解析后处理（parse/run，规则前） | 非 news 来源按指南表确定 speaker；fda_event 按 Reporter | C 全部 | +0.06 |
| 2 | 解析后处理 | fda_event 的 safety/efficacy/access_cost span 改为 Reactions 字段的连续切片 | B1 | +0.04 |
| 3 | src/cite 重新定位 | 同句内归一（®/™、空白、引号）后唯一匹配则映射回原文偏移；句号错时若全文唯一出现于一句则改用该句；不唯一判失败 | A4（2 条）、带单测 | 小 |
| 4 | 提示词 | 逐方面检查清单（每个来源常见方面：新闻稿 eff/safety/conv、pubmed 结论+作者局限→eq），span 长度与“不要整句/节标题” | A1–A3、B2–B3 | 不确定，需实测；同时看方面 P/R |
| 5（按需） | 第二次补漏调用 | 只对首轮为空的方面逐个询问，仍走引用校验 | A 余量 | 需实测；耗时约 ×2，计入每 100 条成本 |

1、2 是指南明文的确定性映射，不依赖模型，风险低，先做；3 是 MR 14 原文 Done when 要求；4、5 需要真实推理评估。
few-shot 示例不在本 MR 内启用（泄漏问题留给 MR 19）。

## 5. 执行结果（2026-11-07）

1、2、3 已合入分支；4 两个提示词变体都否决，提示词恢复为 MR 13 版本；5 未做。最终 run
`runs/20261107-195326-lady-PdeMacBook-Pro-0d9a7ad`：composite 0.558 → 0.6628，speaker 0.5714 → 1.0，
span_f1 0.1893 → 0.4492，aspect_f1 0.549 → 0.5769。逐步表见 docs/reports/evaluation.md “MR 14”。
上文“预估”与实测差异：步骤 1 预估 +0.06，实测 +0.061；步骤 2 预估 +0.04，实测 +0.042。
