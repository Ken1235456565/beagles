"""Replays a recorded (synthetic) model response file through the real pipeline. No model is loaded."""
import json

from pipeline import run
from s2d import checks
from s2d.io import REPO, read_jsonl

ITEMS = REPO / "tests/fixtures/replay_items.jsonl"
REC = REPO / "tests/recordings/replay_basic.json"
EXPECTED = REPO / "tests/fixtures/replay_expected.jsonl"


def test_replay_matches_expected(tmp_path):
    out = tmp_path / "pred.jsonl"
    run.main(["--items", str(ITEMS), "--out", str(out), "--backend", "replay", "--recording", str(REC)])
    got, want = read_jsonl(out), read_jsonl(EXPECTED)
    assert got == want, "pipeline output changed; if intended, regenerate via `make record` and check the diff"
    texts = {r["item_id"]: r["text"] for r in read_jsonl(ITEMS)}
    assert checks.check_prediction_rows(got, texts, {r["item_id"] for r in read_jsonl(ITEMS)}) == []
    meta = json.loads((tmp_path / "pred.jsonl.meta.json").read_text())
    assert meta["failures"] == [] and "NW-0007" in meta["notes"]   # paraphrased span was dropped, not kept
