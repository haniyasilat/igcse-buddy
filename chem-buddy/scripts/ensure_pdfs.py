"""
Download PDFs required for IGCSE Buddy.
Uses direct PMT URLs + validates every file is a real PDF.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from urllib.parse import quote

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import PDF_DIR, SYLLABUS_FILENAME  # noqa: E402
from src.ingest import download_official_syllabus, list_pdf_files  # noqa: E402

OUT = PDF_DIR / "pmt"
BASE = "https://pmt.physicsandmathstutor.com/download/Chemistry/GCSE/Notes/CIE-IGCSE"

# (remote path under CIE-IGCSE, local filename)
PMT_FILES = [
    ("1-States-of-Matter/Detailed/1.1 Solids, liquids and gases.pdf", "1.1 Solids liquids and gases.pdf"),
    ("1-States-of-Matter/Detailed/1.2 Diffusion.pdf", "1.2 Diffusion.pdf"),
    ("1-States-of-Matter/Topic 1 States of Matter.pdf", "Topic 1 States of Matter.pdf"),
    ("2-Atoms-Elements-and-Compounds/Detailed/2.1 Elements, compounds and mixtures .pdf", "2.1 Elements compounds and mixtures.pdf"),
    ("2-Atoms-Elements-and-Compounds/Detailed/2.2 Atomic structure and the Periodic Table .pdf", "2.2 Atomic structure.pdf"),
    ("2-Atoms-Elements-and-Compounds/Detailed/2.3 Isotopes .pdf", "2.3 Isotopes.pdf"),
    ("2-Atoms-Elements-and-Compounds/Detailed/2.4 Ions and ionic bonds .pdf", "2.4 Ions and ionic bonds.pdf"),
    ("2-Atoms-Elements-and-Compounds/Topic 2 Atoms, Elements and Compounds.pdf", "Topic 2 Atoms Elements and Compounds.pdf"),
    ("4-Electrochemistry/Detailed/4.1 Electrolysis.pdf", "4.1 Electrolysis.pdf"),
    ("4-Electrochemistry/Topic 4 Electrochemistry.pdf", "Topic 4 Electrochemistry.pdf"),
    ("5-Chemical-Energetics/Detailed/5.1 Exothermic and endothermic reactions.pdf", "5.1 Exothermic endothermic.pdf"),
    ("5-Chemical-Energetics/Topic 5 Chemical Energetics.pdf", "Topic 5 Chemical Energetics.pdf"),
    ("6-Chemical-Reactions/Detailed/6.1 Physical and chemical changes.pdf", "6.1 Physical and chemical changes.pdf"),
    ("6-Chemical-Reactions/Detailed/6.2 Rate of reaction.pdf", "6.2 Rate of reaction.pdf"),
    ("6-Chemical-Reactions/Topic 6 Chemical Reactions.pdf", "Topic 6 Chemical Reactions.pdf"),
    ("8-The-Periodic-Table/Detailed/8.1 Arrangement of elements.pdf", "8.1 Arrangement of elements.pdf"),
    ("8-The-Periodic-Table/Topic 8 The Periodic Table.pdf", "Topic 8 The Periodic Table.pdf"),
    ("9-Metals/Detailed/9.1 Properties of metals.pdf", "9.1 Properties of metals.pdf"),
    ("9-Metals/Detailed/9.4 Reactivity series.pdf", "9.4 Reactivity series.pdf"),
    ("9-Metals/Topic 9 Metals.pdf", "Topic 9 Metals.pdf"),
    ("12-Experimental-Techniques/Topic 12 Experimental Techniques and Chemical Analysis.pdf", "Topic 12 Experimental Techniques.pdf"),
]

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) IGCSE-Buddy/1.0"}


def is_valid_pdf(path: Path) -> bool:
    try:
        return path.exists() and path.stat().st_size > 500 and path.read_bytes()[:4] == b"%PDF"
    except OSError:
        return False


def build_urls(remote_path: str) -> list[str]:
    """Try a few URL encodings — PMT paths have spaces and special dashes."""
    variants = [
        f"{BASE}/{remote_path}",
        f"{BASE}/" + quote(remote_path, safe="/"),
        f"{BASE}/" + remote_path.replace(" ", "%20"),
    ]
    # en-dash vs hyphen
    if "–" in remote_path:
        variants.append(f"{BASE}/" + remote_path.replace("–", "-").replace(" ", "%20"))
    out = []
    for u in variants:
        if u not in out:
            out.append(u)
    return out


def download_one(remote_path: str, local_name: str, force: bool = False) -> bool:
    OUT.mkdir(parents=True, exist_ok=True)
    dest = OUT / local_name

    if not force and is_valid_pdf(dest):
        print(f"  skip (already OK): {local_name}")
        return True

    if dest.exists() and not is_valid_pdf(dest):
        dest.unlink()
        print(f"  re-download (was corrupt): {local_name}")

    for url in build_urls(remote_path):
        try:
            r = requests.get(url, headers=HEADERS, timeout=120)
            if r.status_code == 200 and r.content[:4] == b"%PDF":
                dest.write_bytes(r.content)
                print(f"  OK: {local_name} ({len(r.content) // 1024} KB)")
                return True
        except Exception:
            continue

    print(f"  FAIL: {local_name}")
    return False


def main() -> int:
    force = "--force" in sys.argv
    print("=" * 50)
    print("Downloading PDFs for IGCSE Buddy")
    print("=" * 50)

    print("\n[1] Cambridge official syllabus...")
    try:
        download_official_syllabus(force=force)
        syl = PDF_DIR / SYLLABUS_FILENAME
        print(f"  {'OK' if is_valid_pdf(syl) else 'FAIL'}: {SYLLABUS_FILENAME}")
    except Exception as e:
        print(f"  WARN: {e}")

    print(f"\n[2] PMT notes ({len(PMT_FILES)} files)...")
    print("  skip = already downloaded correctly (this is GOOD)")
    print("  FAIL = could not download (app still works with other PDFs)\n")

    ok = 0
    fail = 0
    for remote, local in PMT_FILES:
        if download_one(remote, local, force=force):
            ok += 1
        else:
            fail += 1
        time.sleep(0.15)

    pdfs = list_pdf_files()
    valid = [p for p in pdfs if is_valid_pdf(p)]

    print(f"\nSummary: {ok} OK, {fail} failed, {len(valid)} valid PDFs total")
    if len(valid) < 3:
        print("\nERROR: Need at least 3 valid PDFs. Check internet connection.")
        return 1

    print("\nPDF download OK — next step will build the search index.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
