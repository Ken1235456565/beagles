"""MR 04: every candidate in config/models.json is fully pinned (no TBD, exact revision, sha256, Q8_0)."""
import json
import re

import pytest

from s2d.io import REPO

REQUIRED = ["id", "role", "repo", "revision", "file", "sha256", "quant", "license", "chat_template",
            "llama_cpp_commit"]
CFG = json.loads((REPO / "config" / "models.json").read_text(encoding="utf-8"))


def entry_problems(m: dict) -> list[str]:
    errs = [f"missing {k}" for k in REQUIRED if not m.get(k)]
    if errs:
        return errs
    if not re.fullmatch(r"[0-9a-f]{40}", m["revision"]):
        errs.append("revision must be a full commit hash, not a branch name")
    if not re.fullmatch(r"[0-9a-f]{64}", m["sha256"]):
        errs.append("sha256 must be 64 hex chars")
    if not m["file"].lower().endswith(".gguf") or "/" in m["file"]:
        errs.append("file must be a bare .gguf filename")
    if m["quant"] != "Q8_0":
        errs.append("default quant is Q8_0 (F16 only in MR 15)")
    if m["role"] not in {"primary", "alternate"}:
        errs.append("role must be primary or alternate")
    if not isinstance(m["chat_template"].get("server_args"), list):
        errs.append("chat_template.server_args must be a list")
    if not re.fullmatch(r"[0-9a-f]{7,40}", m["llama_cpp_commit"]):
        errs.append("llama_cpp_commit must be a commit hash")
    if any("TBD" in str(v) for v in m.values()):
        errs.append("TBD placeholder")
    return errs


@pytest.mark.parametrize("m", CFG["models"], ids=[m.get("id", "?") for m in CFG["models"]])
def test_model_entry_complete(m):
    assert entry_problems(m) == []


def test_three_primaries_and_an_alternate():
    roles = [m["role"] for m in CFG["models"]]
    assert roles.count("primary") == 3 and roles.count("alternate") >= 1
    assert len({m["id"] for m in CFG["models"]}) == len(CFG["models"])


@pytest.mark.parametrize("field,value", [("revision", "main"), ("sha256", "TBD"), ("quant", "F16"),
                                         ("file", "models/x.gguf"), ("license", "")])
def test_entry_check_rejects_bad_values(field, value):
    bad = dict(CFG["models"][0], **{field: value})
    assert entry_problems(bad)


def _load_test_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location("load_test", REPO / "scripts" / "prepare" / "load_test.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_memory_breakdown_parser():
    lt = _load_test_module()
    log = ("x common_memory_breakdown_print: |   - MTL0 (Apple M1 Max) | 53084 = 53083 + "
           "(4244 =  3448 +     640 +     155) +       -4243 |\n"
           "x common_memory_breakdown_print: |   - Host                |                   "
           "316 =   260 +       0 +      56                |\n")
    assert lt.parse_breakdown(log) == {
        "MTL0 (Apple M1 Max)": {"self": 4244, "model": 3448, "context_kv": 640, "compute": 155},
        "Host": {"self": 316, "model": 260, "context_kv": 0, "compute": 56},
    }
    assert lt.parse_breakdown("no breakdown here") == {}


def test_load_test_schema_uses_contract_enum():
    lt = _load_test_module()
    import typing
    from s2d.models import SignalType
    assert lt.MINIMAL_SCHEMA["properties"]["signal_type"]["enum"] == list(typing.get_args(SignalType))
