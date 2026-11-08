# Evaluation — 20261107-205707-lady-PdeMacBook-Pro-17e45bc

- 评分侧：dev（开发侧 39 条）
- 正文覆盖：10/10 text (hash ok 10, mismatch 0, unverified 0, missing 0)。覆盖范围不同的成绩不直接比较。
- 数字逐字取自 score_raw.json（score.py 原始输出），不重算。

## 官方七项指标与 composite（score.py）

| 指标 | 名称 | 值 |
|---|---|---|
| 信号分类 | signal_macro_f1 | 0.8333 |
| 可行动性 | actionable_f1 | 0.75 |
| 方面识别 | aspect_f1 | 0.4615 |
| 情感 | polarity_qwk | 0.6667 |
| 发言者 | speaker_accuracy | 1.0 |
| 引用重合度 | span_f1 | 0.3154 |
| 引用有效性 | citation_validity | 1.0 |
| **composite** | composite | **0.7181** |

n_items 10，n_predicted 10，n_aspects_gold 10，n_aspects_matched 3。

composite 由 score.py 自身计算：signal_macro_f1、actionable_f1、aspect_f1、max(polarity_qwk, 0)、speaker_accuracy（null 按 0）、span_f1（null 按 0）六项，citation_validity 非 null 时作为第七项，取算术平均。本报告只抄录，不重算。citation_validity 为 null 表示无有正文的可核对引用，此时 composite 是六项平均，不与七项平均的成绩直接比较。

## 人工复核子集（score.py human_reviewed_only；子集诊断，不是独立验证）

n_items 2；composite 0.1667；signal_macro_f1 1.0；actionable_f1 0.0；aspect_f1 0.0；polarity_qwk null（不可计算）；speaker_accuracy null（不可计算）；span_f1 null（不可计算）；citation_validity null（不可计算）

## 内部诊断（非官方指标）

- 方面精确率 1.0，召回率 0.3（TP 3 / FP 0 / FN 7）
- 三类优先问题：方面漏检 7；引用定位 3；发言者归属 0

| 指标 | 错误条目数 |
|---|---|
| signal_macro_f1 | 1 |
| actionable_f1 | 2 |
| aspect_f1 | 7 |
| polarity_qwk | 1 |
| speaker_accuracy | 0 |
| span_f1 | 3 |
| citation_validity | 0 |

逐条错误清单见同目录 evaluation.json `diagnostics.errors`。

## 成本（每 100 条）

- 耗时：291.7 秒；费用：未计算（USD）
- 计入：硬件 lady-PdeMacBook-Pro (Apple M1 Max, Darwin)；耗时口径 pipeline wall clock / items x 100；小时费率 未提供；未计入 model download, setup, human review, idle time

## 来源

- predictions_file: outputs/scratch/mr15/20261107-205515/s1-qwen2.5-3b-instruct.jsonl
- predictions_sha256: 55f61fa0c0c19bac96934bf3f34a4859bc5e037a5034643f1a3b58da62d4fa0b
- gold_file: outputs/scratch/mr15/20261107-205515/s1-qwen2.5-3b-instruct.gold.jsonl
- gold_sha256: 7a404613f20c617e5aad55932505d382e59a7beb44649ac45386a8a5f346c0ad
- items_file: outputs/scratch/mr15/20261107-205515/s1-qwen2.5-3b-instruct.items.jsonl
- items_sha256: eb1cf82f7c2a4b4e7a333c4da9650b164bde0e8d2648adf5123f4aaa757306d6
- scoring_items_sha256: 729321875629a2601522da42416a74f4d3688bbdb09339c03b3b95d6d649c197
- scorer_sha256: f9ceb58e41ecacde4670546e83072a00050997cbbcd8a62a19a96c485887a7e9
- split_manifest_sha256: dd2b6cdabdb29bc84c60c61feba17e6d7b3c54e1446395bc71cac0e428eb2f35
- commit: 17e45bc
- work_dir: None
