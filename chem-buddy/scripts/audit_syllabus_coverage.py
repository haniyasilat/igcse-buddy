"""Audit local PDFs against Cambridge 0620 syllabus topic requirements."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import PDF_DIR  # noqa: E402
from src.ingest import list_pdf_files  # noqa: E402

SYLLABUS_TOPICS = [
    ("1", "States of matter", ["1.", "topic 1", "states of matter"]),
    ("2", "Atoms, elements and compounds", ["2.", "topic 2"]),
    ("3", "Stoichiometry", ["3.", "topic 3", "stoichiometry"]),
    ("4", "Electrochemistry", ["4.", "topic 4", "electrolysis", "fuel cell"]),
    ("5", "Chemical energetics", ["5.", "topic 5", "energetics", "exothermic"]),
    ("6", "Chemical reactions", ["6.", "topic 6", "reaction", "redox", "equilibrium"]),
    ("7", "Acids, bases and salts", ["7.", "topic 7", "acid", "base", "salt"]),
    ("8", "The Periodic Table", ["8.", "topic 8", "periodic", "group i", "group vii"]),
    ("9", "Metals", ["9.", "topic 9", "metal", "alloy", "reactivity"]),
    ("10", "Chemistry of the environment", ["10.", "topic 10", "fertiliser", "air quality", "water.pdf"]),
    ("11", "Organic chemistry", ["11.", "topic 11", "alkane", "alkene", "polymer", "organic"]),
    ("12", "Experimental techniques", ["12.", "topic 12", "chromatography", "titration"]),
    ("13", "Practical skills", ["practical skills", "topic 13"]),
]

REQUIRED_SYLLABI = [
    "cambridge-0620-chemistry-syllabus-2026-2028.pdf",
    "cambridge-0620-chemistry-syllabus-2023-2025.pdf",
]


def classify(p: Path) -> str:
    rel = str(p.relative_to(PDF_DIR)).replace("\\", "/").lower()
    if "past-papers" in rel:
        return "past_papers"
    if "syllabus" in p.name.lower() or p.name.startswith("cambridge-0620"):
        return "syllabus"
    if "pmt" in rel or rel.startswith("pmt/"):
        return "pmt"
    return "other"


def main() -> int:
    pdfs = list_pdf_files()
    buckets: dict[str, list[Path]] = {"syllabus": [], "pmt": [], "past_papers": [], "other": []}
    for p in pdfs:
        buckets[classify(p)].append(p)

    print("=" * 60)
    print("0620 CHEMISTRY — SYLLABUS CONTENT AUDIT")
    print("=" * 60)
    print(f"Total PDFs: {len(pdfs)}")
    for key in ("syllabus", "pmt", "past_papers", "other"):
        print(f"  {key}: {len(buckets[key])}")

    print("\n--- Official syllabi ---")
    present_names = {p.name for p in buckets["syllabus"]}
    for name in REQUIRED_SYLLABI:
        status = "OK" if name in present_names else "MISSING"
        print(f"  [{status}] {name}")

    print("\n--- 13 syllabus topics (PMT revision notes) ---")
    pmt_names = [p.name.lower() for p in buckets["pmt"]] + [p.name.lower() for p in buckets["other"]]
    missing_topics: list[str] = []
    for tid, title, patterns in SYLLABUS_TOPICS:
        hits = [n for n in pmt_names if any(pat in n for pat in patterns)]
        status = "OK" if hits else "MISSING"
        print(f"  [{status}] Topic {tid}: {title} ({len(hits)} files)")
        if not hits:
            missing_topics.append(f"{tid}: {title}")

    print("\n--- Past papers ---")
    if buckets["past_papers"]:
        years = sorted({p.parent.parent.name for p in buckets["past_papers"] if p.parent.parent != PDF_DIR})
        print(f"  OK {len(buckets['past_papers'])} files across years: {', '.join(years)}")
    else:
        print("  MISSING No past papers — run DOWNLOAD_PAST_PAPERS.bat")

    print("\n--- Other IGCSE subjects in repo ---")
    print("  MISSING Physics (0625), Biology (0610), etc. — Chemistry only")

    if missing_topics:
        print("\nGAPS:")
        for t in missing_topics:
            print(f"  - Topic {t}")
        return 1

    gaps = []
    if "cambridge-0620-chemistry-syllabus-2023-2025.pdf" not in present_names:
        gaps.append("2023-2025 syllabus PDF")
    if not buckets["past_papers"]:
        gaps.append("Past papers (2021-2025)")

    if gaps:
        print("\nREMAINING GAPS (non-topic):")
        for g in gaps:
            print(f"  - {g}")
        return 1

    print("\nRESULT: All 13 topic note areas present.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
