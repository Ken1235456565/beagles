#!/usr/bin/env bash
# PREPARE PHASE (needs network). Download a GGUF into models/ and print its sha256 for config/models.json.
#   scripts/prepare/download_model.sh <hf_repo> <revision> <file>
# MODELS_DIR overrides the target dir (default models/, relative to repo root). Partial files are resumed.
# Use /model-bringup to register the model after a structured-output smoke test passes.
set -euo pipefail
cd "$(dirname "$0")/../.."
repo=$1; rev=$2; file=$3
dir=${MODELS_DIR:-models}
mkdir -p "$dir"
curl -fL --retry 5 --retry-all-errors -C - -o "$dir/$file" "https://huggingface.co/$repo/resolve/$rev/$file"
echo "repo=$repo revision=$rev file=$file sha256=$(shasum -a 256 "$dir/$file" | cut -d' ' -f1)" | tee -a "$dir/DOWNLOADS.log"
