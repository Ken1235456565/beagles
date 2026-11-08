# Signal-to-Dose. Paths are repo-relative; machine-specific values come from env vars.
SHELL := /bin/bash
export PYTHONPATH := src
UV    ?= uv
PY    := $(UV) run --frozen python
OFFLINE := UV_OFFLINE=1
PORT  ?= 8080
CTX   ?= 8192
SERVE_ARGS ?= --reasoning off
DEV_ITEMS := $(if $(wildcard data/rehydrated/dev_subset.full.jsonl),data/rehydrated/dev_subset.full.jsonl,data/dev_subset.jsonl)

.PHONY: help setup check check-fast smoke eval-dev predict score record runs-summary serve prepare baseline hooks \
        replay-check live-check record-replay

help:
	@echo "check         fast checks (replayed responses, no model; run after every change)"
	@echo "smoke         1 real inference via local llama-server"
	@echo "eval-dev      dev subset -> official score.py -> runs/<id>/"
	@echo "predict       test predictions -> outputs/predictions/test/"
	@echo "score PRED=f  score a dev-subset prediction file with the official scorer (raw output)"
	@echo "record        new model recordings -> tests/recordings/_new/ + diff (review before replacing)"
	@echo "runs-summary  runs/SUMMARY.md grouped by comparability key"
	@echo "serve MODEL=f start llama-server on 127.0.0.1:PORT (CTX=8192, SERVE_ARGS=--reasoning off)"
	@echo "prepare       network phase: deps + PubMed rehydration"
	@echo "replay-check  CI layer 2: replay ci/replay/default.json -> score.py -> gate (no model)"
	@echo "live-check    CI layer 3: live dev run -> score.py -> gate (needs make serve + rehydrated text)"
	@echo "record-replay WORK=d  re-record ci/replay/default.json from a live predict work dir"

setup:
	$(UV) sync --frozen

check-full:
	@python3 scripts/check/check_agent_docs.py
	@$(OFFLINE) $(UV) lock --check   # pyproject.toml and uv.lock agree (A edits both; others uv sync --locked)
	@$(OFFLINE) $(UV) run --frozen pytest

# Same as check; kept as the Stop-hook / pre-commit entry point.
check-fast: check

smoke:
	$(OFFLINE) $(PY) -m pipeline.run --items $(DEV_ITEMS) --out outputs/predictions/smoke/latest.jsonl --backend llama --limit 1
	@cat outputs/predictions/smoke/latest.jsonl

eval-dev:
	$(OFFLINE) $(PY) scripts/runs/run.py --split dev_subset --backend llama

predict:
	$(OFFLINE) $(PY) scripts/runs/run.py --split test --backend llama

score:
	@test -n "$(PRED)" || { echo "usage: make score PRED=outputs/predictions/dev_subset/<run>.jsonl"; exit 2; }
	$(PY) -I data/official/scoring/score.py --gold data/dev_subset.jsonl --pred $(PRED) --items $(DEV_ITEMS)

record:
	$(OFFLINE) $(PY) scripts/record.py

runs-summary:
	$(PY) scripts/runs/summarize.py

serve:
	@test -n "$(MODEL)" || { echo "usage: make serve MODEL=models/<file>.gguf"; exit 2; }
	llama-server -m $(MODEL) --host 127.0.0.1 --port $(PORT) -c $(CTX) --jinja $(SERVE_ARGS)

prepare:
	$(UV) sync
	scripts/prepare/rehydrate.sh

baseline:
	$(PY) scripts/check/make_baseline.py

hooks:
	git config core.hooksPath .githooks
	@echo "pre-commit hook installed for this clone"

# CI (docs/agent/CI.md). Outputs go to gitignored outputs/scratch/, never runs/.
REPLAY_OUT := outputs/scratch/replay-check
LIVE_OUT   := outputs/scratch/live-check

replay-check:
	rm -rf $(REPLAY_OUT)
	$(OFFLINE) $(PY) scripts/runs/predict.py --items $(DEV_ITEMS) --out $(REPLAY_OUT)/pred.jsonl \
	  --work-dir $(REPLAY_OUT)/work --expect dev_subset --backend replay --recording ci/replay/default.json
	$(OFFLINE) $(PY) scripts/runs/score_dev.py --pred $(REPLAY_OUT)/pred.jsonl --work-dir $(REPLAY_OUT)/work \
	  --items $(DEV_ITEMS) --run-dir $(REPLAY_OUT)/run
	$(PY) scripts/check/check_gate.py $(REPLAY_OUT)/run ci/baseline.json

live-check:
	@test -f data/rehydrated/dev_subset.full.jsonl || { echo "live-check: needs data/rehydrated (full dev text)"; exit 2; }
	@curl -sf http://127.0.0.1:$(PORT)/health >/dev/null || { echo "live-check: llama-server not up on 127.0.0.1:$(PORT) (make serve MODEL=...)"; exit 2; }
	rm -rf $(LIVE_OUT)
	$(OFFLINE) $(PY) scripts/runs/predict.py --items $(DEV_ITEMS) --out $(LIVE_OUT)/pred.jsonl \
	  --work-dir $(LIVE_OUT)/work --expect dev_subset --backend llama
	$(OFFLINE) $(PY) scripts/runs/score_dev.py --pred $(LIVE_OUT)/pred.jsonl --work-dir $(LIVE_OUT)/work \
	  --items $(DEV_ITEMS) --run-dir $(LIVE_OUT)/run
	$(PY) scripts/check/check_gate.py $(LIVE_OUT)/run ci/baseline.json

record-replay:
	@test -n "$(WORK)" || { echo "usage: make record-replay WORK=<predict work-dir> [RUN=runs/<id>]"; exit 2; }
	$(PY) scripts/ci/record_replay.py --work $(WORK) $(if $(RUN),--source-run $(RUN))

# Public distribution: verify published files without the restricted competition package.
.PHONY: check check-full
check:
	@$(OFFLINE) $(UV) lock --check
	@$(OFFLINE) $(PY) scripts/check/check_public_submission.py
	@$(OFFLINE) $(PY) -m compileall -q src scripts
