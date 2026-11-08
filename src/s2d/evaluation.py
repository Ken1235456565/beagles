"""MR 12: the optional scoring stage for labelled dev-side data, plus internal diagnostics and the report.

Official numbers come only from data/official/scoring/score.py, called as a subprocess; its stdout is kept verbatim
(runs/<id>/score_raw.json). Nothing here recomputes a metric or the composite (MR-REVIEW-001 R1). Everything this
module computes itself (aspect precision/recall, error lists, cost, time plan) is an internal diagnostic and is
labelled as such.

Guards (`guard`):
- Test inputs have no gold: any test item_id in the gold, items or prediction file refuses scoring.
- Gold must be the dev side (data/dev_subset.jsonl IDs). Anything else counts as holdout and is refused unless the
  caller passes allow_holdout=True *and* S2D_ALLOW_HOLDOUT=1 is set *and* the gold file lies outside the repository
  (the MR 08 rule: a flag can never move holdout data into the repo). That one run belongs to MR 24, by a human.

Body text policy (MR 01 待核对 6 + SPEC launch blocker "正文缺失或哈希不匹配的材料被当作完整正文"):
score.py skips the citation check for items whose text is null. Items whose text does not match their official
text_sha256 are passed to score.py with text null, so they are skipped like missing text instead of being treated
as verified full text. The scorer itself is unchanged; the coverage and every such ID are written to the report.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

from s2d import checks
from s2d.io import REPO, read_jsonl, sha256_text
from s2d.models import ASPECTS

SCORER = REPO / "data/official/scoring/score.py"
ALLOW_ENV = "S2D_ALLOW_HOLDOUT"
# Order and names exactly as score.py emits them; composite is score.py's own field.
METRICS = ("signal_macro_f1", "actionable_f1", "aspect_f1", "polarity_qwk", "speaker_accuracy", "span_f1",
           "citation_validity")
METRIC_LABELS = {"signal_macro_f1": "信号分类", "actionable_f1": "可行动性", "aspect_f1": "方面识别",
                 "polarity_qwk": "情感", "speaker_accuracy": "发言者", "span_f1": "引用重合度",
                 "citation_validity": "引用有效性"}
EMPTY = {"signal_type": "none", "actionable": "no", **{a: None for a in ASPECTS}}   # score.py's missing-prediction
COMPOSITE_NOTE = ("composite 由 score.py 自身计算：signal_macro_f1、actionable_f1、aspect_f1、max(polarity_qwk, 0)、"
                  "speaker_accuracy（null 按 0）、span_f1（null 按 0）六项，citation_validity 非 null 时作为第七项，"
                  "取算术平均。本报告只抄录，不重算。citation_validity 为 null 表示无有正文的可核对引用，"
                  "此时 composite 是六项平均，不与七项平均的成绩直接比较。")


class ScoringRefused(PermissionError):
    """The scoring stage was asked to score something it must not (test set, holdout without the switch)."""


# ---------- guards ----------
def test_ids() -> set[str]:
    return {r["item_id"] for r in read_jsonl(checks.TEST_INPUTS)}


def _inside_repo(p: Path) -> bool:
    try:
        p.resolve().relative_to(REPO.resolve())
        return True
    except ValueError:
        return False


def guard(gold_path: Path, gold_ids: set[str], item_ids: set[str], pred_ids: set[str],
          allow_holdout: bool = False) -> str:
    """Return the side being scored ("dev" or "holdout") or raise ScoringRefused with a clear message."""
    tids = test_ids()
    for name, ids in (("gold", gold_ids), ("items", item_ids), ("predictions", pred_ids)):
        hit = ids & tids
        if hit:
            raise ScoringRefused(
                f"refused: the {name} file contains {len(hit)} test item_id(s) (e.g. {sorted(hit)[0]}). The test set "
                "has no gold and never enters the scoring stage; predict it with scripts/runs/predict.py only.")
    if not gold_ids:
        raise ScoringRefused("refused: the gold file has no items")
    unknown = pred_ids - gold_ids
    if unknown:
        raise ScoringRefused(f"refused: {len(unknown)} predicted item_id(s) are not in the gold file "
                             f"(e.g. {sorted(unknown)[0]}); score a prediction file against its own collection")
    dev = checks.dev_subset_ids()
    if gold_ids <= dev:
        return "dev"
    if not allow_holdout:
        raise ScoringRefused(
            f"refused: {len(gold_ids - dev)} gold item_id(s) are not on the dev side, so this is holdout data. "
            "The holdout is scored once, after feature freeze (MR 24), by a human with --allow-holdout and "
            f"{ALLOW_ENV}=1 from the external validation directory.")
    if os.environ.get(ALLOW_ENV) != "1":
        raise ScoringRefused(f"refused: --allow-holdout also needs {ALLOW_ENV}=1 in the environment (MR 24, human)")
    if _inside_repo(gold_path):
        raise ScoringRefused("refused: holdout gold must stay outside the repository, even with the switch")
    return "holdout"


# ---------- body text coverage ----------
@dataclass
class Coverage:
    n_items: int
    with_text: int
    hash_match: int
    hash_mismatch_ids: list[str] = field(default_factory=list)
    unverified_ids: list[str] = field(default_factory=list)   # text present, no text_sha256 to compare
    missing_ids: list[str] = field(default_factory=list)

    @property
    def checkable(self) -> int:
        """Items whose text score.py will use for the citation check."""
        return self.with_text - len(self.hash_mismatch_ids)

    def label(self) -> str:
        """Comparability key: runs with different labels are not compared directly."""
        return (f"{self.checkable}/{self.n_items} text (hash ok {self.hash_match}, mismatch "
                f"{len(self.hash_mismatch_ids)}, unverified {len(self.unverified_ids)}, missing "
                f"{len(self.missing_ids)})")

    def view(self) -> dict:
        return {"n_items": self.n_items, "with_text": self.with_text, "checkable": self.checkable,
                "hash_match": self.hash_match, "hash_mismatch_ids": self.hash_mismatch_ids,
                "unverified_ids": self.unverified_ids, "missing_ids": self.missing_ids, "label": self.label(),
                "policy": "text null -> score.py skips the citation check; hash mismatch -> passed as null "
                          "(not treated as verified full text); scorer unchanged"}


def scoring_items(rows: list[dict], ids: Optional[set[str]] = None) -> tuple[list[dict], Coverage]:
    """Rows for score.py --items (mismatched text nulled) and the coverage record, restricted to `ids`."""
    rows = [r for r in rows if ids is None or r["item_id"] in ids]
    cov = Coverage(n_items=len(rows), with_text=0, hash_match=0)
    out = []
    for r in rows:
        t = r.get("text")
        if not t:
            cov.missing_ids.append(r["item_id"])
            out.append({"item_id": r["item_id"], "text": None})
            continue
        cov.with_text += 1
        want = r.get("text_sha256")
        if want is None:
            cov.unverified_ids.append(r["item_id"])
        elif sha256_text(t) == want:
            cov.hash_match += 1
        else:
            cov.hash_mismatch_ids.append(r["item_id"])
            t = None
        out.append({"item_id": r["item_id"], "text": t})
    return out, cov


# ---------- the official scorer ----------
def run_scorer(gold: Path, pred: Path, items: Optional[Path]) -> str:
    """score.py's stdout, verbatim. Isolated interpreter; the scorer file is never modified."""
    cmd = [sys.executable, "-I", str(SCORER), "--gold", str(gold), "--pred", str(pred)]
    if items is not None:
        cmd += ["--items", str(items)]
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout


# ---------- internal diagnostics (not official metrics) ----------
def _tokens_overlap(p: Optional[str], g: Optional[str]) -> float:
    """Token-overlap F1 used only to decide whether a span 'located' the gold quote; not reported as a metric."""
    a, b = (p or "").lower().split(), (g or "").lower().split()
    if not a or not b:
        return 0.0
    c = sum((Counter(a) & Counter(b)).values())
    if not c:
        return 0.0
    pr, rc = c / len(a), c / len(b)
    return 2 * pr * rc / (pr + rc)


def diagnostics(gold_rows: Iterable[dict], pred_rows: Iterable[dict], texts: dict[str, Optional[str]]) -> dict:
    """Error lists grouped by score.py's seven metrics, aspect precision/recall, and the three priority counts."""
    gold = {r["item_id"]: r for r in gold_rows}
    pred = {r["item_id"]: r for r in pred_rows}
    errs: dict[str, list[dict]] = {m: [] for m in METRICS}
    tp = fp = fn = 0
    for iid in sorted(gold):
        g, p = gold[iid], {**EMPTY, **pred.get(iid, {})}
        if p["signal_type"] != g["signal_type"]:
            errs["signal_macro_f1"].append({"item_id": iid, "gold": g["signal_type"], "pred": p["signal_type"]})
        if p["actionable"] != g["actionable"]:
            errs["actionable_f1"].append({"item_id": iid, "gold": g["actionable"], "pred": p["actionable"]})
        text = texts.get(iid)
        for a in ASPECTS:
            ga, pa = g.get(a), p.get(a)
            if ga and not pa:
                fn += 1
                errs["aspect_f1"].append({"item_id": iid, "aspect": a, "kind": "missed", "gold_span": ga["span"]})
            elif pa and not ga:
                fp += 1
                errs["aspect_f1"].append({"item_id": iid, "aspect": a, "kind": "extra", "pred_span": pa.get("span")})
            elif ga and pa:
                tp += 1
                if int(pa.get("polarity", 0)) != ga["polarity"]:
                    errs["polarity_qwk"].append({"item_id": iid, "aspect": a, "gold": ga["polarity"],
                                                 "pred": pa.get("polarity")})
                if pa.get("speaker") != ga["speaker"]:
                    errs["speaker_accuracy"].append({"item_id": iid, "aspect": a, "gold": ga["speaker"],
                                                     "pred": pa.get("speaker")})
                ov = _tokens_overlap(pa.get("span"), ga["span"])
                if ov < 1.0:
                    errs["span_f1"].append({"item_id": iid, "aspect": a, "token_overlap": round(ov, 3),
                                            "gold_span": ga["span"], "pred_span": pa.get("span")})
            if pa and text and not (pa.get("span") and pa["span"] in text):
                errs["citation_validity"].append({"item_id": iid, "aspect": a, "pred_span": pa.get("span")})
    prec = tp / (tp + fp) if tp + fp else None
    rec = tp / (tp + fn) if tp + fn else None
    missed = sum(e["kind"] == "missed" for e in errs["aspect_f1"])
    located = {(e["item_id"], e["aspect"]) for e in errs["span_f1"] + errs["citation_validity"]}
    return {
        "label": "internal diagnostics; not official metrics",
        "aspect": {"tp": tp, "fp": fp, "fn": fn,
                   "precision": round(prec, 4) if prec is not None else None,
                   "recall": round(rec, 4) if rec is not None else None},
        "priority": {"aspect_missed": missed, "citation_location": len(located),
                     "speaker_attribution": len(errs["speaker_accuracy"])},
        "error_counts": {m: len(v) for m, v in errs.items()},
        "errors": errs,
    }


# ---------- cost per 100 items ----------
def cost_per_100(throughput: Optional[dict], elapsed_s: Optional[float], n_items: int,
                 cost_per_hour_usd: Optional[str], hardware: str) -> dict:
    """Seconds and (only when an hourly rate is given) USD per 100 items. Missing inputs -> '未计算', never 0."""
    secs = None
    basis = None
    if throughput and throughput.get("by_host"):
        done = sum(h["items_done"] for h in throughput["by_host"].values())
        tot = sum(h["total_s"] for h in throughput["by_host"].values())
        if done:
            secs, basis = tot / done * 100, "sum of per-item wall clock (throughput.json) / items x 100"
    elif elapsed_s is not None and n_items:
        secs, basis = elapsed_s / n_items * 100, "pipeline wall clock / items x 100"
    usd: object = "未计算"
    if secs is not None and cost_per_hour_usd not in (None, ""):
        usd = round(secs / 3600 * float(cost_per_hour_usd), 4)
    return {"seconds_per_100_items": round(secs, 1) if secs is not None else "未计算",
            "cost_per_100_items_usd": usd,
            "counted": {"hardware": hardware, "time": basis or "未计算",
                        "hourly_rate_usd": cost_per_hour_usd if cost_per_hour_usd not in (None, "") else "未提供",
                        "excluded": "model download, setup, human review, idle time"}}


# ---------- hour-9 time plan ----------
@dataclass(frozen=True)
class Workload:
    name: str
    items: int


def plan_schedule(deadline: dt.datetime, items_per_hour: dict[str, float], workloads: list[Workload],
                  overhead_h: float, batch_start: dt.datetime, min_lead_h: float = 3.0) -> dict:
    """Estimated total time = items / sum of machine throughputs + merge, checks, retries and safety margin.

    The final batch must start more than `min_lead_h` hours before the deadline (SPEC numeric table)."""
    thr = sum(v for v in items_per_hour.values() if v)
    if thr <= 0:
        raise ValueError("no measured throughput")
    per = {w.name: {"items": w.items, "hours": round(w.items / thr, 3)} for w in workloads}
    infer_h = sum(w.items for w in workloads) / thr
    total_h = infer_h + overhead_h
    end = batch_start + dt.timedelta(hours=total_h)
    lead_h = (deadline - batch_start).total_seconds() / 3600
    return {"deadline": deadline.isoformat(), "items_per_hour_by_host": items_per_hour,
            "items_per_hour_total": round(thr, 1), "workloads": per, "inference_h": round(infer_h, 3),
            "overhead_h": overhead_h, "estimated_total_h": round(total_h, 3),
            "final_batch_start": batch_start.isoformat(), "final_batch_end": end.isoformat(),
            "start_lead_h": round(lead_h, 2), "buffer_after_end_h": round((deadline - end).total_seconds() / 3600, 2),
            "ok": lead_h > min_lead_h and end < deadline, "min_lead_h": min_lead_h}


# ---------- report ----------
def _fmt(v) -> str:
    if v is None:
        return "null（不可计算）"
    return str(v)


def render_report(run_id: str, side: str, score_raw: dict, cov: Coverage, diag: dict, cost: dict,
                  sources: dict) -> str:
    allm = score_raw["all"]
    lines = [f"# Evaluation — {run_id}", "",
             f"- 评分侧：{side}（{'开发侧 39 条' if side == 'dev' else '留出侧，MR 24 一次性运行'}）",
             f"- 正文覆盖：{cov.label()}。覆盖范围不同的成绩不直接比较。",
             "- 数字逐字取自 score_raw.json（score.py 原始输出），不重算。", "",
             "## 官方七项指标与 composite（score.py）", "", "| 指标 | 名称 | 值 |", "|---|---|---|"]
    for m in METRICS:
        lines.append(f"| {METRIC_LABELS[m]} | {m} | {_fmt(allm.get(m))} |")
    lines += [f"| **composite** | composite | **{_fmt(allm.get('composite'))}** |", "",
              f"n_items {allm.get('n_items')}，n_predicted {allm.get('n_predicted')}，"
              f"n_aspects_gold {allm.get('n_aspects_gold')}，n_aspects_matched {allm.get('n_aspects_matched')}。", "",
              COMPOSITE_NOTE, ""]
    if "human_reviewed_only" in score_raw:
        h = score_raw["human_reviewed_only"]
        lines += ["## 人工复核子集（score.py human_reviewed_only；子集诊断，不是独立验证）", "",
                  f"n_items {h.get('n_items')}；composite {_fmt(h.get('composite'))}；"
                  + "；".join(f"{m} {_fmt(h.get(m))}" for m in METRICS), ""]
    if cov.hash_mismatch_ids or cov.missing_ids or cov.unverified_ids:
        lines += ["正文缺失：" + (", ".join(cov.missing_ids) or "无") + "；哈希不匹配（按缺失处理）："
                  + (", ".join(cov.hash_mismatch_ids) or "无") + "；无官方哈希可比："
                  + (", ".join(cov.unverified_ids) or "无"), ""]
    a = diag["aspect"]
    lines += ["## 内部诊断（非官方指标）", "",
              f"- 方面精确率 {_fmt(a['precision'])}，召回率 {_fmt(a['recall'])}（TP {a['tp']} / FP {a['fp']} / FN {a['fn']}）",
              f"- 三类优先问题：方面漏检 {diag['priority']['aspect_missed']}；引用定位 "
              f"{diag['priority']['citation_location']}；发言者归属 {diag['priority']['speaker_attribution']}",
              "", "| 指标 | 错误条目数 |", "|---|---|"]
    for m in METRICS:
        lines.append(f"| {m} | {diag['error_counts'][m]} |")
    lines += ["", "逐条错误清单见同目录 evaluation.json `diagnostics.errors`。", "",
              "## 成本（每 100 条）", "",
              f"- 耗时：{cost['seconds_per_100_items']} 秒；费用：{cost['cost_per_100_items_usd']}（USD）",
              f"- 计入：硬件 {cost['counted']['hardware']}；耗时口径 {cost['counted']['time']}；"
              f"小时费率 {cost['counted']['hourly_rate_usd']}；未计入 {cost['counted']['excluded']}", "",
              "## 来源", ""]
    lines += [f"- {k}: {v}" for k, v in sources.items()]
    return "\n".join(lines) + "\n"
