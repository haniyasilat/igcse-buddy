"""Lightweight syllabus topic warnings for inline answers."""

from __future__ import annotations

import re

# Topics commonly queried that moved or were trimmed between 2023-2025 and 2026-2028.
# Extend as syllabus audits find more; full check still uses syllabus_check mode.
_LEGACY_ONLY_HINTS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"\b(contact\s+process|contact\s+processes)\b", re.I),
        "The Contact process may not be examined the same way on the 2026–2028 syllabus — verify in Syllabus check mode.",
    ),
    (
        re.compile(r"\b(fractional\s+distillation\s+of\s+air)\b", re.I),
        "Air separation / fractional distillation of air — confirm current syllabus coverage (2026–2028).",
    ),
]


def inline_syllabus_warning(question: str) -> str | None:
    """Return a short warning line if the question hits a known syllabus-change topic."""
    for pattern, message in _LEGACY_ONLY_HINTS:
        if pattern.search(question):
            return message
    return None
