"""
Download official Cambridge IGCSE Chemistry (0620) past papers (2021–2025).

Source: https://www.cambridgeinternational.org (free, official)
Only question papers and mark schemes — no paid third-party sites.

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
from urllib.parse import quote, urljoin

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import PDF_DIR  # noqa: E402

OUT_ROOT = PDF_DIR / "past-papers"
MANIFEST_PATH = Path(__file__).resolve().parent / "past_papers_manifest.json"
SYLLABUS_NOTES = OUT_ROOT / "SYLLABUS_NOTES.txt"
BASE = "https://www.cambridgeinternational.org"
PAST_PAPERS_PAGE = (
    f"{BASE}/programmes-and-qualifications/"
    "cambridge-igcse-chemistry-0620/past-papers/"
)
HEADERS = {"User-Agent": "IGCSE-Buddy/1.0 (educational; personal revision)"}
YEARS = {2021, 2022, 2023, 2024, 2025}
DOC_TYPES = ("question-paper", "mark-scheme", "insert")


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
    if s in ("june", "mj"):
        return "may-june"
    if "october" in s or "november" in s or "oct-nov" in s or s == "on":
        return "oct-nov"
    if "march" in s:
        return "march"
    return None


def parse_paper_filename(name: str) -> dict | None:
    """Parse Cambridge Image PDF filenames like june-2024-question-paper-41.pdf."""
    name = name.lower()
    m = re.search(
        r"(may-june|june|october-november|november|march)-(\d{4})-"
        r"(question-paper|mark-scheme|insert)-(\d{2})\.pdf",
        name,
    )
    if not m:
        return None
    session = normalize_session(m.group(1))
    if not session:
        return None
    year = int(m.group(2))
    if year not in YEARS:
        return None
    return {
        "year": year,
        "session": session,
        "doc_type": m.group(3).replace("-", "_"),
        "paper": m.group(4),
    }


def chemistry_0620_pdf(url: str, content: bytes) -> bool:
    """Confirm PDF is Chemistry 0620 (filename hint or first-page text)."""
    low = url.lower()
    if "0620" in low or "chemistry-0620" in low:
        return True
    if "question-paper" in low or "mark-scheme" in low or "insert" in low:
        # Cambridge stores many subjects; verify content when possible
        try:
            from pypdf import PdfReader
            import io

            reader = PdfReader(io.BytesIO(content[:500_000]))
            if reader.pages:
                text = (reader.pages[0].extract_text() or "").upper()
                if "0620" in text or ("CHEMISTRY" in text and "IGCSE" in text):
                    return True
        except Exception:
            pass
        # Filename-only match for chemistry subject pages (0620 papers lack code in URL)
        return "chemistry" in low or re.search(r"-(1[1-3]|2[1-3]|3[1-3]|4[1-3]|5[1-3]|6[1-3])\.pdf", low)
    return False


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
    """Scrape official pages and site search for /Images/*.pdf links."""
    urls: set[str] = set()
    pages = [
        PAST_PAPERS_PAGE,
        f"{BASE}/programmes-and-qualifications/cambridge-igcse-chemistry-0620/",
    ]
    for year in sorted(YEARS):
        for kind in ("question-paper", "mark-scheme"):
            pages.append(f"{BASE}/search/?q={quote(f'0620 chemistry {year} {kind}')}")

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
    if not any(dt in fname for dt in DOC_TYPES):
        return None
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
    text = """Cambridge IGCSE Chemistry (0620) — syllabus alignment notes
============================================================

IGCSE Buddy downloads official past papers for personal revision.
Past papers are NOT an official Cambridge product when used inside this app.

SYLLABUS VERSIONS
-----------------
• 2023–2025 syllabus (exams 2023, 2024, 2025)
  PDF: cambridge-0620-chemistry-syllabus-2023-2025 (595428)
  Past papers from 2023–2025 align closely with this specification.

• 2026–2028 syllabus (exams from 2026 onwards)
  PDF: cambridge-0620-chemistry-syllabus-2026-2028 (697205)
  Some topic emphasis and wording changed — check the syllabus "Changes"
  section before treating 2025 papers as perfect predictors for 2026 mocks.

Papers in this folder (2021–2025)
---------------------------------
• 2021–2022: pre-2023 syllabus — mostly compatible; a few topics differ.
• 2023–2025: 2023–2025 syllabus — best match for current 0620 exams.
• Oct/Nov series: same syllabus year label as the calendar year of the exam.
• March series (India): included when Cambridge hosts them; not every year.

HOW TO USE
----------
• Exam-style practice: use question papers, then mark schemes.
• RAG / chat: the app tags these as doc_type=past_paper with year + session.
• If a question seems "off syllabus", check which syllabus year you are sitting.

DISCLAIMER
----------
Copyright © Cambridge University Press & Assessment. Papers are reproduced
for personal study under Cambridge's free past-paper access. Do not
redistribute PDFs publicly.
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
        if not chemistry_0620_pdf(entry.url, resp.content):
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
    print("IGCSE Buddy — Cambridge 0620 past papers (2021–2025)")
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
        time.sleep(0.2)

    print("\n" + "-" * 60)
    print(
        f"Done: {stats.get('ok', 0)} downloaded, "
        f"{stats.get('skip', 0)} already present, "
        f"{stats.get('fail', 0)} failed, "
        f"{stats.get('skip_not_0620', 0)} skipped (other subject)"
    )
    print(f"Syllabus notes: {SYLLABUS_NOTES}")
    print("Re-run BUILD_INDEX.bat to include new papers in search.")
    ok_or_skip = stats.get("ok", 0) + stats.get("skip", 0)
    return 0 if ok_or_skip > 0 or stats.get("fail", 0) == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
