"""
Download official Cambridge IGCSE Chemistry (0620) past papers (2018–2025).

Source: https://www.cambridgeinternational.org (free, official)
Question papers, mark schemes, and inserts — paired by year/session/paper.

Saves to: data/pdfs/past-papers/{year}/{session}/
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import PAST_PAPER_YEAR_END, PAST_PAPER_YEAR_START, PDF_DIR  # noqa: E402

OUT_ROOT = PDF_DIR / "past-papers"
MANIFEST_PATH = Path(__file__).resolve().parent / "past_papers_manifest.json"
SYLLABUS_NOTES = OUT_ROOT / "SYLLABUS_NOTES.txt"
BASE = "https://www.cambridgeinternational.org"
PAST_PAPERS_PAGE = (
    f"{BASE}/programmes-and-qualifications/"
    "cambridge-igcse-chemistry-0620/past-papers/"
)
HEADERS = {"User-Agent": "IGCSE-Buddy/1.0 (educational; personal revision)"}
DOC_TYPES = ("question-paper", "mark-scheme", "insert")

SESSION_FROM_LEGACY = {"s": "may-june", "w": "oct-nov", "m": "march", "y": "may-june"}


def year_range() -> set[int]:
    return set(range(PAST_PAPER_YEAR_START, PAST_PAPER_YEAR_END + 1))


@dataclass
class PaperEntry:
    url: str
    year: int
    session: str
    paper: str
    doc_type: str
    filename: str

    @property
    def dest(self) -> Path:
        return OUT_ROOT / str(self.year) / self.session / self.filename


def is_valid_pdf(path: Path) -> bool:
    try:
        return path.exists() and path.stat().st_size > 500 and path.read_bytes()[:4] == b"%PDF"
    except OSError:
        return False


def normalize_session(raw: str) -> str | None:
    s = raw.lower().replace("_", "-")
    if "may" in s and "june" in s:
        return "may-june"
    if s in ("june", "mj", "summer"):
        return "may-june"
    if "october" in s or "november" in s or "oct-nov" in s or s in ("on", "winter"):
        return "oct-nov"
    if "march" in s:
        return "march"
    if "specimen" in s:
        return "specimen"
    return None


def parse_legacy_0620_filename(name: str) -> dict | None:
    """
  Parse legacy Cambridge filenames, e.g.:
    0620_s18_qp_12.pdf  → May/June 2018 paper 12 question
    0620_w19_ms_21.pdf  → Oct/Nov 2019 paper 21 mark scheme
    """
    low = name.lower()
    m = re.search(r"0620_([swmy])(\d{2})_(qp|ms|in)_(\d{2})\.pdf", low)
    if not m:
        return None
    session = SESSION_FROM_LEGACY.get(m.group(1))
    if not session:
        return None
    year = 2000 + int(m.group(2))
    if year not in year_range():
        return None
    dtype_map = {"qp": "question_paper", "ms": "mark_scheme", "in": "insert"}
    return {
        "year": year,
        "session": session,
        "doc_type": dtype_map[m.group(3)],
        "paper": m.group(4),
    }


def parse_paper_filename(name: str) -> dict | None:
    """Parse Cambridge Image PDF filenames (several naming conventions)."""
    legacy = parse_legacy_0620_filename(name)
    if legacy:
        return legacy

    low = name.lower()

    if "examiner-report" in low or "grade-threshold" in low:
        return None

    # june-2024-question-paper-41.pdf OR june-2024-mark-scheme-paper-11.pdf
    m = re.search(
        r"(may-june|june|october-november|november|march|specimen)-(\d{4})-"
        r"(question-paper|mark-scheme|insert)(?:-paper)?-(\d{2})\.pdf",
        low,
    )
    if m:
        session = normalize_session(m.group(1))
        year = int(m.group(2))
        if session and year in year_range():
            return {
                "year": year,
                "session": session,
                "doc_type": m.group(3).replace("-", "_"),
                "paper": m.group(4),
            }

    # 595750-2023-specimen-paper-1.pdf / 595728-2023-specimen-paper-1-mark-scheme.pdf
    m = re.search(
        r"-(\d{4})-specimen-paper-(\d+)(?:-mark-scheme)?\.pdf",
        low,
    )
    if m:
        year = int(m.group(1))
        if year in year_range():
            doc_type = "mark_scheme" if "mark-scheme" in low else "question_paper"
            return {
                "year": year,
                "session": "specimen",
                "doc_type": doc_type,
                "paper": m.group(2).zfill(2),
            }

    return parse_flexible_cambridge_filename(name)


def parse_flexible_cambridge_filename(name: str) -> dict | None:
    """Fallback parser for /Images/*.pdf names from Cambridge past-papers page."""
    low = name.lower()
    if not low.endswith(".pdf"):
        return None
    if any(skip in low for skip in ("examiner-report", "grade-threshold", "confidential")):
        return None

    year_m = re.search(r"(20\d{2})", low)
    if not year_m:
        return None
    year = int(year_m.group(1))
    if year not in year_range():
        return None

    if "mark-scheme" in low or re.search(r"[_-]ms[_-]", low):
        doc_type = "mark_scheme"
    elif "insert" in low:
        doc_type = "insert"
    elif "question-paper" in low or re.search(r"[_-]qp[_-]", low) or "specimen-paper" in low:
        doc_type = "question_paper"
    else:
        return None

    if "specimen" in low:
        session = "specimen"
    elif "march" in low:
        session = "march"
    elif "october" in low or "november" in low or re.search(r"[_-]w\d{2}[_-]", low):
        session = "oct-nov"
    else:
        session = "may-june"

    paper_m = re.search(
        r"(?:question-paper-|mark-scheme-paper-|specimen-paper-|paper-)(\d{1,2})",
        low,
    )
    if not paper_m:
        paper_m = re.search(r"-(\d{2})\.pdf$", low)
    paper = paper_m.group(1).zfill(2) if paper_m else "00"

    return {
        "year": year,
        "session": session,
        "doc_type": doc_type,
        "paper": paper,
    }


def looks_like_0620_paper(url: str, filename: str = "") -> bool:
    """Filename/URL heuristics before expensive PDF text sniffing."""
    fname = filename or Path(url).name
    if parse_paper_filename(fname):
        return True
    low = f"{url} {fname}".lower()
    if "0620" in low:
        return True
    if re.search(r"0620_[swmy]\d{2}_(qp|ms|in)_", low):
        return True
    if re.search(r"(question-paper|mark-scheme|insert)(?:-paper)?-\d{1,2}\.pdf", low):
        return True
    if "specimen-paper" in low:
        return True
    if "chemistry-0620" in low or "chemistry/0620" in low:
        return True
    return False


def chemistry_0620_pdf(url: str, content: bytes, filename: str = "") -> bool:
    """Confirm PDF is Chemistry 0620."""
    fname = filename or Path(url).name

    # Trust parsed filenames from official Cambridge past-papers page
    if "cambridgeinternational.org" in url.lower() and parse_paper_filename(fname):
        return True

    if not looks_like_0620_paper(url, fname):
        return False

    low = url.lower()
    if "0620" in low or "chemistry-0620" in low:
        return True

    try:
        from pypdf import PdfReader
        import io

        reader = PdfReader(io.BytesIO(content[:800_000]))
        if reader.pages:
            text = (reader.pages[0].extract_text() or "").upper()
            if "0620" in text or ("CHEMISTRY" in text and "IGCSE" in text):
                return True
    except Exception:
        pass

    return looks_like_0620_paper(url, fname)


def _extract_pdf_urls(html: str) -> set[str]:
    found: set[str] = set()
    for match in re.finditer(r'["\'](/Images/[^"\']+\.pdf)["\']', html):
        found.add(urljoin(BASE, match.group(1)))
    for match in re.finditer(
        r"https?://www\.cambridgeinternational\.org/Images/[^\s\"']+\.pdf", html
    ):
        found.add(match.group(0))
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all(["a", "link"], href=True):
        href = tag["href"]
        if "/Images/" in href and href.endswith(".pdf"):
            found.add(urljoin(BASE, href))
    return found


def discover_from_cambridge() -> list[str]:
    """
    Scrape official Cambridge 0620 past-papers page for /Images/*.pdf links.
    Note: Cambridge only exposes recent series in static HTML (2023 specimen + 2024).
    Older years (2018–2022) require manual download from their site year selector.
    """
    urls: set[str] = set()
    pages = [
        PAST_PAPERS_PAGE,
        f"{BASE}/programmes-and-qualifications/cambridge-igcse-chemistry-0620/",
    ]

    for page in pages:
        try:
            resp = requests.get(page, headers=HEADERS, timeout=60)
            resp.raise_for_status()
        except Exception as exc:
            print(f"  WARN: could not fetch {page}: {exc}")
            continue
        urls.update(_extract_pdf_urls(resp.text))
    return sorted(urls)


def load_manifest_entries() -> list[PaperEntry]:
    entries: list[PaperEntry] = []
    if not MANIFEST_PATH.exists():
        return entries
    data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    for item in data.get("files", []):
        url = item["url"]
        fname = item.get("filename") or Path(url).name
        meta = parse_paper_filename(fname)
        if not meta and "year" in item:
            meta = {
                "year": int(item["year"]),
                "session": item["session"],
                "doc_type": item.get("doc_type", "question_paper").replace("-", "_"),
                "paper": str(item.get("paper", "00")),
            }
        if not meta:
            continue
        entries.append(
            PaperEntry(
                url=url,
                year=meta["year"],
                session=meta["session"],
                paper=meta["paper"],
                doc_type=meta["doc_type"],
                filename=fname,
            )
        )
    return entries


def url_to_entry(url: str) -> PaperEntry | None:
    fname = Path(url).name
    meta = parse_paper_filename(fname)
    if not meta:
        return None
    doc_type = meta["doc_type"]
    return PaperEntry(
        url=url,
        year=meta["year"],
        session=meta["session"],
        paper=meta["paper"],
        doc_type=doc_type,
        filename=fname,
    )


def build_local_filename(entry: PaperEntry) -> str:
    """Consistent local name: 0620_{session}_{year}_p{paper}_{type}.pdf"""
    sess = entry.session.replace("-", "")
    dtype = entry.doc_type.replace("_", "-")
    return f"0620_{sess}_{entry.year}_p{entry.paper}_{dtype}.pdf"


def write_syllabus_notes() -> None:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    text = f"""Cambridge IGCSE Chemistry (0620) — syllabus alignment notes
============================================================

IGCSE Buddy downloads official past papers for personal revision.
Past papers are NOT an official Cambridge product when used inside this app.

SYLLABUS VERSIONS
-----------------
• 2023–2025 syllabus (exams 2023, 2024, 2025)
  PDF: cambridge-0620-chemistry-syllabus-2023-2025 (595428)

• 2026–2028 syllabus (exams from 2026 onwards)
  PDF: cambridge-0620-chemistry-syllabus-2026-2028 (697205)
  Use Syllabus check mode in the app to see if a topic is on the current spec.

Papers in this folder ({PAST_PAPER_YEAR_START}–{PAST_PAPER_YEAR_END})
---------------------------------
• 2018–2022: not in Cambridge static HTML — add PDFs manually if needed.
• 2023 specimen + 2024 series: auto-downloaded from Cambridge when available.
• Oct/Nov and March series: add manually from Cambridge past-papers page.

PAIRING
-------
Each question paper should have a matching mark scheme (same year, session, paper number).
Re-run DOWNLOAD_PAST_PAPERS.bat then BUILD_INDEX.bat after adding papers.

DISCLAIMER
----------
Copyright © Cambridge University Press & Assessment. Personal study only.
"""
    SYLLABUS_NOTES.write_text(text, encoding="utf-8")


def download_entry(entry: PaperEntry, force: bool = False) -> str:
    dest = entry.dest.parent / build_local_filename(entry)
    if not force and is_valid_pdf(dest):
        return "skip"

    try:
        resp = requests.get(entry.url, headers=HEADERS, timeout=120)
        if resp.status_code != 200 or resp.content[:4] != b"%PDF":
            return "fail"
        if not chemistry_0620_pdf(entry.url, resp.content, entry.filename):
            return "skip_not_0620"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(resp.content)
        return "ok"
    except Exception:
        return "fail"


def collect_entries(discover: bool) -> list[PaperEntry]:
    by_url: dict[str, PaperEntry] = {}

    for entry in load_manifest_entries():
        by_url[entry.url] = entry

    if discover:
        print("Discovering papers from Cambridge website...")
        found = discover_from_cambridge()
        print(f"  Found {len(found)} PDF link(s) on Cambridge pages")
        for url in found:
            entry = url_to_entry(url)
            if entry:
                by_url.setdefault(entry.url, entry)

    return sorted(by_url.values(), key=lambda e: (e.year, e.session, e.paper, e.doc_type))


def print_pairing_summary() -> None:
    """Report question papers missing mark schemes."""
    qps: dict[tuple, Path] = {}
    mss: set[tuple] = set()
    for pdf in OUT_ROOT.glob("**/*.pdf"):
        low = pdf.name.lower()
        m = re.search(r"0620_(\w+)_(\d{4})_p(\d{2})_(question-paper|mark-scheme)", low)
        if not m:
            continue
        key = (m.group(2), m.group(1), m.group(3))
        if "question-paper" in low:
            qps[key] = pdf
        else:
            mss.add(key)
    missing = [k for k in qps if k not in mss]
    print(f"\nPairing: {len(qps)} question paper(s), {len(mss)} mark scheme(s)")
    if missing:
        print(f"  Missing mark schemes for {len(missing)} paper(s) (Cambridge may not host all)")
        for key in sorted(missing)[:8]:
            print(f"    {key[0]} {key[1]} paper {key[2]}")
        if len(missing) > 8:
            print(f"    ... +{len(missing) - 8} more")


def main() -> int:
    parser = argparse.ArgumentParser(description="Download official 0620 past papers.")
    parser.add_argument("--force", action="store_true", help="Re-download even if file exists")
    parser.add_argument(
        "--no-discover",
        action="store_true",
        help="Use manifest only (skip live Cambridge page scrape)",
    )
    args = parser.parse_args()

    print("=" * 60)
    print(
        f"IGCSE Buddy — Cambridge 0620 past papers "
        f"({PAST_PAPER_YEAR_START}–{PAST_PAPER_YEAR_END})"
    )
    print("=" * 60)
    print(f"Output: {OUT_ROOT}")
    print("Source: cambridgeinternational.org (official, free)\n")

    write_syllabus_notes()
    entries = collect_entries(discover=not args.no_discover)

    if not entries:
        print("No papers in manifest. Add URLs to scripts/past_papers_manifest.json")
        print("or run without --no-discover when online.")
        return 1

    print(f"Manifest + discovery: {len(entries)} paper(s) to process\n")

    stats = {"ok": 0, "skip": 0, "fail": 0, "skip_not_0620": 0}
    for entry in entries:
        result = download_entry(entry, force=args.force)
        stats[result] = stats.get(result, 0) + 1
        label = build_local_filename(entry)
        if result == "ok":
            print(f"  OK: {label}")
        elif result == "skip":
            print(f"  skip (exists): {label}")
        elif result == "skip_not_0620":
            print(f"  skip (not 0620): {entry.url}")
        else:
            print(f"  FAIL: {label}  ({entry.url})")
        time.sleep(0.15)

    print("\n" + "-" * 60)
    print(
        f"Done: {stats.get('ok', 0)} downloaded, "
        f"{stats.get('skip', 0)} already present, "
        f"{stats.get('fail', 0)} failed, "
        f"{stats.get('skip_not_0620', 0)} skipped (other subject)"
    )
    print_pairing_summary()
    print(f"\nSyllabus notes: {SYLLABUS_NOTES}")
    print("Re-run BUILD_INDEX.bat to include new papers in search.")
    ok_or_skip = stats.get("ok", 0) + stats.get("skip", 0)
    return 0 if ok_or_skip > 0 or stats.get("fail", 0) == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
