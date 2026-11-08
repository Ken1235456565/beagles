---
name: model-bringup
description: Load-test a new GGUF model and register it in config/default.json.
---

1. Download (prepare phase, network): `scripts/prepare/download_model.sh <hf_repo> <revision> <file>`.
   Record repo, exact revision (commit hash, not `main`), file and sha256 (printed; appended to
   `models/DOWNLOADS.log`). Check the model license allows the use and redistribution we need.
2. Record llama.cpp version: `llama-server --version` (commit hash).
3. Start: `make serve MODEL=models/<file>`. Note the chat template llama-server reports (`/props`) and any
   template/args used (`--jinja`, ctx size, threads).
4. `make smoke` — exactly one dev-subset item. It must return one JSON object that passes schema validation
   (`scripts/check/validate_predictions.py outputs/predictions/smoke/latest.jsonl`).
5. Only after step 4 passes, update `config/default.json` `model` block (repo, revision, file, sha256, quant,
   llama_cpp_commit, chat_template). Do not put absolute paths there.
6. Add the decision to `docs/agent/decisions.md` if the default model changes. Old run results are not
   comparable to new-model runs.
