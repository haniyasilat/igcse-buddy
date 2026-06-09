"""
Download free PMT CAIE IGCSE Chemistry revision notes (summary + topic definitions).

Source: https://www.physicsandmathstutor.com/chemistry-revision/igcse-cie/
License: PMT notes are CC BY-NC-ND 4.0 — non-commercial, attribution, no derivatives.
Attribution is recorded in data/pdfs/pmt/ATTRIBUTION.txt
"""

from __future__ import annotations

import re
import sys
import time
from pathlib import Path
from urllib.parse import unquote, urlparse

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import PDF_DIR  # noqa: E402

PMT_BASE = "https://www.physicsandmathstutor.com/chemistry-revision/igcse-cie/"
TOPIC_SLUGS = [
    "states-of-matter",
    "atoms-elements-compounds",
    "stoichiometry",
    "electrochemistry",
    "chemical-energetics",
    "chemical-reactions",
    "acids-bases-and-salts",
    "periodic-table",
    "metals",
    "chemistry-of-the-environment",
    "organic-chemistry",
    "experimental-techniques",
    "practical-skills",
]

OUT_DIR = PDF_DIR / "pmt"
HEADERS = {
    "User-Agent": "IGCSE-Buddy/1.0 (educational; personal revision project)",
}


def is_revision_note_pdf(href: str) -> bool:
    """Summary notes + topic definitions + practical skills (not flashcards)."""
    if "pmt.physicsandmathstutor.com/download/Chemistry/GCSE/Notes/CIE-IGCSE/" not in href:
        return False
    if "/Flashcards/" in href:
        return False
    if "/Detailed/" in href or "/Practical-Skills/" in href:
        return True
    name = unquote(Path(urlparse(href).path).name)
    return name.lower().startswith("topic ")


def fetch_topic_pdf_links(topic_slug: str) -> list[str]:
    url = f"{PMT_BASE}{topic_slug}/"
    resp = requests.get(url, headers=HEADERS, timeout=60)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    links: list[str] = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if href.endswith(".pdf") and is_revision_note_pdf(href):
            links.append(href)
    return list(dict.fromkeys(links))


def safe_filename(url: str) -> str:
    name = unquote(Path(urlparse(url).path).name)
    name = name.replace("–", "-").replace("—", "-")
    return re.sub(r'[<>:"|?*]', "_", name)


def download_pdf(url: str, dest: Path) -> bool:
    if dest.exists() and dest.stat().st_size > 1000:
        print(f"  skip (exists): {dest.name}")
        return True
    resp = requests.get(url, headers=HEADERS, timeout=120)
    resp.raise_for_status()
    if not resp.content.startswith(b"%PDF"):
        print(f"  fail (not PDF): {dest.name}")
        return False
    dest.write_bytes(resp.content)
    print(f"  saved: {dest.name} ({len(resp.content) // 1024} KB)")
    return True


def write_attribution(count: int) -> None:
    text = f"""PMT Education — CAIE IGCSE Chemistry revision notes
Source: https://www.physicsandmathstutor.com/chemistry-revision/igcse-cie/
Downloaded for personal / classroom revision use in IGCSE Buddy.

License: Creative Commons CC BY-NC-ND 4.0
https://creativecommons.org/licenses/by-nc-nd/4.0/

You must:
- Attribute PMT Education
- Use non-commercially
- Not share adapted versions of these PDFs

Files downloaded: {count}
"""
    (OUT_DIR / "ATTRIBUTION.txt").write_text(text, encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    all_urls: list[str] = []
    print("Fetching PMT CAIE IGCSE Chemistry note links...")
    for slug in TOPIC_SLUGS:
        print(f"Topic page: {slug}")
        try:
            links = fetch_topic_pdf_links(slug)
            print(f"  found {len(links)} PDF(s)")
            all_urls.extend(links)
            time.sleep(0.5)
        except Exception as e:
            print(f"  error: {e}")

    all_urls = list(dict.fromkeys(all_urls))
    print(f"\nDownloading {len(all_urls)} PDF(s) to {OUT_DIR}...\n")

    ok = 0
    for url in all_urls:
        dest = OUT_DIR / safe_filename(url)
        try:
            if download_pdf(url, dest):
                ok += 1
            time.sleep(0.3)
        except Exception as e:
            print(f"  error {dest.name}: {e}")

    write_attribution(ok)
    print(f"\nDone: {ok}/{len(all_urls)} PDFs in {OUT_DIR}")


if __name__ == "__main__":
    main()
