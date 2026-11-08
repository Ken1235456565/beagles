"""Ad-hoc validation of one predictions file (same checks as make check).

  python scripts/check/validate_predictions.py FILE [--expect test|dev_subset]
"""
import argparse
import sys

from s2d import checks
from s2d.io import read_jsonl

ap = argparse.ArgumentParser()
ap.add_argument("file")
ap.add_argument("--expect", choices=["test", "dev_subset"])
a = ap.parse_args()
exp = None
if a.expect == "test":
    exp = {r["item_id"] for r in read_jsonl(checks.TEST_INPUTS)}
elif a.expect == "dev_subset":
    exp = checks.dev_subset_ids()
probs = checks.check_prediction_rows(read_jsonl(a.file), checks.item_texts(), exp)
print("\n".join(probs) or "OK")
sys.exit(1 if probs else 0)
