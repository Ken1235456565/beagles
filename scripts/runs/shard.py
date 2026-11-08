"""MR 21: split one workload across machines in proportion to their measured throughput (never an even split).

  python scripts/runs/shard.py --items REL --workload NAME --throughput HOST=REL/throughput.json [...]
                               [--rate HOST=ITEMS_PER_HOUR ...] [--start ISO] [--plan-dir REL]

- Rates come from MR 11 throughput.json files (`by_host[HOST].items_per_hour`, measured on that machine) or an
  explicit --rate taken from a sustained-load test; a machine without a measured rate gets nothing.
- Workloads are planned separately (scoring: test 240 + dev 60; trend: unlabeled 1,733; experiment reruns): one
  plan per --workload, so the three are never mixed in one allocation.
- Allocation: weighted round-robin over the input order (each item goes to the host whose finish time after taking it
  is earliest), so long and short materials are spread instead of cut into contiguous blocks.

Writes <plan-dir>/plan.json (hosts, rates and their source, item counts, estimated hours and finish times) and
<plan-dir>/<host>.ids (one item_id per line). Each host then runs MR 11's predict.py unchanged:
  python scripts/runs/predict.py --items REL --ids "$(paste -sd, <plan-dir>/<host>.ids)" \
      --out outputs/predictions/shards/<workload>-<host>.jsonl --work-dir outputs/batch/<workload>-<host>
and scripts/runs/merge_predictions.py checks and merges the shards.
Default plan dir: outputs/shards/<workload>/.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from s2d.io import REPO, read_jsonl, sha256_file


def resolve(p: str | Path) -> Path:
    p = Path(p)
    return p if p.is_absolute() else REPO / p


def rel(p: Path) -> str:
    for a, b in ((p.absolute(), REPO.absolute()), (p.resolve(), REPO.resolve())):
        try:
            return str(a.relative_to(b))
        except ValueError:
            pass
    return p.name


def rate_from_throughput(path: Path, host: str) -> float:
    tp = json.loads(path.read_text())
    h = tp.get("by_host", {}).get(host)
    if not h or not h.get("items_per_hour"):
        raise ValueError(f"{rel(path)} has no measured items_per_hour for host {host!r}")
    return float(h["items_per_hour"])


def allocate(ids: list[str], rates: dict[str, float]) -> dict[str, list[str]]:
    """Weighted round-robin: each item goes to the host that would finish it earliest. Deterministic."""
    rates = {h: r for h, r in rates.items() if r and r > 0}
    if not rates:
        raise ValueError("no host with a measured throughput > 0")
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate item_id in the input set")
    out: dict[str, list[str]] = {h: [] for h in sorted(rates)}
    for iid in ids:
        h = min(sorted(rates), key=lambda x: ((len(out[x]) + 1) / rates[x], x))
        out[h].append(iid)
    return out


def plan(ids: list[str], rates: dict[str, float], sources: dict[str, str], workload: str, items_file: str,
         items_sha256: str, start: dt.datetime) -> dict:
    alloc = allocate(ids, rates)
    hosts = {}
    for h, got in alloc.items():
        hours = len(got) / rates[h]
        hosts[h] = {"items": len(got), "items_per_hour": rates[h], "rate_source": sources[h],
                    "estimated_hours": round(hours, 3),
                    "estimated_finish": (start + dt.timedelta(hours=hours)).isoformat(timespec="minutes"),
                    "ids_file": f"{h}.ids"}
    return {"workload": workload, "items_file": items_file, "items_sha256": items_sha256, "n_items": len(ids),
            "start": start.isoformat(timespec="minutes"), "hosts": hosts,
            "estimated_hours": max(v["estimated_hours"] for v in hosts.values()),
            "basis": "allocation by measured items/hour (MR 11 throughput.json or sustained-load --rate); "
                     "hosts without a measured rate get no items; overhead (merge, checks, retries) not included"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Plan shards by measured throughput.")
    ap.add_argument("--items", required=True)
    ap.add_argument("--workload", required=True, help="scoring | trend | reruns | ... (one plan per workload)")
    ap.add_argument("--throughput", action="append", default=[], help="HOST=throughput.json (MR 11)")
    ap.add_argument("--rate", action="append", default=[], help="HOST=items_per_hour from a sustained-load test")
    ap.add_argument("--ids", help="comma-separated subset of item_ids (e.g. experiment reruns)")
    ap.add_argument("--start", help="ISO start time for the finish estimates; default now")
    ap.add_argument("--plan-dir")
    args = ap.parse_args(argv)

    rates, sources = {}, {}
    try:
        for spec in args.throughput:
            host, path = spec.split("=", 1)
            rates[host], sources[host] = rate_from_throughput(resolve(path), host), f"throughput.json {rel(resolve(path))}"
        for spec in args.rate:
            host, val = spec.split("=", 1)
            rates[host], sources[host] = float(val), "--rate (sustained-load test)"
        items = resolve(args.items)
        ids = [r["item_id"] for r in read_jsonl(items)]
        if args.ids:
            keep = set(args.ids.split(","))
            ids = [i for i in ids if i in keep]
        start = dt.datetime.fromisoformat(args.start) if args.start else dt.datetime.now()
        p = plan(ids, rates, sources, args.workload, rel(items), sha256_file(items), start)
    except ValueError as e:
        print(f"shard: {e}", file=sys.stderr)
        return 2
    plan_dir = resolve(args.plan_dir) if args.plan_dir else REPO / "outputs/shards" / args.workload
    plan_dir.mkdir(parents=True, exist_ok=True)
    alloc = allocate(ids, rates)
    for h, got in alloc.items():
        (plan_dir / f"{h}.ids").write_text("".join(i + "\n" for i in got))
    (plan_dir / "plan.json").write_text(json.dumps(p, indent=1) + "\n")
    print(json.dumps(p, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
