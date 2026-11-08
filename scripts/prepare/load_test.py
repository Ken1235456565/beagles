"""MR 04 load test: start llama-server for one pinned model, run one unlabeled item under a minimal JSON Schema.

  python scripts/prepare/load_test.py --model-id <id> [--models config/models.json] [--models-dir models]
         [--item-id U-NW-00001] [--port 8091] [--ctx 8192] [--out outputs/scratch/load_test.jsonl]

Lives in scripts/prepare/ because it is part of model bring-up; it talks only to 127.0.0.1.
Prints one JSON result line (and appends it to --out): repo, revision, sha256 check, llama.cpp version,
load result, structured-output result, timings, memory (process RSS/footprint + llama.cpp buffer sizes).
The official schema is wired in at MR 09; this test uses MINIMAL_SCHEMA only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import typing

import jsonschema

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
from s2d.models import SignalType  # noqa: E402  (contract enum; no local copy)

SIGNAL_TYPES = list(typing.get_args(SignalType))
MINIMAL_SCHEMA = {
    "type": "object",
    "properties": {
        "signal_type": {"type": "string", "enum": SIGNAL_TYPES},
        "actionable": {"type": "string", "enum": ["yes", "no"]},
        "comment": {"type": "string", "maxLength": 160},
    },
    "required": ["signal_type", "actionable", "comment"],
    "additionalProperties": False,
}
REQUIRED_FIELDS = ["id", "role", "repo", "revision", "file", "sha256", "quant", "license", "chat_template",
                   "llama_cpp_commit"]
# llama.cpp `common_memory_breakdown_print` rows (needs -lv 4), e.g.
#   |   - MTL0 (Apple M1 Max) | 53084 = 53083 + (4244 =  3448 +     640 +     155) +       -4243 |
#   |   - Host                |                   316 =   260 +       0 +      56                |
BREAKDOWN_RE = re.compile(r"\|\s+- (.+?)\s+\|[^|]*?(\d+) =\s+(\d+) \+\s+(\d+) \+\s+(\d+)\)?")


def load_models(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def find_model(cfg: dict, model_id: str) -> dict:
    for m in cfg["models"]:
        if m["id"] == model_id:
            return m
    raise SystemExit(f"unknown model id {model_id!r}; known: {[m['id'] for m in cfg['models']]}")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pick_item(path: Path, item_id: str | None) -> dict:
    with path.open(encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            if (item_id is None and row.get("text")) or row["item_id"] == item_id:
                return row
    raise SystemExit(f"no usable unlabeled item ({item_id or 'first with text'})")


def http_json(url: str, body: dict | None = None, timeout: float = 600) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def proc_memory_mib(pid: int) -> dict:
    out = {}
    try:
        rss_kb = int(subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True).stdout)
        out["rss_mib"] = round(rss_kb / 1024, 1)
    except ValueError:
        pass
    fp = subprocess.run(["footprint", "-p", str(pid)], capture_output=True, text=True).stdout  # macOS only
    m = re.search(r"Footprint:\s*([\d.]+)\s*(KB|MB|GB)", fp)
    if m:
        out["phys_footprint_mib"] = round(float(m.group(1)) * {"KB": 1 / 1024, "MB": 1, "GB": 1024}[m.group(2)], 1)
    return out


def parse_breakdown(log: str) -> dict:
    """Last memory breakdown llama.cpp printed: {device: {self, model, context(KV), compute}} in MiB."""
    rows: dict[str, dict] = {}
    for dev, total, model, ctx, comp in BREAKDOWN_RE.findall(log):
        rows[dev.strip()] = {"self": int(total), "model": int(model), "context_kv": int(ctx), "compute": int(comp)}
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-id", required=True)
    ap.add_argument("--models", default="config/models.json")
    ap.add_argument("--models-dir", default="models")
    ap.add_argument("--items", default="data/official/data/unlabeled.jsonl")
    ap.add_argument("--item-id")
    ap.add_argument("--port", type=int, default=8091)
    ap.add_argument("--ctx", type=int, default=8192)
    ap.add_argument("--max-tokens", type=int, default=256)
    ap.add_argument("--server-bin", default="llama-server")
    ap.add_argument("--out", default="outputs/scratch/load_test.jsonl")
    args = ap.parse_args(argv)

    cfg = load_models(REPO / args.models)
    model = find_model(cfg, args.model_id)
    gguf = (REPO / args.models_dir / model["file"]) if not Path(args.models_dir).is_absolute() \
        else Path(args.models_dir) / model["file"]
    res: dict = {k: model[k] for k in ("id", "repo", "revision", "file", "quant", "license")}
    res["chat_template_args"] = model["chat_template"]["server_args"]
    res["ctx"] = args.ctx
    version = subprocess.run([args.server_bin, "--version"], capture_output=True, text=True)
    res["llama_cpp_version"] = (version.stdout + version.stderr).strip().splitlines()[0]
    res["host"] = subprocess.run(["hostname", "-s"], capture_output=True, text=True).stdout.strip()

    if not gguf.exists():
        res.update(load_ok=False, error=f"missing weights {model['file']}")
        return finish(res, args.out)
    digest = sha256(gguf)
    res["sha256"], res["sha256_ok"] = digest, digest == model["sha256"]
    res["file_mib"] = round(gguf.stat().st_size / 2**20, 1)
    if not res["sha256_ok"]:
        res.update(load_ok=False, error="sha256 mismatch with config/models.json")
        return finish(res, args.out)

    item = pick_item(REPO / args.items, args.item_id)
    res["item_id"] = item["item_id"]
    log_path = REPO / "outputs" / "scratch" / f"load_test-{model['id']}.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [args.server_bin, "-m", str(gguf), "--host", "127.0.0.1", "--port", str(args.port),
           "-c", str(args.ctx), "-lv", "4", *model["chat_template"]["server_args"]]
    t0 = time.time()
    with log_path.open("w") as log:
        srv = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{args.port}"
    try:
        while time.time() - t0 < 300:
            if srv.poll() is not None:
                break
            try:
                if http_json(base + "/health", timeout=2).get("status") == "ok":
                    break
            except Exception:
                time.sleep(0.5)
        res["load_s"] = round(time.time() - t0, 2)
        if srv.poll() is not None:
            res.update(load_ok=False, error=f"llama-server exited {srv.returncode}",
                       log_tail=log_path.read_text(errors="replace")[-1500:])
            return finish(res, args.out)
        res["load_ok"] = True
        res["mem_after_load"] = proc_memory_mib(srv.pid)
        props = http_json(base + "/props")
        tmpl = props.get("chat_template") or ""
        res["chat_template_sha256"] = hashlib.sha256(tmpl.encode()).hexdigest()[:16]
        res["chat_template_head"] = tmpl[:120]

        messages = [
            {"role": "system", "content": "You label public evidence about oncology drugs. Reply with JSON only."},
            {"role": "user", "content": f"Title: {item.get('title') or ''}\n\nText:\n{item['text']}\n\n"
                                        "Give signal_type, actionable (yes/no) and a short comment (<=20 words)."},
        ]
        body = {"messages": messages, "temperature": 0, "seed": 0, "max_tokens": args.max_tokens,
                "response_format": {"type": "json_schema", "json_schema": {"name": "minimal", "schema": MINIMAL_SCHEMA}}}
        t1 = time.time()
        out = http_json(base + "/v1/chat/completions", body)
        res["infer_s"] = round(time.time() - t1, 2)
        res["usage"] = out.get("usage")
        res["timings"] = {k: out.get("timings", {}).get(k) for k in ("prompt_per_second", "predicted_per_second")}
        content = out["choices"][0]["message"]["content"]
        res["raw"] = content
        try:
            obj = json.loads(content)
            jsonschema.validate(obj, MINIMAL_SCHEMA)
            res["structured_ok"] = True
        except (json.JSONDecodeError, jsonschema.ValidationError) as e:
            res.update(structured_ok=False, structured_error=str(e)[:300])
        res["mem_after_infer"] = proc_memory_mib(srv.pid)
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=20)
        except subprocess.TimeoutExpired:
            srv.kill()
    res["llama_memory_breakdown_mib"] = parse_breakdown(log_path.read_text(errors="replace"))
    return finish(res, args.out)


def finish(res: dict, out: str) -> int:
    line = json.dumps(res, ensure_ascii=False)
    print(line)
    p = REPO / out
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(line + "\n")
    return 0 if res.get("load_ok") and res.get("structured_ok") else 1


if __name__ == "__main__":
    sys.exit(main())
