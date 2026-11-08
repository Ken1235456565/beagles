#!/usr/bin/env bash
# PREPARE PHASE (needs network). Fills PubMed abstracts with the official tool, into data/rehydrated/.
# Official originals are never modified. Records source, tool hash and per-file mismatch counts.
set -euo pipefail
cd "$(dirname "$0")/../.."
out=data/rehydrated
mkdir -p "$out"
cp data/official/data/test_inputs.jsonl data/official/data/unlabeled.jsonl data/dev_subset.jsonl "$out/"
python3 -I data/official/tools/rehydrate.py "$out/test_inputs.jsonl" "$out/dev_subset.jsonl" "$out/unlabeled.jsonl" | tee "$out/rehydrate.log"
rm "$out/test_inputs.jsonl" "$out/unlabeled.jsonl" "$out/dev_subset.jsonl"
python3 -I - "$out" <<'PY'
import hashlib, json, sys, datetime, pathlib
out = pathlib.Path(sys.argv[1]); rep = {"date": datetime.datetime.now().isoformat(timespec="seconds"),
  "source": "NCBI E-utilities efetch via data/official/tools/rehydrate.py",
  "tool_sha256": hashlib.sha256(pathlib.Path("data/official/tools/rehydrate.py").read_bytes()).hexdigest(), "files": {}}
for f in sorted(out.glob("*.full.jsonl")):
    rows = [json.loads(l) for l in f.open()]
    pub = [r for r in rows if r["source"] == "pubmed"]
    ok = sum(bool(r.get("text")) and hashlib.sha256(r["text"].encode()).hexdigest() == r["text_sha256"] for r in pub)
    rep["files"][f.name] = {"sha256": hashlib.sha256(f.read_bytes()).hexdigest(), "pubmed": len(pub), "hash_ok": ok}
(out / "PROVENANCE.json").write_text(json.dumps(rep, indent=1) + "\n"); print(json.dumps(rep["files"], indent=1))
PY
