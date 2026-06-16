"""Build the search index from PDFs in data/pdfs/."""

import sys
import traceback
from pathlib import Path

# Allow running as: python scripts/ingest_documents.py
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import PDF_DIR  # noqa: E402
from src.ingest import build_index, download_official_syllabus, list_pdf_files  # noqa: E402


LOG_FILE = Path(__file__).resolve().parent.parent / "build_index.log"


def log(msg: str) -> None:
    print(msg)
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(msg + "\n")


def main() -> None:
    LOG_FILE.write_text("", encoding="utf-8")
    log("=" * 50)
    log("IGCSE Buddy — Document ingestion")
    log("=" * 50)
    log(f"PDF folder: {PDF_DIR}")

    # Try official syllabus even if user forgot to download notes
    try:
        download_official_syllabus()
    except Exception as e:
        log(f"Warning: could not download syllabus: {e}")

    pdfs = list_pdf_files()
    if not pdfs:
        log("\nERROR: No PDFs found in data/pdfs/")
        log("Double-click BUILD_INDEX.bat to download notes first.")
        sys.exit(1)

    log(f"Found {len(pdfs)} PDF(s):")
    for p in pdfs:
        log(f"  - {p.name}")
    reset = "--reset" in sys.argv
    try:
        build_index(reset=reset)
    except Exception:
        log("\nERROR during index build:")
        tb = traceback.format_exc()
        log(tb)
        print(tb)
        log(f"\nFull log saved to: {LOG_FILE}")
        sys.exit(1)
    log("\nDone! Now run START_WEB.bat (hard-refresh browser with Ctrl+Shift+R)")


if __name__ == "__main__":
    main()
