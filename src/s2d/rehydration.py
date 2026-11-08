"""MR 03: classify rehydrated PubMed abstracts and expose an internal body status per item.

Hash rule, taken from data/official/tools/rehydrate.py (not guessed):
  - field: `text`; compared with the item's `text_sha256` (lowercase hex SHA-256);
  - bytes: `text.encode()`, i.e. UTF-8 of the Python string, no Unicode normalization (no NFC/NFKC);
  - the abstract is rebuilt as "LABEL: text" sections joined by spaces and every whitespace run collapsed to one
    space (`" ".join(s.split())`), so the hashed text contains no newlines;
  - on a mismatch the tool still writes the fetched text (`r["text"] = t`), so a non-null text is not proof of a
    match; on a failed fetch the text stays null.

Body status (internal only, never in the scored JSONL):
  ok            text present and its hash matches text_sha256
  hash_mismatch text present but the hash differs (PubMed revised it): do not treat as the labelled text
  missing       text still null
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Literal

from s2d.io import REPO, read_jsonl, sha256_file

BodyStatus = Literal["ok", "hash_mismatch", "missing"]
STATUSES: tuple[BodyStatus, ...] = ("ok", "hash_mismatch", "missing")

# collection name -> (original file, rehydrated file name inside the rehydrated dir)
COLLECTIONS = {
    "dev_subset": ("data/dev_subset.jsonl", "dev_subset.full.jsonl"),
    "test_inputs": ("data/official/data/test_inputs.jsonl", "test_inputs.full.jsonl"),
    "unlabeled": ("data/official/data/unlabeled.jsonl", "unlabeled.full.jsonl"),
}
HOLDOUT_MISSING_TEXT_RECEIPT = 9   # STATUS.md, human rehydration in the external dir: 9/9 matched
EXPECTED_MISSING_TOTAL = 1026      # MR 02 / official package


def body_status(row: dict) -> BodyStatus:
    t = row.get("text")
    if t is None:
        return "missing"
    return "ok" if hashlib.sha256(t.encode()).hexdigest() == row.get("text_sha256") else "hash_mismatch"


@dataclass
class CollectionClass:
    name: str
    needed: list[str]                                   # IDs whose original text is null
    by_status: dict[str, list[str]] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)


def classify(name: str, original: list[dict], rehydrated: list[dict] | None) -> CollectionClass:
    """Classify the items whose original text is null. `rehydrated` None means no snapshot: all are missing.

    Also checks the snapshot only filled `text` of those items: same IDs, same order-independent rows otherwise."""
    needed = sorted(r["item_id"] for r in original if r.get("text") is None)
    res = CollectionClass(name, needed, {s: [] for s in STATUSES})
    if rehydrated is None:
        res.by_status["missing"] = list(needed)
        return res
    orig = {r["item_id"]: r for r in original}
    reh = {r["item_id"]: r for r in rehydrated}
    if len(reh) != len(rehydrated):
        res.problems.append(f"{name}: duplicate item_ids in rehydrated snapshot")
    if set(orig) != set(reh):
        diff = sorted(set(orig) ^ set(reh))
        res.problems.append(f"{name}: rehydrated IDs differ from original ({len(diff)}), e.g. {diff[:3]}")
    need = set(needed)
    for iid, o in orig.items():
        r = reh.get(iid)
        if r is None:
            continue
        others_o = {k: v for k, v in o.items() if k != "text"}
        others_r = {k: v for k, v in r.items() if k != "text"}
        if others_o != others_r:
            res.problems.append(f"{name}: {iid} fields other than text changed in snapshot")
        if iid not in need and r.get("text") != o.get("text"):
            res.problems.append(f"{name}: {iid} had original text but snapshot text differs")
    for iid in needed:
        r = reh.get(iid)
        res.by_status[body_status(r) if r is not None else "missing"].append(iid)
    return res


def load_rehydrated(rehydrated_dir: Path, fname: str) -> list[dict] | None:
    p = rehydrated_dir / fname
    return read_jsonl(p) if p.exists() else None


def classify_repo(rehydrated_dir: Path | None = None, root: Path = REPO) -> list[CollectionClass]:
    rdir = rehydrated_dir or root / "data/rehydrated"
    return [classify(name, read_jsonl(root / orig), load_rehydrated(rdir, fname))
            for name, (orig, fname) in COLLECTIONS.items()]


def body_status_map(rehydrated_dir: Path | None = None, root: Path = REPO) -> dict[str, BodyStatus]:
    """Status for every in-repo item, from the best available row (rehydrated snapshot over original).
    For MR 05 / 07 / 12: anything but "ok" must not be treated as the labelled full text."""
    rdir = rehydrated_dir or root / "data/rehydrated"
    out: dict[str, BodyStatus] = {}
    for orig, fname in COLLECTIONS.values():
        rows = load_rehydrated(rdir, fname) or read_jsonl(root / orig)
        for r in rows:
            out[r["item_id"]] = body_status(r)
    return out


# ---------- report (part 2) ----------
def _ids(ids: Iterable[str], per_line: int = 10) -> str:
    ids = list(ids)
    if not ids:
        return "（无）"
    rows = [", ".join(f"`{i}`" for i in ids[k:k + per_line]) for k in range(0, len(ids), per_line)]
    return "\n".join(rows)


def build_report(classes: list[CollectionClass], snapshot_files: dict[str, str | None]) -> str:
    """Deterministic Markdown (sorted, no timestamps). snapshot_files: file name -> sha256 or None."""
    total = {s: sum(len(c.by_status[s]) for c in classes) for s in STATUSES}
    in_repo = sum(len(c.needed) for c in classes)
    grand = in_repo + HOLDOUT_MISSING_TEXT_RECEIPT
    L = ["# 数据完整性报告 · 第二部分：PubMed 正文恢复与哈希核对（MR 03）", "",
         "由 `scripts/prepare/rehydrate_and_classify.py` 生成；第一部分见 `data-integrity.md`（MR 02）。",
         "只读仓库内原件与本机快照 `data/rehydrated/`（gitignored，不提交正文）；不读外部验证目录。", "",
         "## 1. 哈希核对规则（出处：官方原件）", "",
         "| 项 | 规则 | 出处 |", "| --- | --- | --- |",
         "| 字段 | `text`，与条目的 `text_sha256` 比较（小写十六进制 SHA-256） | `data/official/tools/rehydrate.py` 第 58 行 |",
         "| 编码 | `text.encode()`：Python 字符串的 UTF-8 字节 | 同上 |",
         "| 换行与空白 | 各段以 `LABEL: text` 拼接、空格连接，全部空白折叠为单个空格，结果不含换行 | `rehydrate.py` 第 22–29 行 `abstract_text` |",
         "| Unicode 规范化 | 无（未调用 NFC/NFKC） | `rehydrate.py` 全文 |",
         "| 不匹配时 | 工具仍写入取回的正文（`r[\"text\"] = t`），故正文非空不代表匹配；取回失败时为 null | `rehydrate.py` 第 61 行 |",
         "| 官方说明 | 恢复后与 `text_sha256` 核对，使金标引文对齐 | `data/official/README.md` 第 29 行 |", "",
         "## 2. 三类汇总", "",
         "| 集合 | 需恢复 | ok（匹配） | hash_mismatch（不匹配） | missing（仍缺失） |", "| --- | --- | --- | --- | --- |"]
    for c in classes:
        L.append(f"| {c.name} | {len(c.needed)} | {len(c.by_status['ok'])} | {len(c.by_status['hash_mismatch'])} "
                 f"| {len(c.by_status['missing'])} |")
    L += [f"| 仓库内合计 | {in_repo} | {total['ok']} | {total['hash_mismatch']} | {total['missing']} |",
          f"| 留出集（人工回执） | {HOLDOUT_MISSING_TEXT_RECEIPT} | {HOLDOUT_MISSING_TEXT_RECEIPT} | 0 | 0 |",
          f"| 总计 | {grand} | {total['ok'] + HOLDOUT_MISSING_TEXT_RECEIPT} | {total['hash_mismatch']} "
          f"| {total['missing']} |", "",
          f"总计与预期 {EXPECTED_MISSING_TOTAL} "
          + ("一致。" if grand == EXPECTED_MISSING_TOTAL else f"不一致（差 {grand - EXPECTED_MISSING_TOTAL}）。"),
          "留出集一行来自 STATUS.md 的人工回执（9/9 恢复且未变化），本脚本未核对其 ID。", "",
          "## 3. 逐类 ID 清单", ""]
    for c in classes:
        for s in STATUSES:
            L += [f"### {c.name} · {s}（{len(c.by_status[s])}）", "", _ids(c.by_status[s]), ""]
    L += ["## 4. 正文状态（内部字段，不进入评分 JSONL）", "",
          "`s2d.rehydration.body_status_map()` 为每个仓库内条目给出 `ok` / `hash_mismatch` / `missing`。",
          "MR 05、07、12 只把 `ok` 当作完整正文；`hash_mismatch` 的正文可展示但须标注，引用有效性不按完整正文计；"
          "`missing` 不生成句子。", "",
          "## 5. 快照核对", "", "| 快照文件 | SHA-256 |", "| --- | --- |"]
    for f, h in sorted(snapshot_files.items()):
        L.append(f"| `data/rehydrated/{f}` | {h or '缺失'} |")
    probs = [p for c in classes for p in c.problems]
    L += ["", "除 `text` 外字段与原件逐条一致；原有正文的条目未被改写。" if not probs else "问题：", ""]
    L += [f"- {p}" for p in probs]
    return "\n".join(L).rstrip() + "\n"


def snapshot_hashes(rehydrated_dir: Path) -> dict[str, str | None]:
    return {fname: (sha256_file(rehydrated_dir / fname) if (rehydrated_dir / fname).exists() else None)
            for _, fname in COLLECTIONS.values()}


def write_body_status(path: Path, statuses: dict[str, BodyStatus]) -> None:
    path.write_text(json.dumps(dict(sorted(statuses.items())), indent=0) + "\n", encoding="utf-8")
