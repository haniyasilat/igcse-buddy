"""
Download PMT CAIE IGCSE Chemistry (0620) past papers and topical question PDFs.

Past papers: https://www.physicsandmathstutor.com/past-papers/gcse-chemistry/cie-igcse-paper-N/
Topical Qs:  https://www.physicsandmathstutor.com/chemistry-revision/igcse-cie/{topic}/

Saves to:
  data/pdfs/past-papers/pmt/paper-{N}/{international|9-1}/{QP|MS}/
  data/pdfs/pmt/topical/{topic-slug}/{set}/

Cambridge exam papers via PMT are for personal revision. PMT topic questions are PMT resources.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path
from urllib.parse import unquote, urlparse

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import PAST_PAPER_YEAR_START, PDF_DIR  # noqa: E402
from src.pmt_sources import (  # noqa: E402
    PAPER_NUMBERS,
    PMT_PAST_PAPERS_BASE,
    PMT_REVISION_BASE,
    PMT_USER_AGENT,
    TOPIC_SLUGS,
)

PAST_OUT = PDF_DIR / "past-papers" / "pmt"
TOPICAL_OUT = PDF_DIR / "pmt" / "topical"
HEADERS = {"User-Agent": PMT_USER_AGENT}


def safe_filename(name: str, max_len: int = 180) -> str:
    name = unquote(name).replace("–", "-").replace("—", "-")
    name = re.sub(r'[<>:"|?*]', "_", name)
    name = re.sub(r"\s+", " ", name).strip()
    if len(name) > max_len:
        root, ext = Path(name).stem, Path(name).suffix
        name = root[: max_len - len(ext) - 1] + ext
    return name


def extract_year(text: str) -> int | None:
    m = re.search(r"(20\d{2})", text)
    return int(m.group(1)) if m else None


def is_valid_pdf(path: Path) -> bool:
    try:
        return path.exists() and path.stat().st_size > 500 and path.read_bytes()[:4] == b"%PDF"
    except OSError:
        return False


def download_pdf(url: str, dest: Path, *, force: bool = False) -> str:
    if not force and is_valid_pdf(dest):
        return "skip"
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        resp = requests.get(url, headers=HEADERS, timeout=120)
        resp.raise_for_status()
        if not resp.content.startswith(b"%PDF"):
            return "fail"
        dest.write_bytes(resp.content)
        return "ok"
    except Exception:
        return "fail"


def fetch_page_links(url: str) -> list[str]:
    resp = requests.get(url, headers=HEADERS, timeout=60)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    links: list[str] = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if href.endswith(".pdf"):
            links.append(href)
    return list(dict.fromkeys(links))


def past_paper_dest(url: str) -> Path | None:
    """Map PMT past-paper URL to local path."""
    low = url.lower()
    if "past-papers/cie" not in low:
        return None

    paper_m = re.search(r"/paper-(\d)/", low)
    if not paper_m:
        return None
    paper = paper_m.group(1)

    if "/international/" in low:
        track = "international"
    elif "/9-1/" in low:
        track = "9-1"
    else:
        return None

    if "/qp/" in low or " qp.pdf" in low:
        part = "QP"
    elif "/ms/" in low or " ms.pdf" in low:
        part = "MS"
    else:
        return None

    fname = safe_filename(Path(urlparse(url).path).name)
    return PAST_OUT / f"paper-{paper}" / track / part / fname


def topical_dest(url: str, topic_slug: str) -> Path | None:
    if "topic-qs/caie-igcse" not in url.lower():
        return None
    set_m = re.search(r"/Set-([A-Za-z])/", url, re.I)
    set_id = (set_m.group(1) if set_m else "misc").upper()
    fname = safe_filename(Path(urlparse(url).path).name)
    return TOPICAL_OUT / topic_slug / f"set-{set_id.lower()}" / fname


def collect_past_paper_urls(
    *,
    year_min: int,
    papers: list[int],
    international: bool,
    nine_one: bool,
) -> list[str]:
    urls: list[str] = []
    for n in papers:
        page = f"{PMT_PAST_PAPERS_BASE}/cie-igcse-paper-{n}/"
        print(f"  Scanning paper {n}...")
        try:
            links = fetch_page_links(page)
        except Exception as exc:
            print(f"    WARN: {exc}")
            continue

        for href in links:
            low = href.lower()
            if international and "/international/" in low:
                year = extract_year(unquote(href))
                if year is not None and year < year_min:
                    continue
                urls.append(href)
            elif nine_one and "/9-1/" in low:
                year = extract_year(unquote(href))
                if year is not None and year < year_min:
                    continue
                urls.append(href)
        time.sleep(0.4)

    return list(dict.fromkeys(urls))


def collect_topical_urls(*, topics: list[str], sets: list[str] | None) -> list[tuple[str, str]]:
    """Return (topic_slug, url) pairs."""
    out: list[tuple[str, str]] = []
    allowed_sets = {s.upper() for s in sets} if sets else None

    for slug in topics:
        page = f"{PMT_REVISION_BASE}{slug}/"
        print(f"  Scanning topical: {slug}...")
        try:
            links = fetch_page_links(page)
        except Exception as exc:
            print(f"    WARN: {exc}")
            continue

        for href in links:
            if "topic-qs/caie-igcse" not in href.lower():
                continue
            if allowed_sets:
                m = re.search(r"/Set-([A-Z])/", href, re.I)
                if not m or m.group(1).upper() not in allowed_sets:
                    continue
            out.append((slug, href))
        time.sleep(0.4)

    return out


def write_attribution(path: Path, *, kind: str, count: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = f"""PMT Education — CAIE IGCSE Chemistry 0620 ({kind})
Source: https://www.physicsandmathstutor.com/
Downloaded for personal revision in IGCSE Buddy.

Past papers are Cambridge examination materials hosted by PMT for study.
Topical question packs are PMT exam-style resources by syllabus topic.

Use non-commercially. Attribute PMT Education in any shared work about this project.
Do not redistribute PDFs publicly.

Files downloaded: {count}
"""
    path.write_text(text, encoding="utf-8")


def download_past_papers(
    *,
    year_min: int,
    papers: list[int],
    international: bool,
    nine_one: bool,
    force: bool,
) -> dict[str, int]:
    print(f"\n[1] PMT past papers (from {year_min})...")
    urls = collect_past_paper_urls(
        year_min=year_min,
        papers=papers,
        international=international,
        nine_one=nine_one,
    )
    print(f"  Found {len(urls)} PDF link(s)")

    stats = {"ok": 0, "skip": 0, "fail": 0}
    for url in urls:
        dest = past_paper_dest(url)
        if not dest:
            continue
        result = download_pdf(url, dest, force=force)
        stats[result] = stats.get(result, 0) + 1
        if result == "ok":
            print(f"  OK: {dest.relative_to(PDF_DIR)}")
        time.sleep(0.15)

    write_attribution(PAST_OUT / "ATTRIBUTION.txt", kind="past papers", count=stats["ok"] + stats["skip"])
    return stats


def download_topical(*, topics: list[str], sets: list[str] | None, force: bool) -> dict[str, int]:
    print("\n[2] PMT topical questions by topic...")
    pairs = collect_topical_urls(topics=topics, sets=sets)
    print(f"  Found {len(pairs)} PDF link(s)")

    stats = {"ok": 0, "skip": 0, "fail": 0}
    for slug, url in pairs:
        dest = topical_dest(url, slug)
        if not dest:
            continue
        result = download_pdf(url, dest, force=force)
        stats[result] = stats.get(result, 0) + 1
        if result == "ok":
            print(f"  OK: {dest.relative_to(PDF_DIR)}")
        time.sleep(0.12)

    write_attribution(TOPICAL_OUT / "ATTRIBUTION.txt", kind="topical questions", count=stats["ok"] + stats["skip"])
    return stats


def main() -> int:
    parser = argparse.ArgumentParser(description="Download PMT 0620 past papers and topical PDFs.")
    parser.add_argument("--year-min", type=int, default=PAST_PAPER_YEAR_START, help="Earliest exam year")
    parser.add_argument("--papers", type=str, default="1,2,3,4,5,6", help="Paper numbers e.g. 1,2,3,4")
    parser.add_argument("--no-international", action="store_true", help="Skip International (0620) track")
    parser.add_argument("--nine-one", action="store_true", help="Also download UK 9-1 (0971) track from 2018+")
    parser.add_argument("--past-papers-only", action="store_true")
    parser.add_argument("--topical-only", action="store_true")
    parser.add_argument("--topical-sets", type=str, default="A,B", help="Topical sets to fetch (default A,B)")
    parser.add_argument("--quick", action="store_true", help="Papers 1-4, international only, Set B topical")
    parser.add_argument("--force", action="store_true", help="Re-download existing files")
    args = parser.parse_args()

    if args.quick:
        papers = [1, 2, 3, 4]
        international = True
        nine_one = False
        topical_sets = ["B"]
    else:
        papers = [int(p.strip()) for p in args.papers.split(",") if p.strip()]
        international = not args.no_international
        nine_one = args.nine_one
        topical_sets = [s.strip() for s in args.topical_sets.split(",") if s.strip()]

    do_past = not args.topical_only
    do_topical = not args.past_papers_only

    print("=" * 60)
    print("IGCSE Buddy — PMT past papers & topical questions")
    print("=" * 60)
    print(f"Year from: {args.year_min}")
    if do_past:
        tracks = []
        if international:
            tracks.append("International 0620")
        if nine_one:
            tracks.append("9-1 0971")
        print(f"Papers: {papers} | Tracks: {', '.join(tracks) or 'none'}")
    if do_topical:
        print(f"Topical sets: {topical_sets} | Topics: all {len(TOPIC_SLUGS)}")

    if not international and not nine_one and do_past:
        print("ERROR: enable International and/or --nine-one for past papers")
        return 1

    total_fail = 0
    if do_past:
        stats = download_past_papers(
            year_min=args.year_min,
            papers=papers,
            international=international,
            nine_one=nine_one,
            force=args.force,
        )
        print(f"  Past papers: {stats['ok']} new, {stats['skip']} skipped, {stats['fail']} failed")
        total_fail += stats["fail"]

    if do_topical:
        stats = download_topical(topics=TOPIC_SLUGS, sets=topical_sets, force=args.force)
        print(f"  Topical: {stats['ok']} new, {stats['skip']} skipped, {stats['fail']} failed")
        total_fail += stats["fail"]

    print("\nRe-run BUILD_INDEX.bat to include new PDFs in search.")
    return 0 if total_fail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
