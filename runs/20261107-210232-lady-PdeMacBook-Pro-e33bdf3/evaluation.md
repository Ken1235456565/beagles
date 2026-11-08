# Evaluation — 20261107-210232-lady-PdeMacBook-Pro-e33bdf3

- 评分侧：dev（开发侧 39 条）
- 正文覆盖：39/39 text (hash ok 39, mismatch 0, unverified 0, missing 0)。覆盖范围不同的成绩不直接比较。
- 数字逐字取自 score_raw.json（score.py 原始输出），不重算。

## 官方七项指标与 composite（score.py）

| 指标 | 名称 | 值 |
|---|---|---|
| 信号分类 | signal_macro_f1 | 0.6123 |
| 可行动性 | actionable_f1 | 0.6207 |
| 方面识别 | aspect_f1 | 0.44 |
| 情感 | polarity_qwk | 0.033 |
| 发言者 | speaker_accuracy | 1.0 |
| 引用重合度 | span_f1 | 0.2493 |
| 引用有效性 | citation_validity | 1.0 |
| **composite** | composite | **0.565** |

n_items 39，n_predicted 39，n_aspects_gold 37，n_aspects_matched 11。

composite 由 score.py 自身计算：signal_macro_f1、actionable_f1、aspect_f1、max(polarity_qwk, 0)、speaker_accuracy（null 按 0）、span_f1（null 按 0）六项，citation_validity 非 null 时作为第七项，取算术平均。本报告只抄录，不重算。citation_validity 为 null 表示无有正文的可核对引用，此时 composite 是六项平均，不与七项平均的成绩直接比较。

## 人工复核子集（score.py human_reviewed_only；子集诊断，不是独立验证）

n_items 10；composite 0.5162；signal_macro_f1 0.5648；actionable_f1 0.6；aspect_f1 0.3333；polarity_qwk 0.0；speaker_accuracy 1.0；span_f1 0.1154；citation_validity 1.0

## 内部诊断（非官方指标）

- 方面精确率 0.8462，召回率 0.2973（TP 11 / FP 2 / FN 26）
- 三类优先问题：方面漏检 26；引用定位 11；发言者归属 0

| 指标 | 错误条目数 |
|---|---|
| signal_macro_f1 | 6 |
| actionable_f1 | 11 |
| aspect_f1 | 28 |
| polarity_qwk | 5 |
| speaker_accuracy | 0 |
| span_f1 | 11 |
| citation_validity | 0 |

逐条错误清单见同目录 evaluation.json `diagnostics.errors`。

## 成本（每 100 条）

- 耗时：未计算 秒；费用：未计算（USD）
- 计入：硬件 lady-PdeMacBook-Pro (Apple M1 Max, Darwin)；耗时口径 未计算；小时费率 未提供；未计入 model download, setup, human review, idle time

## 来源

- predictions_file: outputs/scratch/mr15/20261107-205939/s12-qwen2.5-3b-instruct.jsonl
- predictions_sha256: 76e74a72f10011b6069110a1dd5bbd3f687096f6e60052041b03ce06c1daf6e0
- gold_file: outputs/scratch/mr15/20261107-205939/s12-qwen2.5-3b-instruct.gold.jsonl
- gold_sha256: b3d54ab059c2d91f420055b6783725d048a2bfa76f6886f15063ef396bc00f23
- items_file: outputs/scratch/mr15/20261107-205939/s12-qwen2.5-3b-instruct.items.jsonl
- items_sha256: 2d0e1494e922365bd81380f126abe5e40286cc6709c40272f4709d194eacc2c1
- scoring_items_sha256: e5644360e45a56fe20aeda3eb12109ea6fbe9bdd7624bab352aa2250cb2b5b11
- scorer_sha256: f9ceb58e41ecacde4670546e83072a00050997cbbcd8a62a19a96c485887a7e9
- split_manifest_sha256: dd2b6cdabdb29bc84c60c61feba17e6d7b3c54e1446395bc71cac0e428eb2f35
- commit: e33bdf3
- work_dir: None
