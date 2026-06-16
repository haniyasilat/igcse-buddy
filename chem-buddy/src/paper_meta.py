"""Format past-paper citations from chunk metadata."""

from __future__ import annotations

import re


def session_from_filename(filename: str) -> str | None:
    low = filename.lower()
    if "june" in low or "mayjune" in low or "may-june" in low:
        return "June"
    if "november" in low or "oct" in low:
        return "November"
    if "march" in low:
        return "March"
    if "specimen" in low:
        return "Specimen"
    return None


def enrich_paper_metadata(meta: dict) -> dict:
    """Add year/session labels from filename when missing."""
    fname = str(meta.get("source_file", ""))
    if not meta.get("year"):
        m = re.search(r"(20\d{2})", fname)
        if m:
            meta = {**meta, "year": m.group(1)}
    if not meta.get("session"):
        sess = session_from_filename(fname)
        if sess:
            meta = {**meta, "session": sess}
    return meta


def paper_citation(meta: dict) -> str:
    meta = enrich_paper_metadata(meta)
    bits: list[str] = []
    if meta.get("session"):
        bits.append(str(meta["session"]))
    if meta.get("year"):
        bits.append(str(meta["year"]))
    if meta.get("paper"):
        bits.append(f"Paper {meta['paper']}")
    part = meta.get("paper_part", "")
    if part == "mark_scheme":
        bits.append("Mark scheme")
    elif part == "question_paper":
        bits.append("Question paper")
    if bits:
        return ", ".join(bits)
    return str(meta.get("source_file", "unknown"))
