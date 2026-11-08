"""Per-item error breakdown vs data/dev_subset.jsonl gold. Read-only; prints to stdout."""
import sys
from collections import Counter

from s2d.io import REPO, read_jsonl
from s2d.models import ASPECTS

gold = {r["item_id"]: r for r in read_jsonl(REPO / "data/dev_subset.jsonl")}
pred = {r["item_id"]: r for r in read_jsonl(sys.argv[1])}
sig, fn, fp, spk, pol = Counter(), Counter(), Counter(), Counter(), Counter()
for i, g in sorted(gold.items()):
    p = pred.get(i, {})
    lines = []
    if p.get("signal_type", "none") != g["signal_type"]:
        sig[(g["signal_type"], p.get("signal_type", "none"))] += 1
        lines.append(f"signal {g['signal_type']} -> {p.get('signal_type', 'none')}")
    if p.get("actionable", "no") != g["actionable"]:
        lines.append(f"actionable {g['actionable']} -> {p.get('actionable', 'no')}")
    for a in ASPECTS:
        ga, pa = g.get(a), p.get(a)
        if ga and not pa:
            fn[a] += 1; lines.append(f"{a}: MISSED gold span={ga['span']!r}")
        elif pa and not ga:
            fp[a] += 1; lines.append(f"{a}: EXTRA span={pa['span']!r}")
        elif ga and pa:
            if ga["speaker"] != pa["speaker"]:
                spk[(ga["speaker"], pa["speaker"])] += 1; lines.append(f"{a}: speaker {ga['speaker']} -> {pa['speaker']}")
            if ga["polarity"] != pa["polarity"]:
                pol[ga["polarity"] - pa["polarity"]] += 1; lines.append(f"{a}: polarity {ga['polarity']} -> {pa['polarity']}")
            if ga["span"] != pa["span"]:
                lines.append(f"{a}: span gold={ga['span']!r} pred={pa['span']!r}")
    if lines:
        print(f"\n{i} [{g['source']}]"); print("  " + "\n  ".join(lines))
print("\nsignal confusions:", sig.most_common(8))
print("aspect FN:", dict(fn), " FP:", dict(fp))
print("speaker confusions:", spk.most_common(6))
print("polarity gold-pred deltas:", dict(pol))
