"""
Find duplicate PDFs in data/pdfs/ and move extras to _duplicates_removed/.

Detection:
  1. Exact SHA-256 file hash
  2. Normalized filename (spaces, dashes, punctuation, case)

Keeps the best file in each group (longer descriptive name, then larger size).
Default is dry-run; pass --apply to move duplicates.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import PDF_DIR  # noqa: E402

SKIP_DIRS = {"_duplicates_removed"}
MIN_PDF_BYTES = 500


@dataclass
class PdfRecord:
    path: Path
    rel: Path
    size: int
    sha256: str
    norm_name: str
    score: float = 0.0


@dataclass
class DuplicateGroup:
    reason: str
    key: str
    files: list[PdfRecord] = field(default_factory=list)


def normalize_filename(name: str) -> str:
    """Lowercase stem with spaces/dashes/punctuation collapsed."""
    stem = Path(name).stem.lower()
    stem = stem.replace("–", "-").replace("—", "-")
    stem = re.sub(r"[^a-z0-9]+", " ", stem)
    return re.sub(r"\s+", " ", stem).strip()


def folder_clarity_score(rel: Path) -> float:
    """Prefer clearer folder layouts (pmt/, topic folders) over loose root dumps."""
    parts = [p.lower() for p in rel.parts[:-1]]
    score = 0.0
    if not parts:
        score -= 1.0
    if "pmt" in parts:
        score += 2.0
    if any(p.startswith("topic") for p in parts):
        score += 1.0
    if "past-papers" in parts:
        score += 1.5
    depth_penalty = max(0, len(parts) - 4) * 0.2
    return score - depth_penalty


def rank_file(rec: PdfRecord) -> float:
    """Higher = keep this copy."""
    name = rec.path.name
    stem_len = len(Path(name).stem)
    return (
        stem_len * 10.0
        + rec.size / 1024.0
        + folder_clarity_score(rec.rel)
        + (2.0 if "topic" in name.lower() else 0.0)
        + (1.0 if "detailed" not in rec.rel.parts and "Topic" in name else 0.0)
    )


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def iter_pdfs(root: Path) -> list[Path]:
    pdfs: list[Path] = []
    for p in sorted(root.rglob("*.pdf")):
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        pdfs.append(p)
    return pdfs


def build_records(pdfs: list[Path], root: Path) -> list[PdfRecord]:
    records: list[PdfRecord] = []
    for path in pdfs:
        try:
            size = path.stat().st_size
        except OSError:
            continue
        if size < MIN_PDF_BYTES:
            continue
        if path.read_bytes()[:4] != b"%PDF":
            continue
        rel = path.relative_to(root)
        rec = PdfRecord(
            path=path,
            rel=rel,
            size=size,
            sha256=sha256_file(path),
            norm_name=normalize_filename(path.name),
        )
        rec.score = rank_file(rec)
        records.append(rec)
    return records


def find_duplicate_groups(records: list[PdfRecord]) -> list[DuplicateGroup]:
    by_hash: dict[str, list[PdfRecord]] = defaultdict(list)
    by_name: dict[str, list[PdfRecord]] = defaultdict(list)
    for rec in records:
        by_hash[rec.sha256].append(rec)
        by_name[rec.norm_name].append(rec)

    groups: list[DuplicateGroup] = []
    seen_keys: set[str] = set()

    for sha, files in sorted(by_hash.items()):
        if len(files) < 2:
            continue
        key = f"hash:{sha[:16]}"
        if key not in seen_keys:
            groups.append(DuplicateGroup(reason="identical content (SHA-256)", key=key, files=files))
            seen_keys.add(key)

    for norm, files in sorted(by_name.items()):
        if len(files) < 2:
            continue
        # Skip if already fully covered by a hash group with same file set
        paths = {f.path for f in files}
        already = any(paths == {f.path for f in g.files} for g in groups)
        if already:
            continue
        key = f"name:{norm[:60]}"
        if key in seen_keys:
            continue
        groups.append(DuplicateGroup(reason="similar filename", key=key, files=files))
        seen_keys.add(key)

    return groups


def pick_keep_and_remove(group: DuplicateGroup) -> tuple[PdfRecord, list[PdfRecord]]:
    ranked = sorted(group.files, key=lambda r: r.score, reverse=True)
    keep = ranked[0]
    remove = ranked[1:]
    return keep, remove


def move_duplicate(src: Path, root: Path, dup_root: Path) -> Path:
    rel = src.relative_to(root)
    dest = dup_root / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        stem, suffix = dest.stem, dest.suffix
        n = 2
        while dest.exists():
            dest = dest.with_name(f"{stem}__dup{n}{suffix}")
            n += 1
    shutil.move(str(src), str(dest))
    return dest


def print_report(
    records: list[PdfRecord],
    groups: list[DuplicateGroup],
    *,
    apply: bool,
    moved: list[tuple[Path, Path]],
) -> None:
    print("=" * 60)
    print("IGCSE Buddy — PDF deduplication report")
    print("=" * 60)
    print(f"Scanned: {len(records)} valid PDF(s) under {PDF_DIR}")
    print(f"Duplicate groups: {len(groups)}")
    print(f"Mode: {'APPLY (files moved)' if apply else 'DRY-RUN (no changes)'}")
    print()

    total_remove = 0
    for i, group in enumerate(groups, 1):
        keep, remove = pick_keep_and_remove(group)
        total_remove += len(remove)
        print(f"--- Group {i}: {group.reason} ---")
        print(f"  Key: {group.key}")
        print(f"  KEEP ({keep.size // 1024} KB, score {keep.score:.1f}):")
        print(f"    {keep.rel}")
        for rec in remove:
            print(f"  REMOVE ({rec.size // 1024} KB, score {rec.score:.1f}):")
            print(f"    {rec.rel}")
        print()

    print("-" * 60)
    print(f"Would remove: {total_remove} duplicate file(s)")
    print(f"Would keep:   {len(records) - total_remove} unique file(s)")
    if apply and moved:
        print(f"\nMoved {len(moved)} file(s) to {PDF_DIR / '_duplicates_removed'}:")
        for src_rel, dest in moved:
            print(f"  {src_rel}  ->  {dest.relative_to(PDF_DIR)}")
    elif not apply and total_remove:
        print("\nNo files changed. Re-run with --apply to move duplicates.")
    print("=" * 60)


def main() -> int:
    parser = argparse.ArgumentParser(description="Find and remove duplicate PDFs.")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Move duplicates to data/pdfs/_duplicates_removed/ (default: dry-run)",
    )
    args = parser.parse_args()

    root = PDF_DIR
    if not root.exists():
        print(f"No PDF folder at {root}")
        return 1

    pdfs = iter_pdfs(root)
    if not pdfs:
        print(f"No PDFs found under {root}")
        return 0

    print(f"Hashing {len(pdfs)} PDF(s)...")
    records = build_records(pdfs, root)
    groups = find_duplicate_groups(records)

    moved: list[tuple[Path, Path]] = []
    if args.apply and groups:
        dup_root = root / "_duplicates_removed"
        dup_root.mkdir(parents=True, exist_ok=True)
        # Process hash groups first; skip files already moved
        moved_paths: set[Path] = set()
        for group in groups:
            keep, remove = pick_keep_and_remove(group)
            for rec in remove:
                if rec.path in moved_paths or not rec.path.exists():
                    continue
                dest = move_duplicate(rec.path, root, dup_root)
                moved.append((rec.rel, dest))
                moved_paths.add(rec.path)

    print_report(records, groups, apply=args.apply, moved=moved)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
