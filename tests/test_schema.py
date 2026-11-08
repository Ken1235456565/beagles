import copy
import json

import pytest

from s2d import checks
from s2d.io import REPO, read_jsonl

GOOD = {"item_id": "X-1", "signal_type": "safety", "actionable": "no",
        "efficacy": None, "safety": {"polarity": -1, "speaker": "hcp", "span": "Hepatotoxicity"},
        "convenience": None, "access_cost": None, "evidence_quality": None}


def test_sample_submission_is_valid():
    rows = read_jsonl(REPO / "data/official/sample_submission.jsonl")
    assert checks.check_prediction_rows(rows) == []


def test_good_row_passes():
    assert checks.check_prediction_rows([GOOD]) == []


@pytest.mark.parametrize("mutate", [
    lambda r: r.update(extra_field=1),                       # field whitelist
    lambda r: r.update(signal_type="other"),                 # enum
    lambda r: r.update(actionable="maybe"),
    lambda r: r["safety"].update(polarity=3),                # range
    lambda r: r["safety"].update(speaker="doctor"),
    lambda r: r["safety"].update(span="Hepato…toxicity"),    # ellipsis
    lambda r: r["safety"].update(note="x"),
    lambda r: r.pop("convenience"),                          # all five aspect keys required
    lambda r: r.update(comment=" ".join(["w"] * 21)),         # comment <= 20 words
])
def test_bad_rows_rejected(mutate):
    r = copy.deepcopy(GOOD)
    mutate(r)
    assert checks.check_prediction_rows([r]) != []


def test_comment_20_words_ok():
    r = dict(GOOD, comment=" ".join(["w"] * 20))
    assert checks.check_prediction_rows([r]) == []


def test_duplicate_and_id_set():
    probs = checks.check_prediction_rows([GOOD, GOOD], expected_ids={"X-1", "X-2"})
    assert any("duplicate" in p for p in probs) and any("missing" in p for p in probs)


def test_citation_checked_against_text():
    texts = {"X-1": "Reactions: Hepatotoxicity. Serious: yes."}
    assert checks.check_prediction_rows([GOOD], texts) == []
    bad = copy.deepcopy(GOOD); bad["safety"]["span"] = "hepatotoxicity"   # case differs
    assert checks.check_prediction_rows([bad], texts) != []


# ---------- MR 06: official schema, Pydantic consistency, writer ----------
import importlib.util

import jsonschema

from s2d.models import ASPECTS, PREDICTION_FIELDS, Prediction
from s2d.writer import (SubmissionError, build_submission, fallback_record, to_official, validate_official,
                        write_submission)

OFFICIAL_SCHEMA = json.loads((REPO / "data/official/schema/prediction.schema.json").read_text())


def _js_ok(r) -> bool:
    try:
        jsonschema.validate(r, OFFICIAL_SCHEMA)
        return True
    except jsonschema.ValidationError:
        return False


def _pd_ok(r) -> bool:
    try:
        validate_official(r)
        return True
    except Exception:  # noqa: BLE001 - any rejection counts
        return False


def test_dev_subset_gold_passes_as_format_samples():
    """39 dev-side gold records, reduced to official fields, pass both validators. Asserts counts only
    (no record content in the failure message)."""
    rows = read_jsonl(REPO / "data/dev_subset.jsonl")
    assert len(rows) == 39
    bad = 0
    for r in rows:
        line = {k: r[k] for k in PREDICTION_FIELDS if k in r}
        bad += not (_js_ok(line) and _pd_ok(line))
    assert bad == 0, f"{bad} dev gold records failed format validation"


def test_comment_19_words_ok():
    assert checks.check_prediction_rows([dict(GOOD, comment=" ".join(["w"] * 19))]) == []


_CASES = {
    "good": lambda r: None,
    "comment_19": lambda r: r.update(comment=" ".join(["w"] * 19)),
    "comment_20": lambda r: r.update(comment=" ".join(["w"] * 20)),
    "comment_21": lambda r: r.update(comment=" ".join(["w"] * 21)),
    "comment_null": lambda r: r.update(comment=None),
    "polarity_min": lambda r: r["safety"].update(polarity=-2),
    "polarity_max": lambda r: r["safety"].update(polarity=2),
    "polarity_below": lambda r: r["safety"].update(polarity=-3),
    "polarity_above": lambda r: r["safety"].update(polarity=3),
    "polarity_str": lambda r: r["safety"].update(polarity="1"),
    "polarity_bool": lambda r: r["safety"].update(polarity=True),
    "polarity_frac": lambda r: r["safety"].update(polarity=1.5),
    "span_empty": lambda r: r["safety"].update(span=""),
    "span_ellipsis": lambda r: r["safety"].update(span="a…b"),
    "item_id_empty": lambda r: r.update(item_id=""),
    "item_id_int": lambda r: r.update(item_id=5),
    "signal_bad": lambda r: r.update(signal_type="other"),
    "actionable_bool": lambda r: r.update(actionable=True),
    "speaker_bad": lambda r: r["safety"].update(speaker="doctor"),
    "aspect_extra": lambda r: r["safety"].update(note="x"),
    "aspect_list": lambda r: r.update(efficacy=[]),
    "aspect_missing": lambda r: r.pop("convenience"),
    "field_extra": lambda r: r.update(extra_field=1),
    "all_null": lambda r: r.update(safety=None),
}


@pytest.mark.parametrize("name", sorted(_CASES))
def test_json_schema_and_pydantic_agree(name):
    r = copy.deepcopy(GOOD)
    _CASES[name](r)
    assert _js_ok(r) == _pd_ok(r), f"{name}: schema={_js_ok(r)} pydantic={_pd_ok(r)}"


def test_pydantic_schema_snapshot():
    """Snapshot of Prediction.model_json_schema(). Updating tests/fixtures/prediction.schema.json needs human review
    (CONTRACTS.md §1); the official schema stays the source of truth."""
    snap = json.loads((REPO / "tests/fixtures/prediction.schema.json").read_text())
    assert Prediction.model_json_schema() == snap


def test_fallback_record_is_valid_and_scores_as_missing():
    fb = fallback_record("X-1")
    assert _js_ok(fb) and _pd_ok(fb)
    spec = importlib.util.spec_from_file_location("official_score", REPO / "data/official/scoring/score.py")
    score = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(score)
    gold = {r["item_id"]: r for r in read_jsonl(REPO / "data/dev_subset.jsonl")}
    ids = sorted(gold)
    half = {i: {k: gold[i][k] for k in PREDICTION_FIELDS if k in gold[i]} for i in ids[::2]}
    with_fb = {**half, **{i: fallback_record(i) for i in ids if i not in half}}
    a, b = score.score(gold, half), score.score(gold, with_fb)
    a.pop("n_predicted"), b.pop("n_predicted")
    assert a == b


def test_writer_keeps_official_fields_only():
    internal = dict(copy.deepcopy(GOOD), sentence_ids=["s1"], offsets=[[0, 5]], source="fda_event",
                    dedupe_key="k", error_state=None, body_status="ok", comment=None)
    line = to_official(internal)
    assert set(line) == set(PREDICTION_FIELDS) - {"comment"}
    assert line == {k: GOOD[k] for k in GOOD}


def test_writer_rejects_duplicates_unknown_and_missing():
    other = dict(copy.deepcopy(GOOD), item_id="X-2")
    with pytest.raises(SubmissionError, match="duplicate"):
        build_submission([GOOD, GOOD])
    with pytest.raises(SubmissionError, match="not in the input set"):
        build_submission([GOOD, other], expected_ids=["X-1"])
    with pytest.raises(SubmissionError, match="missing"):
        build_submission([GOOD], expected_ids=["X-1", "X-3"])
    with pytest.raises(Exception):
        build_submission([dict(GOOD, signal_type="other")])


def test_writer_fallback_opt_in_and_order(tmp_path):
    out = tmp_path / "sub.jsonl"
    fb = write_submission(out, [GOOD], expected_ids=["X-0", "X-1"], allow_fallback=True)
    assert fb == ["X-0"]
    lines = read_jsonl(out)
    assert [l["item_id"] for l in lines] == ["X-0", "X-1"]
    assert lines[0] == fallback_record("X-0") and checks.check_prediction_rows(lines) == []
    assert not list(tmp_path.glob(".*.tmp"))


def test_writer_failure_leaves_previous_file(tmp_path):
    out = tmp_path / "sub.jsonl"
    write_submission(out, [GOOD])
    before = out.read_text()
    with pytest.raises(SubmissionError):
        write_submission(out, [GOOD, GOOD])
    assert out.read_text() == before


def test_ui_fixtures_are_dev_inputs_and_pipeline_output():
    ui = REPO / "tests/fixtures/ui"
    items = read_jsonl(ui / "items.jsonl")
    dev = {r["item_id"]: r for r in read_jsonl(REPO / "data/dev_subset.jsonl")}
    input_fields = ["item_id", "source", "source_id", "url", "published", "product", "title", "text", "text_sha256"]
    for it in items:
        assert it["item_id"] in dev
        assert list(it) == input_fields                       # no gold labels in UI inputs
        assert it == {k: dev[it["item_id"]][k] for k in input_fields}   # text not rewritten or rehydrated
    preds = read_jsonl(ui / "predictions.jsonl")
    assert checks.check_prediction_rows(preds, {i["item_id"]: i["text"] for i in items},
                                        {i["item_id"] for i in items}, exact=False) == []
    meta = json.loads((ui / "predictions.jsonl.meta.json").read_text())
    from s2d.io import sha256_file
    assert meta["items_sha256"] == sha256_file(ui / "items.jsonl")
    assert meta["predictions_sha256"] == sha256_file(ui / "predictions.jsonl")
    assert meta["n_predicted"] == len(preds) and len(meta["failures"]) == len(items) - len(preds)
