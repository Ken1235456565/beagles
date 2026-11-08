# Rule checklist (official rulings, LABELING_GUIDE "Rulings and clarifications", gold v1 2026-11-05)

Filled by `/add-ruling`. "Result" stays 待评估 until an `/eval-dev` ablation (switch on vs off)
fills it with the run directories. The "Validation sample" column maps to cases in `tests/test_rulings.py`.

## Format rules (from the execution plan appendix)

| Rule | How | Where | Validation sample | Result |
| --- | --- | --- | --- | --- |
| 九个信号类别枚举 | 编码 | data/official/schema/prediction.schema.json, src/s2d/models.py, src/s2d/writer.py | tests/test_schema.py (signal_type="other"; agree[signal_bad]) | 已落实（MR 06） |
| 七种发言者枚举 | 编码 | JSON Schema + Pydantic (src/s2d/models.py) | tests/test_schema.py (speaker="doctor"; agree[speaker_bad]) | 已落实（MR 06） |
| 各字段合法分值 | 编码 | JSON Schema + Pydantic (StrictInt polarity, item_id 非空) | tests/test_schema.py (polarity −3/−2/2/3/"1"/true/1.5, actionable="maybe"/true; agree[*]) | 已落实（MR 06） |
| comment 不超过 20 个词 | 编码 | 输出校验 (schema pattern + Pydantic validator, comment.split()) | tests/test_schema.py (19 ok / 20 ok / 21 rejected; null rejected by writer) | 已落实（MR 06） |
| 引文为同一句中的连续原文 | 编码 | 引用校验 src/cite/slice.py（validate_citation / validate_quote / check_prediction；缩写感知分句 sentence_bounds） | tests/test_citations.py（句内连续通过且等于原文切片；未知句子 ID、跨句、省略号、拼接、大小写/空白改写被拒；正文缺失/哈希不匹配=unverifiable）；tests/test_cite.py（vs./U.S./et al./No. 3 不切句） | 已落实（MR 07） |

## Official rulings

| # | Ruling (short; read the original in data/official/LABELING_GUIDE.md) | How (code / example / both) | Where | Switch | Validation sample | Result |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | ctgov: no aspect unless stop reason judges the drug; "no results posted" ≠ safety | 编码 | src/rules/r1_ctgov.py：signal→trial_update；无停止原因判断产品则清空全部方面（仅保留正文有 futility/toxicity 类停止原因的 efficacy/safety）；“Results posted: no”不产生 safety | RULING_1 | tests/test_rulings.py::test_r1_*；CT-0003 | 已实现，消融待 /eval-dev（需 llama-server） |
| 2 | lab/preclinical: signal efficacy, actionable no; efficacy only if it judges OUR product | 两者结合 | src/rules/r2_lab.py：pubmed 含 cell line/organoid/xenograft/in vitro/preclinical 且无临床线索 → signal efficacy、actionable no；efficacy 的 span 不含本产品名则置空；开发子集无短样例，不做示例 | RULING_2 | tests/test_rulings.py::test_r2_*；PM-0064、PM-0034（不触发） | 已实现，消融待 /eval-dev（需 llama-server） |
| 3 | own-trial results news/PR → efficacy even vs the other product | 两者结合 | src/rules/r3_own_results.py：press_release/news 被判 competitor_move，标题以本产品为主语且含结果措辞或已有 efficacy → efficacy；对手领衔或财报不改；示例 NW-0008（前 12 句） | RULING_3 | tests/test_rulings.py::test_r3_*；NW-0008 | 已实现，消融待 /eval-dev（需 llama-server） |
| 4 | trial design/protocol publications → trial_update | 编码 | src/rules/r4_design.py：pubmed 标题/正文前 600 字含 study protocol / design and rationale / trial design 等 → trial_update | RULING_4 | tests/test_rulings.py::test_r4_*；PM-0123、PM-0004（边界构造） | 已实现，消融待 /eval-dev（需 llama-server） |
| 5 | earnings releases → competitor_move, actionable no, no aspects | 两者结合 | src/rules/r5_earnings.py：press_release/news 标题含季度/全年业绩或 earnings → competitor_move、actionable no、五方面全空；示例 NW-0011（前 8 句） | RULING_5 | tests/test_rulings.py::test_r5_*；NW-0011 | 已实现，消融待 /eval-dev（需 llama-server） |
| 6 | two speakers on one aspect → the headline claim's speaker | 示例 | 无可靠代码判据（“头条主张”依赖语境）；系统提示已含原文规则；开发子集无双发言者同方面样例，故未造示例 | RULING_6 | 无（开发子集无样例） | 仅提示词；消融待 /eval-dev |
| 7 | single AE report capped at safety −1 incl. deaths; span = reaction words | 两者结合 | src/rules/r7_ae_cap.py：fda_event signal safety、actionable no；safety 夹到 [-1,0]；特殊反应词按指南改到 efficacy -1 / access_cost -1 或置空；示例 FDA-0005 | RULING_7 | tests/test_rulings.py::test_r7_*（-2 超封顶 / -1 恰等 / 0 范围内）；FDA-0005、FDA-0014 | 已实现，消融待 /eval-dev（需 llama-server） |
| 8 | "no new safety signals" = safety 0; "manageable"/"well tolerated" = +1 | 编码 | src/rules/r8_safety_words.py：safety 的 span 含 no new safety signals / consistent with the known safety profile → 0；manageable / well tolerated → +1；fda_event 除外 | RULING_8 | tests/test_rulings.py::test_r8_*；PM-0050 | 已实现，消融待 /eval-dev（需 llama-server） |
| 9 | new schedule/formulation approval: efficacy 0, safety 0 (regulator) + convenience | 两者结合 | src/rules/r9_schedule.py：仅 fda_notice/fda_label，标题含新剂型/给药方案且含 approval → 模型已给的 efficacy/safety 置 0、发言者 regulator（不凭空生成需 span 的方面）；公司新闻稿保持 company（开发子集 NW-0031 金标）；示例 FDA-0047 | RULING_9 | tests/test_rulings.py::test_r9_*；FDA-0047、NW-0031 | 已实现，消融待 /eval-dev（需 llama-server） |
| 10 | span exact (case) from one sentence, never join sentences | code | src/cite/slice.py | (always on) | tests/test_cite.py, tests/test_citations.py | 已落实（硬约束；MR 07 句子 ID 校验） |
