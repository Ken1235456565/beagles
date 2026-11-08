"""MR 05: ingest items into internal records with sentence IDs and character offsets.

    python -m s2d.ingest --out outputs/internal/records.jsonl [--rehydrated-dir data/rehydrated]
    python -m s2d.ingest --date-report docs/reports/date-distribution.md [--check]

Reads the official/dev inputs (and the local rehydrated snapshot when present); never rewrites them.
The records file holds abstract text, so it lives under the gitignored outputs/internal/.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Iterable

from cite import sentence_bounds
from s2d.io import REPO, read_jsonl, write_jsonl
from s2d.records import InternalRecord, Sentence
from s2d.rehydration import COLLECTIONS, body_status

_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def dedupe_key(row: dict) -> str:
    """DEDUPE-001: each FAERS safety report counts on its own; otherwise same source + same text = same material."""
    if row["source"] == "fda_event":
        return f"fda_event:{row['source_id']}"
    return f"{row['source']}:{row['text_sha256']}"


def split_sentences(item_id: str, text: str | None) -> list[Sentence]:
    if not text:
        return []
    out = []
    for s, e in sentence_bounds(text):
        # trim surrounding whitespace by moving offsets, never by editing the text
        while s < e and text[s].isspace():
            s += 1
        while e > s and text[e - 1].isspace():
            e -= 1
        if s < e:
            out.append(Sentence(sid=f"{item_id}#s{len(out):03d}", start=s, end=e, text=text[s:e]))
    return out


def to_record(row: dict, collection: str) -> InternalRecord:
    status = body_status(row)
    text = row.get("text")
    pub = row.get("published")
    known = bool(pub) and bool(_DATE.match(pub))
    return InternalRecord(
        item_id=row["item_id"], collection=collection, source=row["source"], source_id=row["source_id"],
        url=row["url"], title=row["title"], product=row["product"],
        published=pub if known else None, date_known=known,
        text=text, text_sha256=row["text_sha256"], body_status=status,
        score_text=" ".join(text.lower().split()) if text is not None else None,
        sentences=split_sentences(row["item_id"], text) if status != "missing" else [],
        dedupe_key=dedupe_key(row),
        error_state=None if status == "ok" else f"body_{status}",
    )


def load_rows(rehydrated_dir: Path | None = None, root: Path = REPO) -> list[tuple[str, dict]]:
    """(collection, row) for every in-repo item; the rehydrated snapshot replaces the original row when present."""
    rdir = rehydrated_dir or root / "data/rehydrated"
    out = []
    for name, (orig, fname) in COLLECTIONS.items():
        snap = rdir / fname
        rows = read_jsonl(snap) if snap.exists() else read_jsonl(root / orig)
        out += [(name, r) for r in rows]
    return out


def ingest(pairs: Iterable[tuple[str, dict]]) -> list[InternalRecord]:
    recs = [to_record(r, c) for c, r in pairs]
    ids = [r.item_id for r in recs]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate item_id across collections")
    return recs


def date_distribution(recs: list[InternalRecord]) -> dict[str, Counter]:
    """collection -> Counter of 'YYYY-MM' (or 'unknown')."""
    dist: dict[str, Counter] = {}
    for r in recs:
        dist.setdefault(r.collection, Counter())[r.published[:7] if r.date_known else "unknown"] += 1
    return dist


def date_report(recs: list[InternalRecord]) -> str:
    dist = date_distribution(recs)
    cols = [c for c in COLLECTIONS if c in dist]
    months = sorted({m for c in dist.values() for m in c if m != "unknown"})
    L = ["# 语料日期分布（MR 05，供冻结趋势时间粒度）", "",
         "由 `python -m s2d.ingest --date-report` 生成；日期取官方 `published`，缺失或格式不符记为 unknown，不推测。", "",
         "| 月份 | " + " | ".join(cols) + " | 合计 |", "| --- | " + " | ".join("---" for _ in cols) + " | --- |"]
    for m in months + ["unknown"]:
        n = [dist[c].get(m, 0) for c in cols]
        L.append(f"| {m} | " + " | ".join(map(str, n)) + f" | {sum(n)} |")
    tot = [sum(dist[c].values()) for c in cols]
    L.append("| 合计 | " + " | ".join(map(str, tot)) + f" | {sum(tot)} |")
    by_q = Counter()
    for c in cols:
        for m, n in dist[c].items():
            if m != "unknown":
                by_q[f"{m[:4]}-Q{(int(m[5:7]) - 1) // 3 + 1}"] += n
    L += ["", "按季度合计（全部集合）：" + "，".join(f"{q} {n}" for q, n in sorted(by_q.items())), ""]
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", help="internal records JSONL (gitignored location, e.g. outputs/internal/records.jsonl)")
    ap.add_argument("--rehydrated-dir", default="data/rehydrated")
    ap.add_argument("--date-report", help="write the date distribution report here")
    ap.add_argument("--check", action="store_true", help="with --date-report: fail (2) if the file is stale")
    args = ap.parse_args(argv)
    rdir = Path(args.rehydrated_dir) if Path(args.rehydrated_dir).is_absolute() else REPO / args.rehydrated_dir
    recs = ingest(load_rows(rdir))
    st = Counter(r.body_status for r in recs)
    print(f"records={len(recs)} sentences={sum(len(r.sentences) for r in recs)} body={dict(sorted(st.items()))}")
    if args.out:
        out = Path(args.out) if Path(args.out).is_absolute() else REPO / args.out
        write_jsonl(out, (r.model_dump() for r in recs))
        print(f"wrote {args.out}")
    if args.date_report:
        p = Path(args.date_report) if Path(args.date_report).is_absolute() else REPO / args.date_report
        rep = date_report(recs)
        if args.check:
            if not p.exists() or p.read_text(encoding="utf-8") != rep:
                print(f"{args.date_report} is stale", file=sys.stderr)
                return 2
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(rep, encoding="utf-8")
            print(f"wrote {args.date_report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
