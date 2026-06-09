"""Print full diagnostic report for IGCSE Buddy."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import BM25_CACHE, CHROMA_DIR, LOCAL_DATA, PDF_DIR, PROJECT_ROOT  # noqa: E402
from src.ingest import list_pdf_files  # noqa: E402


def is_valid_pdf(path: Path) -> bool:
    try:
        return path.stat().st_size > 500 and path.read_bytes()[:4] == b"%PDF"
    except OSError:
        return False


def main() -> int:
    print("=" * 60)
    print("IGCSE Buddy — STATUS CHECK")
    print("=" * 60)
    print(f"Project folder:  {PROJECT_ROOT}")
    print(f"PDF folder:      {PDF_DIR}")
    print(f"Index folder:    {CHROMA_DIR}")
    print(f"BM25 cache:      {BM25_CACHE}")
    print()

    pdfs = list_pdf_files()
    valid = [p for p in pdfs if is_valid_pdf(p)]
    invalid = [p for p in pdfs if p not in valid]

    print(f"PDF files found: {len(pdfs)}  (valid: {len(valid)}, bad: {len(invalid)})")
    for p in valid[:15]:
        print(f"  OK  {p.name} ({p.stat().st_size // 1024} KB)")
    if len(valid) > 15:
        print(f"  ... +{len(valid)-15} more")
    for p in invalid:
        print(f"  BAD {p.name} (not a real PDF — delete and re-run BUILD_INDEX)")

    print()
    chroma_ok = CHROMA_DIR.exists() and any(CHROMA_DIR.iterdir())
    bm25_ok = BM25_CACHE.exists() and BM25_CACHE.stat().st_size > 100
    print(f"Search index (Chroma): {'YES' if chroma_ok else 'NO — run BUILD_INDEX.bat'}")
    print(f"BM25 cache:            {'YES' if bm25_ok else 'NO — run BUILD_INDEX.bat'}")

    print()
    if chroma_ok and bm25_ok and len(valid) >= 3:
        print("RESULT: READY — run FIX_AND_START.bat")
        return 0
    if len(valid) == 0:
        print("RESULT: NO PDFs — BUILD_INDEX failed at download step")
    elif not chroma_ok:
        print("RESULT: PDFs exist but INDEX missing — close app, run BUILD_INDEX.bat")
    else:
        print("RESULT: NOT READY — run BUILD_INDEX.bat")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
