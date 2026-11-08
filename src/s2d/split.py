"""Frozen dev/holdout split (MR 08): read-only checks and a guarded loader.

The 60 labelled dev items were split once, before this MR, into 39 dev-subset items (in this repo) and 21 holdout
items (outside this repo, in the human-held validation directory). This module never re-splits: the split is the ID
list in `splits/dev_subset_ids.txt` plus the counts and hashes in `splits/split_manifest.json`, and near-duplicate
groups (decisions.md, 2026-11-07) must sit wholly on one side.

- `load_dev()` is the default entry point and returns only dev-side items.
- `load_holdout()` is for the one post-freeze holdout run (MR 24), called by a human from the external validation
  directory. It refuses unless the caller passes `allow=True` *and* the environment sets S2D_ALLOW_HOLDOUT=1, and it
  refuses any file inside this repository even then, so an agent's flag cannot move holdout data across the boundary.
- `python -m s2d.split` checks the in-repo side; with `--holdout FILE --allow-holdout` (human, external dir) it prints
  an aggregate receipt: counts and pass/fail only, never IDs, text or labels.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from s2d.io import REPO, read_jsonl, sha256_file, sha256_text

EXPECTED_DEV = 39
EXPECTED_HOLDOUT = 21
EXPECTED_TOTAL = 60
ALLOW_ENV = "S2D_ALLOW_HOLDOUT"

# Near-duplicate groups frozen with the split (docs/agent/decisions.md, 2026-11-07). Each group must be on one side.
NEAR_DUP_GROUPS: tuple[tuple[str, ...], ...] = (("NW-0008", "NW-0031"), ("NW-0046", "NW-0057"))

MANIFEST = "splits/split_manifest.json"
DEV_IDS = "splits/dev_subset_ids.txt"
DEV_SUBSET = "data/dev_subset.jsonl"
OTHER_COLLECTIONS = ("data/official/data/test_inputs.jsonl", "data/official/data/unlabeled.jsonl")


class SplitError(ValueError):
    """The frozen split files are inconsistent."""


class HoldoutAccessError(PermissionError):
    """Holdout access was attempted without the explicit human switch, or from inside the repository."""


def id_list_sha256(ids) -> str:
    """splits/split_manifest.json convention: sorted, newline-joined, trailing newline."""
    return sha256_text("\n".join(sorted(ids)) + "\n")


@dataclass(frozen=True)
class FrozenSplit:
    dev_ids: tuple[str, ...]          # sorted
    n_holdout: int
    seed: int
    split_full_sha256: str


def _read_split(root: Path) -> tuple[dict, list[str]]:
    manifest = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
    ids = (root / DEV_IDS).read_text(encoding="utf-8").split()
    return manifest, ids


def side_problems(dev_ids: set[str], holdout_ids: set[str] | None = None,
                  groups=NEAR_DUP_GROUPS) -> list[str]:
    """Each near-duplicate group wholly on one side. Without holdout IDs, 'not dev' stands for the holdout side."""
    probs = []
    for g in groups:
        on_dev = [i for i in g if i in dev_ids]
        if on_dev and len(on_dev) != len(g):
            probs.append(f"near-duplicate group {'/'.join(g)} split across sides")
        if holdout_ids is not None and not on_dev and not all(i in holdout_ids for i in g):
            probs.append(f"near-duplicate group {'/'.join(g)} is in neither side")
    return probs


def check_dev_split(root: Path = REPO) -> list[str]:
    """In-repo checks of the frozen split (the holdout half is checked by a human with `verify_full_split`)."""
    manifest, ids = _read_split(root)
    probs = []
    if len(ids) != len(set(ids)):
        probs.append(f"{DEV_IDS} has duplicate IDs")
    if id_list_sha256(ids) != manifest["dev_subset_ids_sha256"]:
        probs.append(f"{DEV_IDS} hash differs from {MANIFEST} dev_subset_ids_sha256")
    if (manifest["n_dev_subset"], manifest["n_holdout"]) != (EXPECTED_DEV, EXPECTED_HOLDOUT):
        probs.append(f"manifest split {manifest['n_dev_subset']}/{manifest['n_holdout']} "
                     f"!= frozen {EXPECTED_DEV}/{EXPECTED_HOLDOUT}")
    if len(set(ids)) != manifest["n_dev_subset"]:
        probs.append(f"{DEV_IDS} has {len(set(ids))} IDs, manifest says {manifest['n_dev_subset']}")
    if sha256_file(root / DEV_SUBSET) != manifest["dev_subset_file_sha256"]:
        probs.append(f"{DEV_SUBSET} hash differs from {MANIFEST}")
    if {r["item_id"] for r in read_jsonl(root / DEV_SUBSET)} != set(ids):
        probs.append(f"{DEV_IDS} does not match {DEV_SUBSET}")
    others = {r["item_id"] for c in OTHER_COLLECTIONS if (root / c).exists() for r in read_jsonl(root / c)}
    if others & set(ids):
        probs.append(f"dev-side IDs also in test/unlabeled: {sorted(others & set(ids))}")
    off_dev = {i for g in NEAR_DUP_GROUPS for i in g if i not in ids}
    if off_dev & others:
        probs.append(f"near-duplicate members off the dev side found in test/unlabeled: {sorted(off_dev & others)}")
    return probs + side_problems(set(ids))


def frozen_split(root: Path = REPO) -> FrozenSplit:
    probs = check_dev_split(root)
    if probs:
        raise SplitError("; ".join(probs))
    manifest, ids = _read_split(root)
    return FrozenSplit(tuple(sorted(ids)), manifest["n_holdout"], manifest["seed"], manifest["split_full_sha256"])


def load_dev(path: str | Path | None = None, root: Path = REPO) -> list[dict]:
    """Dev-side items only, sorted by item_id. `path` may be a rehydrated copy of the dev subset.

    Rows whose ID is not on the dev side are rejected, so holdout rows cannot enter through this loader."""
    split = frozen_split(root)
    rows = read_jsonl(Path(path) if path else root / DEV_SUBSET)
    got = [r["item_id"] for r in rows]
    extra = sorted(set(got) - set(split.dev_ids))
    if extra:
        raise HoldoutAccessError(f"{len(extra)} item(s) not on the frozen dev side; refusing to load")
    if len(got) != len(set(got)) or set(got) != set(split.dev_ids):
        raise SplitError(f"expected the {len(split.dev_ids)} frozen dev items once each, got {len(got)} rows "
                         f"covering {len(set(got))}")
    return sorted(rows, key=lambda r: r["item_id"])


def _inside(path: Path, root: Path) -> bool:
    p, r = path.resolve(), root.resolve()
    return p == r or r in p.parents


def load_holdout(path: str | Path, *, allow: bool = False, root: Path = REPO) -> list[dict]:
    """Holdout items for the single post-freeze run (MR 24). Human-only; see module docstring."""
    if not allow or os.environ.get(ALLOW_ENV) != "1":
        raise HoldoutAccessError(f"holdout access needs allow=True and {ALLOW_ENV}=1 (human, MR 24 only)")
    p = Path(path)
    if _inside(p, root):
        raise HoldoutAccessError("holdout file must live in the external validation directory, not this repo")
    rows = read_jsonl(p)
    probs = verify_full_split([r["item_id"] for r in rows], root)
    if probs:
        raise SplitError("; ".join(probs))
    return rows


def verify_full_split(holdout_ids: list[str], root: Path = REPO) -> list[str]:
    """Problems with dev + holdout as one 60-item split (counts, overlap, near-duplicate groups)."""
    split = frozen_split(root)
    dev, hold = set(split.dev_ids), set(holdout_ids)
    probs = []
    if len(holdout_ids) != len(hold):
        probs.append("holdout has duplicate IDs")
    if len(hold) != split.n_holdout:
        probs.append(f"holdout has {len(hold)} IDs, manifest says {split.n_holdout}")
    if dev & hold:
        probs.append(f"{len(dev & hold)} ID(s) on both sides")
    if len(dev | hold) != EXPECTED_TOTAL:
        probs.append(f"dev + holdout = {len(dev | hold)} distinct IDs, expected {EXPECTED_TOTAL}")
    return probs + side_problems(dev, hold)


def receipt(holdout_ids: list[str] | None, root: Path = REPO) -> dict:
    """Aggregate result safe to paste into evidence: counts and booleans, no IDs, text or labels."""
    split = frozen_split(root)
    out = {"dev": len(split.dev_ids), "holdout_manifest": split.n_holdout, "near_dup_groups": len(NEAR_DUP_GROUPS),
           "dev_ids_sha256": id_list_sha256(split.dev_ids), "in_repo_problems": 0}
    if holdout_ids is not None:
        probs = verify_full_split(holdout_ids, root)
        out |= {"holdout": len(set(holdout_ids)), "full_split_problems": len(probs),
                # convention assumed equal to dev_subset_ids_sha256; a mismatch may mean another convention
                "split_full_sha256_match": id_list_sha256(set(split.dev_ids) | set(holdout_ids))
                == split.split_full_sha256}
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--holdout", help="holdout JSONL in the external validation directory (human only)")
    ap.add_argument("--allow-holdout", action="store_true", help=f"explicit switch; also needs {ALLOW_ENV}=1")
    a = ap.parse_args(argv)
    probs = check_dev_split()
    if probs:
        print("\n".join(probs), file=sys.stderr)
        return 1
    hold_ids = None
    if a.holdout:
        try:
            hold_ids = [r["item_id"] for r in load_holdout(a.holdout, allow=a.allow_holdout)]
        except (HoldoutAccessError, SplitError) as e:
            print(f"refused: {e}", file=sys.stderr)
            return 2
    print(json.dumps(receipt(hold_ids), sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
