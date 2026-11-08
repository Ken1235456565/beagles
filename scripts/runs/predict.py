"""Prediction stage only (MR 11): resumable batch run -> scored JSONL + internal records; never calls score.py.

  python scripts/runs/predict.py --items data/rehydrated/test_inputs.full.jsonl \
      --out outputs/predictions/test/<name>.jsonl --expect test [--backend llama] [--retry-failed]

See pipeline.batch for the outputs, resume, cache key, retry cap (RETRY-001) and fallback cap (FALLBACK-001).
Exit codes: 0 ok; 1 validation problems; 2 refused (lock held, model hash mismatch); 3 fallback ratio over cap.
"""
from pipeline.batch import main

if __name__ == "__main__":
    raise SystemExit(main())
