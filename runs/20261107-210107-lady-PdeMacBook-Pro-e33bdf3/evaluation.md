# Evaluation — 20261107-210107-lady-PdeMacBook-Pro-e33bdf3

- 评分侧：dev（开发侧 39 条）
- 正文覆盖：29/29 text (hash ok 29, mismatch 0, unverified 0, missing 0)。覆盖范围不同的成绩不直接比较。
- 数字逐字取自 score_raw.json（score.py 原始输出），不重算。

## 官方七项指标与 composite（score.py）

| 指标 | 名称 | 值 |
|---|---|---|
| 信号分类 | signal_macro_f1 | 0.4055 |
| 可行动性 | actionable_f1 | 0.5455 |
| 方面识别 | aspect_f1 | 0.5405 |
| 情感 | polarity_qwk | 0.625 |
| 发言者 | speaker_accuracy | 1.0 |
| 引用重合度 | span_f1 | 0.4644 |
| 引用有效性 | citation_validity | 1.0 |
| **composite** | composite | **0.6544** |

n_items 29，n_predicted 29，n_aspects_gold 27，n_aspects_matched 10。

composite 由 score.py 自身计算：signal_macro_f1、actionable_f1、aspect_f1、max(polarity_qwk, 0)、speaker_accuracy（null 按 0）、span_f1（null 按 0）六项，citation_validity 非 null 时作为第七项，取算术平均。本报告只抄录，不重算。citation_validity 为 null 表示无有正文的可核对引用，此时 composite 是六项平均，不与七项平均的成绩直接比较。

## 人工复核子集（score.py human_reviewed_only；子集诊断，不是独立验证）

n_items 8；composite 0.5318；signal_macro_f1 0.3333；actionable_f1 0.6；aspect_f1 0.4；polarity_qwk 0.2857；speaker_accuracy 1.0；span_f1 0.1037；citation_validity 1.0

## 内部诊断（非官方指标）

- 方面精确率 1.0，召回率 0.3704（TP 10 / FP 0 / FN 17）
- 三类优先问题：方面漏检 17；引用定位 6；发言者归属 0

| 指标 | 错误条目数 |
|---|---|
| signal_macro_f1 | 15 |
| actionable_f1 | 10 |
| aspect_f1 | 17 |
| polarity_qwk | 6 |
| speaker_accuracy | 0 |
| span_f1 | 6 |
| citation_validity | 0 |

逐条错误清单见同目录 evaluation.json `diagnostics.errors`。

## 成本（每 100 条）

- 耗时：289.8 秒；费用：未计算（USD）
- 计入：硬件 lady-PdeMacBook-Pro (Apple M1 Max, Darwin)；耗时口径 pipeline wall clock / items x 100；小时费率 未提供；未计入 model download, setup, human review, idle time

## 来源

- predictions_file: outputs/scratch/mr15/20261107-205939/s2-smollm3-3b.jsonl
- predictions_sha256: 3a81c72358c4d46ab49d6f0ef095da3e7e0d4cb5a92a62170eba1eefea209430
- gold_file: outputs/scratch/mr15/20261107-205939/s2-smollm3-3b.gold.jsonl
- gold_sha256: 2f32c73aee1a0f66eec230c31659d77bb3d803aedb5d58d5f9d001a0834224e2
- items_file: outputs/scratch/mr15/20261107-205939/s2-smollm3-3b.items.jsonl
- items_sha256: c107fca8af279c69a331a64e80683772dd8354aac59d0f6663ad1577d64e0346
- scoring_items_sha256: 1fd508ac916af73c66f5950c21e584ad27d744571952f2ea93ee2378cb1d2f41
- scorer_sha256: f9ceb58e41ecacde4670546e83072a00050997cbbcd8a62a19a96c485887a7e9
- split_manifest_sha256: dd2b6cdabdb29bc84c60c61feba17e6d7b3c54e1446395bc71cac0e428eb2f35
- commit: e33bdf3
- work_dir: None
