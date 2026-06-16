"""Topic labels and PDF/metadata matching for filtered retrieval."""

from __future__ import annotations

import re
from pathlib import Path

from src.pmt_sources import TOPIC_SLUGS

TOPIC_LABELS: dict[str, str] = {
    "states-of-matter": "States of matter",
    "atoms-elements-compounds": "Atoms & bonding",
    "stoichiometry": "Stoichiometry & moles",
    "electrochemistry": "Electrochemistry",
    "chemical-energetics": "Energetics",
    "chemical-reactions": "Rates & equilibrium",
    "acids-bases-and-salts": "Acids, bases & salts",
    "periodic-table": "Periodic table",
    "metals": "Metals",
    "chemistry-of-the-environment": "Environment",
    "organic-chemistry": "Organic chemistry",
    "experimental-techniques": "Experimental techniques",
    "practical-skills": "Practical skills",
}

_ALL_TOPICS = "All topics"


def all_topic_options() -> list[str]:
    return [_ALL_TOPICS] + [TOPIC_LABELS[s] for s in TOPIC_SLUGS]


def topic_filter_key(label: str) -> str | None:
    if label == _ALL_TOPICS:
        return None
    for slug, name in TOPIC_LABELS.items():
        if name == label:
            return slug
    return label.lower().replace(" ", "-")


def _topic_from_filename(name: str) -> str | None:
    """e.g. '11.7 Carboxylic acids.pdf' -> 'carboxylic acids'."""
    stem = Path(name).stem
    m = re.match(r"^\d+(?:\.\d+)?\s+(.+)$", stem)
    if m:
        return m.group(1).strip().lower()
    low = stem.lower()
    for slug in TOPIC_SLUGS:
        slug_words = slug.replace("-", " ")
        if slug_words in low or slug.replace("-", "") in low.replace(" ", ""):
            return slug_words
    return None


def topics_from_pdfs(pdf_paths: list[Path]) -> list[str]:
    """Build sidebar topic list from indexed PDF filenames + PMT slugs."""
    found: set[str] = set()
    for path in pdf_paths:
        from_name = _topic_from_filename(path.name)
        if from_name:
            found.add(from_name)
        parts = [p.lower() for p in path.parts]
        if "topical" in parts:
            idx = parts.index("topical")
            if idx + 1 < len(parts):
                found.add(parts[idx + 1].replace("-", " "))
    labels = []
    for slug in TOPIC_SLUGS:
        words = slug.replace("-", " ")
        if any(words in f or slug in f.replace(" ", "-") for f in found):
            labels.append(TOPIC_LABELS[slug])
    for f in sorted(found):
        if not any(f in lbl.lower() for lbl in labels):
            labels.append(f.title())
    return [_ALL_TOPICS] + sorted(set(labels), key=str.lower)


def doc_matches_topic(metadata: dict, topic_key: str | None) -> bool:
    if not topic_key:
        return True
    key = topic_key.lower().replace("-", " ")
    source = str(metadata.get("source_file", "")).lower()
    topic = str(metadata.get("topic", "")).lower().replace("-", " ")
    slug = topic_key.lower()
    return (
        key in source
        or key in topic
        or slug in source.replace(" ", "-")
        or slug in topic.replace(" ", "-")
        or key.replace(" ", "") in source.replace(" ", "")
    )
