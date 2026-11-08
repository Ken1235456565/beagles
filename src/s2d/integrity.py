"""MR 02: package integrity — file hashes, per-collection counts and IDs, missing-text list, metadata coverage.

Pure functions over already-loaded rows so tests can feed synthetic data; `build_report` renders a deterministic
Markdown report (no timestamps, sorted output) so repeated runs are byte-identical.

Scope: only the collections inside this repo (dev subset, test inputs, unlabeled). The full 60-item dev set and
its 26 missing abstracts include the holdout, which lives outside the repo; that part is a human receipt and is
reported as pending, never read here.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from s2d.io import REPO, read_jsonl, sha256_file, sha256_text

# Official item fields (data/official/README.md "Item fields"). Labels are extra keys on the dev subset only.
ITEM_FIELDS = ("item_id", "source", "source_id", "url", "published", "product", "title", "text", "text_sha256")
# Metadata later MRs rely on: dates/product for trends (MR 16), source metadata for dedup (MR 05).
METADATA_FIELDS = ("published", "product", "source", "source_id", "url", "title")
PRODUCTS = ("A", "B", "both")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# Expected counts from the official package / SPEC "数值上限" table.
EXPECTED_DEV_FULL = 60
EXPECTED_TEST = 240
EXPECTED_UNLABELED = 1733
EXPECTED_MISSING_TEXT = 1026
# Holdout items with withheld text, from the human receipt in docs/agent/STATUS.md ("Holdout rehydration in the
# external validation dir (human, 2026-11-07): 9/9 abstracts"). Aggregate count only; the IDs stay external.
HOLDOUT_MISSING_TEXT_RECEIPT = 9


@dataclass
class Collection:
    name: str
    path: str  # repo-relative, for the report
    rows: list[dict]
    expected: int | None
    expected_ids: list[str] | None = None  # authoritative ID list when one exists (splits/dev_subset_ids.txt)


@dataclass
class CollectionResult:
    name: str
    path: str
    count: int
    expected: int | None
    duplicate_ids: list[tuple[str, int]] = field(default_factory=list)
    missing_ids_vs_list: list[str] = field(default_factory=list)
    extra_ids_vs_list: list[str] = field(default_factory=list)
    rows_missing_fields: list[tuple[str, list[str]]] = field(default_factory=list)
    text_hash_mismatch: list[str] = field(default_factory=list)
    missing_text_ids: list[str] = field(default_factory=list)

    @property
    def problems(self) -> list[str]:
        p = []
        if self.expected is not None and self.count != self.expected:
            p.append(f"{self.name}: count {self.count} != expected {self.expected}")
        p += [f"{self.name}: duplicate item_id {i} x{n}" for i, n in self.duplicate_ids]
        p += [f"{self.name}: id in list but not in file: {i}" for i in self.missing_ids_vs_list]
        p += [f"{self.name}: id in file but not in list: {i}" for i in self.extra_ids_vs_list]
        p += [f"{self.name}: {i} missing fields {', '.join(fs)}" for i, fs in self.rows_missing_fields]
        p += [f"{self.name}: {i} text does not match text_sha256" for i in self.text_hash_mismatch]
        return p


def file_manifest(paths: list[Path], root: Path = REPO) -> list[dict]:
    """Path, size, line count and SHA-256 per file, sorted by path."""
    out = []
    for p in sorted(paths, key=lambda x: str(x.relative_to(root))):
        data = p.read_bytes()
        out.append({"path": str(p.relative_to(root)), "bytes": len(data),
                    "lines": data.count(b"\n"), "sha256": sha256_file(p)})
    return out


def check_collection(c: Collection) -> CollectionResult:
    ids = [r.get("item_id") for r in c.rows]
    res = CollectionResult(name=c.name, path=c.path, count=len(c.rows), expected=c.expected)
    res.duplicate_ids = sorted((str(i), n) for i, n in Counter(ids).items() if n > 1)
    if c.expected_ids is not None:
        have, want = set(map(str, ids)), set(c.expected_ids)
        res.missing_ids_vs_list = sorted(want - have)
        res.extra_ids_vs_list = sorted(have - want)
    for n, r in enumerate(c.rows, 1):
        # "missing" = key absent or null/empty; text=null is the official withheld-abstract marker, not missing
        absent = [f for f in ITEM_FIELDS if f not in r or (f != "text" and r[f] in (None, ""))]
        if absent:
            res.rows_missing_fields.append((str(r.get("item_id", f"<row {n}>")), absent))
        if r.get("text"):
            if r.get("text_sha256") != sha256_text(r["text"]):
                res.text_hash_mismatch.append(str(r.get("item_id")))
        elif "text" in r:
            res.missing_text_ids.append(str(r.get("item_id")))
    res.missing_text_ids.sort()
    return res


def cross_overlaps(collections: list[Collection]) -> list[tuple[str, str, list[str]]]:
    """IDs that appear in more than one collection, per pair."""
    sets = [(c.name, {str(r.get("item_id")) for r in c.rows}) for c in collections]
    out = []
    for i, (a, sa) in enumerate(sets):
        for b, sb in sets[i + 1:]:
            both = sorted(sa & sb)
            if both:
                out.append((a, b, both))
    return out


def metadata_coverage(c: Collection) -> dict:
    """Non-empty count per metadata field, plus product mix, date validity/range and source mix."""
    rows = c.rows
    cov = {f: sum(1 for r in rows if r.get(f) not in (None, "")) for f in METADATA_FIELDS}
    dates = sorted(r["published"] for r in rows if isinstance(r.get("published"), str) and DATE_RE.match(r["published"]))
    bad_dates = sorted(str(r.get("item_id")) for r in rows
                       if r.get("published") not in (None, "") and not (isinstance(r["published"], str)
                                                                        and DATE_RE.match(r["published"])))
    bad_products = sorted(str(r.get("item_id")) for r in rows
                          if r.get("product") not in (None, "") and r.get("product") not in PRODUCTS)
    return {
        "total": len(rows), "fields": cov,
        "products": {p: sum(1 for r in rows if r.get("product") == p) for p in PRODUCTS},
        "sources": dict(sorted(Counter(str(r.get("source")) for r in rows).items())),
        "date_min": dates[0] if dates else None, "date_max": dates[-1] if dates else None,
        "bad_dates": bad_dates, "bad_products": bad_products,
    }


SAMPLE_MISMATCH = "sample_submission.jsonl item_ids differ from test_inputs.jsonl"


def id_list_sha256(ids: list[str]) -> str:
    """Same convention as splits/split_manifest.json dev_subset_ids_sha256: sorted, newline-joined, trailing newline."""
    return sha256_text("\n".join(sorted(ids)) + "\n")


@dataclass
class IntegrityResult:
    manifest: list[dict]
    baseline_problems: list[str]
    collections: list[CollectionResult]
    coverage: dict[str, dict]
    overlaps: list[tuple[str, str, list[str]]]
    extra_problems: list[str]
    n_holdout: int
    expected_holdout_missing_text: int

    @property
    def missing_text_in_repo(self) -> int:
        return sum(len(c.missing_text_ids) for c in self.collections)

    @property
    def problems(self) -> list[str]:
        p = list(self.baseline_problems)
        for c in self.collections:
            p += c.problems
        p += [f"cross-collection ID overlap {a} & {b}: {', '.join(ids)}" for a, b, ids in self.overlaps]
        for name, cov in self.coverage.items():
            p += [f"{name}: {i} published is not YYYY-MM-DD" for i in cov["bad_dates"]]
            p += [f"{name}: {i} product not in {PRODUCTS}" for i in cov["bad_products"]]
        return p + self.extra_problems


def evaluate(collections: list[Collection], manifest: list[dict], baseline_problems: list[str],
             n_holdout: int, expected_holdout_missing_text: int, extra_problems: list[str] | None = None,
             ) -> IntegrityResult:
    res = [check_collection(c) for c in collections]
    extra = list(extra_problems or [])
    in_repo = sum(len(r.missing_text_ids) for r in res)
    if in_repo + expected_holdout_missing_text != EXPECTED_MISSING_TEXT:
        extra.append(f"missing text: repo {in_repo} + holdout {expected_holdout_missing_text} "
                     f"!= expected {EXPECTED_MISSING_TEXT}")
    return IntegrityResult(manifest=manifest, baseline_problems=baseline_problems, collections=res,
                           coverage={c.name: metadata_coverage(c) for c in collections},
                           overlaps=cross_overlaps(collections), extra_problems=extra,
                           n_holdout=n_holdout, expected_holdout_missing_text=expected_holdout_missing_text)


# ---------- repo loader ----------
def load_repo(root: Path = REPO) -> IntegrityResult:
    """Read the in-repo package files and evaluate them. Never touches the external validation directory."""
    import json

    from s2d import checks

    split = json.loads((root / "splits/split_manifest.json").read_text())
    id_list = (root / "splits/dev_subset_ids.txt").read_text().split()
    extra = []
    if id_list_sha256(id_list) != split["dev_subset_ids_sha256"]:
        extra.append("splits/dev_subset_ids.txt hash differs from split_manifest dev_subset_ids_sha256")
    n_dev, n_hold = split["n_dev_subset"], split["n_holdout"]
    if n_dev + n_hold != EXPECTED_DEV_FULL:
        extra.append(f"split manifest {n_dev}+{n_hold} != expected dev {EXPECTED_DEV_FULL}")

    def col(name, rel, expected, ids=None):
        return Collection(name, rel, read_jsonl(root / rel), expected, ids)

    collections = [
        col("dev_subset", "data/dev_subset.jsonl", n_dev, id_list),
        col("test_inputs", "data/official/data/test_inputs.jsonl", EXPECTED_TEST),
        col("unlabeled", "data/official/data/unlabeled.jsonl", EXPECTED_UNLABELED),
    ]
    # sample submission must cover exactly the test IDs (official "valid submission")
    sample = read_jsonl(root / "data/official/sample_submission.jsonl")
    test_ids = {r["item_id"] for r in collections[1].rows}
    sample_ids = [r.get("item_id") for r in sample]
    if sorted(sample_ids) != sorted(test_ids):
        extra.append(SAMPLE_MISMATCH)

    # Files named in the official baseline, not a directory walk: stray .DS_Store/__pycache__ must not change the
    # report. Unlisted files are still caught by checks.check_official_baseline().
    listed = [l.split("  ", 1)[1].strip() for l in (root / "data/official.sha256").read_text().splitlines()
              if l.strip()]
    files = [root / rel for rel in listed]
    files += [root / "data/dev_subset.jsonl", root / "splits/dev_subset_ids.txt", root / "splits/split_manifest.json"]
    baseline = checks.check_official_baseline() if root == REPO else []
    return evaluate(collections, file_manifest(files, root), baseline, n_hold,
                    expected_holdout_missing_text=HOLDOUT_MISSING_TEXT_RECEIPT, extra_problems=extra)


# ---------- report ----------
def _ids_block(ids: list[str], per_line: int = 10) -> str:
    lines = [", ".join(ids[i:i + per_line]) for i in range(0, len(ids), per_line)]
    return "```text\n" + "\n".join(lines) + "\n```" if ids else "（无）"


def build_report(r: IntegrityResult) -> str:
    L = ["# 数据完整性报告（第一部分）", "",
         "由 `scripts/check/check_package.py` 生成（MR 02），勿手改；重跑生成内容相同。",
         "范围：仓库内开发子集、测试集、unlabeled 与官方文件。完整开发集 60 条与其中 26 条缺失正文的全局核对含留出集，"
         "由人在外部验证环境执行，本报告不读取留出集正文或金标。", ""]

    L += ["## 1. 文件版本与哈希", "",
          "版本以官方基线为准：`data/official.sha256`（tag `baseline-official`）；下表为当前文件实测。", "",
          "| 文件 | 字节 | 行数 | SHA-256 |", "| --- | ---: | ---: | --- |"]
    L += [f"| `{m['path']}` | {m['bytes']} | {m['lines']} | `{m['sha256']}` |" for m in r.manifest]
    L += ["", "基线核对：" + ("通过（与 data/official.sha256 一致）" if not r.baseline_problems
                          else "；".join(r.baseline_problems)), ""]

    L += ["## 2. 条数与 ID 核对", "",
          "| 集合 | 文件 | 条数 | 期望 | 重复 ID | 字段缺失行 | 正文哈希不符 | 结论 |",
          "| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |"]
    for c in r.collections:
        ok = "通过" if not c.problems else "不一致"
        L.append(f"| {c.name} | `{c.path}` | {c.count} | {c.expected} | {len(c.duplicate_ids)} | "
                 f"{len(c.rows_missing_fields)} | {len(c.text_hash_mismatch)} | {ok} |")
    dev = r.collections[0]
    dev_ids_ok = not (dev.missing_ids_vs_list or dev.extra_ids_vs_list
                      or any("dev_subset_ids" in p for p in r.extra_problems))
    sample_ok = SAMPLE_MISMATCH not in r.extra_problems
    L += ["", f"- 开发集：仓库内开发子集 {dev.count} 条 + 留出集 {r.n_holdout} 条 = "
              f"{dev.count + r.n_holdout}（期望 {EXPECTED_DEV_FULL}）；开发子集 ID 与 "
              "`splits/dev_subset_ids.txt` 及 split_manifest 哈希逐条核对："
              + ("一致" if dev_ids_ok else "**不一致，见不一致项**") + "。留出集 ID 核对：**待外部回执**。",
          "- 集合间交叉 ID：" + ("无" if not r.overlaps else
                                "；".join(f"{a} ∩ {b}：{', '.join(ids)}" for a, b, ids in r.overlaps)),
          "- 测试集与 `sample_submission.jsonl` 的 ID 集合："
          + ("一致" if sample_ok else "**不一致，见不一致项**") + "。", ""]
    probs = r.problems
    L += ["### 不一致项（逐条）", ""] + ([f"- {p}" for p in probs] if probs else ["无。"]) + [""]

    L += ["## 3. 缺失正文清单（MR 03 输入）", "",
          "| 集合 | 缺失正文条数 |", "| --- | ---: |"]
    L += [f"| {c.name} | {len(c.missing_text_ids)} |" for c in r.collections]
    L += [f"| 留出集（外部，未读取） | {r.expected_holdout_missing_text}（人工回执 2026-11-07，ID 未入库） |",
          f"| **合计** | **{r.missing_text_in_repo + r.expected_holdout_missing_text}**"
          f"（期望 {EXPECTED_MISSING_TEXT}） |", "",
          f"仓库内缺失正文 ID 共 {r.missing_text_in_repo} 个；差额 {r.expected_holdout_missing_text} 个位于留出集，"
          "ID 不在本仓库，需外部回执确认。缺失正文均为 `text: null`（官方因版权不分发 PubMed 摘要）。", ""]
    for c in r.collections:
        L += [f"### {c.name}（{len(c.missing_text_ids)}）", "", _ids_block(c.missing_text_ids), ""]

    L += ["## 4. 元数据字段覆盖", "",
          "字段名来自官方 README “Item fields”。覆盖 = 非空值条数。供 MR 05（去重）、MR 16（趋势）使用。", "",
          "| 集合 | 总数 | " + " | ".join(METADATA_FIELDS) + " | A | B | both | 日期范围 |",
          "| --- | ---: | " + " | ".join("---:" for _ in METADATA_FIELDS) + " | ---: | ---: | ---: | --- |"]
    for name, cov in r.coverage.items():
        L.append(f"| {name} | {cov['total']} | " + " | ".join(str(cov["fields"][f]) for f in METADATA_FIELDS)
                 + " | " + " | ".join(str(cov["products"][p]) for p in PRODUCTS)
                 + f" | {cov['date_min']} – {cov['date_max']} |")
    L += ["", "来源分布（source）：", ""]
    L += [f"- {name}：" + "，".join(f"{k} {v}" for k, v in cov["sources"].items()) for name, cov in r.coverage.items()]
    L += ["", "- 日期格式：全部为 `YYYY-MM-DD` 时上表“不一致项”为空；product 取值限 A / B / both。",
          "- 比赛包不含去重标记字段；去重标记由 MR 05 自行生成。", ""]

    L += ["## 5. 外部回执（人工）", "",
          f"- 已有：留出集缺失正文 {r.expected_holdout_missing_text} 条（STATUS.md，人工恢复 9/9，2026-11-07）。"
          "split_manifest 记录完整拆分哈希 split_full_sha256。",
          "- 待人工：在外部验证环境核对完整开发集 60 条的条数、ID 无重复且与测试集/unlabeled 无交叉，"
          "以及留出集缺失正文 ID；由 A 记录聚合回执（只记条数、哈希与结论，不记正文或金标）。", ""]
    return "\n".join(L)
