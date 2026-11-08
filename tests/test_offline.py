"""MR 22: offline-run files — offline env, and run_offline.sh's network check / refusal logic (curl stubbed).

The network is cut by hand; the script must never change network or firewall settings. No network and no model
here: curl is replaced by a stub on PATH, so only the script's decisions are tested.
"""
import json
import os
import re
import shutil
import subprocess
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / "config/offline.env"
SCRIPT = ROOT / "scripts/check/run_offline.sh"


def env() -> dict[str, str]:
    out = {}
    for line in ENV.read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            k, v = line.split("=", 1)
            out[k] = v
    return out


# ---------- no command-based network cut ----------
def test_script_never_changes_network_or_firewall_settings():
    code = "\n".join(l for l in SCRIPT.read_text().splitlines() if not l.lstrip().startswith("#"))
    for banned in ("pfctl", "networksetup", "ifconfig", "sudo", "LuLu", "launchctl"):
        assert banned not in code, banned
    assert not (ROOT / "ops/offline/pf.conf").exists()


# ---------- offline.env ----------
def test_env_sets_offline_and_telemetry_variables():
    e = env()
    for k in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_DATASETS_OFFLINE", "UV_OFFLINE", "HF_HUB_DISABLE_TELEMETRY",
              "DO_NOT_TRACK"):
        assert e[k] == "1", k
    assert e["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] == "false"
    assert e["STREAMLIT_SERVER_ADDRESS"] == "127.0.0.1"
    assert "127.0.0.1" in e["NO_PROXY"].split(",")


def test_env_is_plain_key_value_without_absolute_paths_or_expansion():
    for line in ENV.read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        assert re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=[^$`]*", line), line
        assert not re.search(r"(^|[=\s])/(Users|home)/", line), line


def test_env_model_is_final_and_server_is_dedicated():
    cfg = json.loads((ROOT / "config/default.json").read_text())
    assert env()["S2D_MODEL"] == f"models/{cfg['model']['file']}"
    shared_port = cfg["server"]["url"].rsplit(":", 1)[1]
    assert env()["S2D_PORT"] != shared_port            # never the shared server other sessions use
    assert env()["S2D_UI_CHECK_PORT"] not in (env()["S2D_PORT"], "8501")


def test_probe_targets_include_a_raw_ip():
    targets = env()["S2D_PROBE_EXTERNAL"].split()
    assert any(re.fullmatch(r"https?://\d+\.\d+\.\d+\.\d+/?", t) for t in targets)
    assert any(not re.search(r"//\d", t) for t in targets)


# ---------- run_offline.sh (stubbed curl) ----------
CURL_STUB = """#!/bin/bash
for a in "$@"; do url="$a"; done
if [[ "$url" == *127.0.0.1* ]]; then echo '{"status":"ok"}'; exit 0; fi
[[ "$STUB_EXT" == ok ]] && exit 0
[[ "$STUB_EXT" == ip_only && "$url" == *//[0-9]* ]] && exit 0
echo "curl: (6) Could not resolve host" >&2; exit 6
"""


@pytest.fixture
def stubs(tmp_path):
    b = tmp_path / "bin"
    b.mkdir()
    (b / "curl").write_text(CURL_STUB)
    (b / "curl").chmod(0o755)
    return b


def sh(stubs, *args, ext="fail", extra_env=None):
    e = {**os.environ, "PATH": f"{stubs}:{os.environ['PATH']}", "STUB_EXT": ext, **(extra_env or {})}
    return subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True, env=e, cwd=ROOT, timeout=60)


def test_probe_passes_when_every_outside_host_fails(stubs):
    r = sh(stubs, "probe")
    assert r.returncode == 0 and "PROBE PASS" in r.stdout
    assert r.stdout.count("unreachable (curl exit 6") == 2


def test_probe_fails_when_network_is_on(stubs):
    r = sh(stubs, "probe", ext="ok")
    assert r.returncode == 3 and "REACHABLE" in r.stdout and "PROBE FAIL" in r.stdout


def test_probe_fails_when_only_dns_is_broken(stubs):
    r = sh(stubs, "probe", ext="ip_only")                # name fails but raw IP answers: not offline
    assert r.returncode == 3 and "PROBE FAIL" in r.stdout


def test_all_refuses_and_asks_for_manual_cut_when_network_is_on(stubs):
    out = f"outputs/scratch/offline/pytest-{uuid.uuid4().hex[:8]}"
    try:
        r = sh(stubs, "all", "--out", out, ext="ok")
        assert r.returncode == 3 and "手动关闭 Wi-Fi" in r.stdout
        assert not (ROOT / out / "dev.jsonl").exists()          # stopped before starting a server or inference
        assert not (ROOT / out / "llama-server.log").exists()
        assert (ROOT / out / "network.txt").exists() and (ROOT / out / "probe.txt").exists()   # saved anyway
    finally:
        shutil.rmtree(ROOT / out, ignore_errors=True)


def test_all_refuses_to_reuse_an_output_dir(stubs):
    out = f"outputs/scratch/offline/pytest-{uuid.uuid4().hex[:8]}"
    try:
        (ROOT / out).mkdir(parents=True)
        (ROOT / out / "log.txt").write_text("old\n")
        assert sh(stubs, "all", "--out", out).returncode == 2
    finally:
        shutil.rmtree(ROOT / out, ignore_errors=True)


@pytest.mark.parametrize("args", [["nope"], [], ["run"], ["all", "--out", "/abs/dir"], ["all", "--limit", "0"],
                                  ["all", "--bogus"], ["ui"], ["ui", "--out", "outputs/scratch/offline/missing"]])
def test_usage_errors_exit_2(stubs, args):
    assert sh(stubs, *args).returncode == 2


def test_bad_env_line_is_rejected(stubs, tmp_path):
    bad = tmp_path / "bad.env"
    bad.write_text("HF_HUB_OFFLINE=1\nrm -rf x\n")
    r = sh(stubs, "probe", extra_env={"S2D_OFFLINE_ENV": str(bad)})
    assert r.returncode == 2 and "bad line" in r.stderr
