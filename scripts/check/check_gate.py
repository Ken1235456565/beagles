"""CI score gate (docs/agent/CI.md, layers 2 and 3).

  python scripts/check/check_gate.py <run_dir> ci/baseline.json

Reads the run directory written by scripts/runs/score_dev.py (score_raw.json = score.py stdout verbatim,
manifest.json) and the baseline, and exits 1 with one line per failed condition:
  prompt / model / decoding differ from the baseline (the replay is stale), text coverage has no baseline entry,
  composite below the coverage's composite_min - tolerance, failure rate above max_failure_rate.
Never recomputes a metric: composite is read from score_raw.json "all".
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

STALE = "prompt or output schema changed: replay is stale, re-record it from a live run (docs/agent/CI.md)"


def coverage_key(text_coverage: str) -> str:
    """'22/39 text (hash ok 22, ...)' -> '22/39 text'."""
    return " ".join(text_coverage.split()[:2])


def expected_prompt(baseline: dict, cov: str) -> str:
    """MR 19: the BM25 example pool holds only dev items whose text is present, so without the local PubMed text
    (GitHub runner) the prompt hash differs; `prompt_sha256_by_coverage` names it, else `prompt_sha256`."""
    return baseline.get("prompt_sha256_by_coverage", {}).get(cov, baseline["prompt_sha256"])


def gate(run_dir: Path, baseline: dict) -> tuple[list[str], str]:
    score = json.loads((run_dir / "score_raw.json").read_text(encoding="utf-8"))["all"]
    man = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    code, model, data = man["code_config"], man["model_runtime"] or {}, man["data_scoring"]
    errors = []
    cov = coverage_key(data["text_coverage"])
    if code.get("prompt_sha256") != expected_prompt(baseline, cov):
        errors.append(STALE)
    if model.get("sha256") != baseline["model_sha256"]:
        errors.append("model file changed: replay is stale, re-record it from a live run (docs/agent/CI.md)")
    if code.get("decoding") != baseline["decoding"]:
        errors.append("decoding parameters changed: replay is stale, re-record it from a live run (docs/agent/CI.md)")
    entry = baseline["composite_min"].get(cov)
    comp = score.get("composite")
    if entry is None:
        errors.append(f"no baseline for text coverage {cov!r} (known: {', '.join(baseline['composite_min'])})")
    elif comp is None or comp < entry["value"] - baseline["tolerance"]:
        errors.append(f"composite {comp} < {entry['value']} (coverage {cov}, tolerance {baseline['tolerance']})")
    n = man["data_scoring"].get("n_items") or man.get("sample_scope", {}).get("n_items") or score["n_items"]
    rate = data["n_failures"] / n if n else 1.0
    if rate > baseline["max_failure_rate"]:
        errors.append(f"failure rate {rate:.2%} > {baseline['max_failure_rate']:.0%} (FALLBACK-001)")
    return errors, f"composite {comp} (coverage {cov}, min {entry['value'] if entry else 'n/a'}), failures {rate:.2%}"


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 2
    run_dir, base = Path(argv[0]), json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    errors, summary = gate(run_dir, base)
    if errors:
        print("score gate FAILED: " + summary)
        print("\n".join("  - " + e for e in errors))
        return 1
    print("score gate passed: " + summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
