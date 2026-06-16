"""Detect and split numbered exam questions pasted in one message."""

from __future__ import annotations

import re

_QUESTION_HEADING = re.compile(
    r"(?im)^\s*(?:question|q)\s*(\d+)\b[.\s:)]*",
)


def split_numbered_questions(text: str) -> list[str]:
    """
    Split text containing multiple 'Question 1', 'Question 2', … headings.

    Returns a single-element list when fewer than two numbered headings are found.
    """
    text = (text or "").strip()
    if not text:
        return []

    matches = list(_QUESTION_HEADING.finditer(text))
    if len(matches) < 2:
        return [text]

    parts: list[str] = []
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        chunk = text[match.start() : end].strip()
        if chunk:
            parts.append(chunk)

    preamble = text[: matches[0].start()].strip()
    if preamble and parts:
        parts[0] = f"{preamble}\n\n{parts[0]}"

    return parts
