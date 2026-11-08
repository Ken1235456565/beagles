# Evaluation — 20261107-210814-lady-PdeMacBook-Pro-1716181

- 评分侧：dev（开发侧 39 条）
- 正文覆盖：39/39 text (hash ok 39, mismatch 0, unverified 0, missing 0)。覆盖范围不同的成绩不直接比较。
- 数字逐字取自 score_raw.json（score.py 原始输出），不重算。

## 官方七项指标与 composite（score.py）

| 指标 | 名称 | 值 |
|---|---|---|
| 信号分类 | signal_macro_f1 | 0.3333 |
| 可行动性 | actionable_f1 | 0.5625 |
| 方面识别 | aspect_f1 | 0.566 |
| 情感 | polarity_qwk | 0.7111 |
| 发言者 | speaker_accuracy | 1.0 |
| 引用重合度 | span_f1 | 0.4425 |
| 引用有效性 | citation_validity | 1.0 |
| **composite** | composite | **0.6593** |

n_items 39，n_predicted 39，n_aspects_gold 37，n_aspects_matched 15。

composite 由 score.py 自身计算：signal_macro_f1、actionable_f1、aspect_f1、max(polarity_qwk, 0)、speaker_accuracy（null 按 0）、span_f1（null 按 0）六项，citation_validity 非 null 时作为第七项，取算术平均。本报告只抄录，不重算。citation_validity 为 null 表示无有正文的可核对引用，此时 composite 是六项平均，不与七项平均的成绩直接比较。

## 人工复核子集（score.py human_reviewed_only；子集诊断，不是独立验证）

n_items 10；composite 0.6337；signal_macro_f1 0.4556；actionable_f1 0.6；aspect_f1 0.4615；polarity_qwk 0.5161；speaker_accuracy 1.0；span_f1 0.4025；citation_validity 1.0

## 内部诊断（非官方指标）

- 方面精确率 0.9375，召回率 0.4054（TP 15 / FP 1 / FN 22）
- 三类优先问题：方面漏检 22；引用定位 10；发言者归属 0

| 指标 | 错误条目数 |
|---|---|
| signal_macro_f1 | 19 |
| actionable_f1 | 14 |
| aspect_f1 | 23 |
| polarity_qwk | 7 |
| speaker_accuracy | 0 |
| span_f1 | 10 |
| citation_validity | 0 |

逐条错误清单见同目录 evaluation.json `diagnostics.errors`。

## 成本（每 100 条）

- 耗时：396.1 秒；费用：未计算（USD）
- 计入：硬件 lady-PdeMacBook-Pro (Apple M1 Max, Darwin)；耗时口径 pipeline wall clock / items x 100；小时费率 未提供；未计入 model download, setup, human review, idle time

## 来源

- predictions_file: outputs/scratch/mr15/20261107-210534/sf16-smollm3-3b-f16.jsonl
- predictions_sha256: 2f697afe05752d0ebf8701d613c5ea9b80ab46f7541db7a3c801297f9674f7f0
- gold_file: outputs/scratch/mr15/20261107-210534/sf16-smollm3-3b-f16.gold.jsonl
- gold_sha256: b3d54ab059c2d91f420055b6783725d048a2bfa76f6886f15063ef396bc00f23
- items_file: outputs/scratch/mr15/20261107-210534/sf16-smollm3-3b-f16.items.jsonl
- items_sha256: 2d0e1494e922365bd81380f126abe5e40286cc6709c40272f4709d194eacc2c1
- scoring_items_sha256: e5644360e45a56fe20aeda3eb12109ea6fbe9bdd7624bab352aa2250cb2b5b11
- scorer_sha256: f9ceb58e41ecacde4670546e83072a00050997cbbcd8a62a19a96c485887a7e9
- split_manifest_sha256: dd2b6cdabdb29bc84c60c61feba17e6d7b3c54e1446395bc71cac0e428eb2f35
- commit: 1716181
- work_dir: None
