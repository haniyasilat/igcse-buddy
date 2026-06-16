"""Format chemical formulae with Unicode subscripts/superscripts for display."""

from __future__ import annotations

import re

_SUB = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")
_SUP = str.maketrans("0123456789+-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻")

_ELEMENT_DIGIT_RE = re.compile(r"([A-Z][a-z]?)(\d+)")
_ION_CHARGE_RE = re.compile(r"([A-Z][a-z]?)(\d+)([+-])")
_GENERAL_FORMULA_RE = re.compile(r"\b([CHNOSP])(\d+)([nN])")
_ALKENE_GENERAL_RE = re.compile(r"\bCnH2n\b", re.I)
_ALKANE_GENERAL_RE = re.compile(r"\bCnH2n\+2\b", re.I)


def _subscript_digits(text: str) -> str:
    return text.translate(_SUB)


def _superscript_charge(digits: str, sign: str) -> str:
    return digits.translate(_SUP) + sign.translate(_SUP)


def format_chemical_text(text: str) -> str:
    """
    Convert plain formulae (C2H4) to Unicode subscripts (C₂H₄) for chat display.
    Skips the Sources section and mark-style lines like '3-mark'.
    """
    if not text:
        return text

    lines = text.splitlines()
    out_lines: list[str] = []
    in_sources = False

    for line in lines:
        stripped = line.strip().lower()
        if stripped.startswith("**sources") or stripped == "sources:":
            in_sources = True
        if in_sources:
            out_lines.append(line)
            continue

        if re.search(r"\b\d-mark\b", line, re.I):
            out_lines.append(line)
            continue

        formatted = line
        formatted = _ALKANE_GENERAL_RE.sub("CₙH₂ₙ₊₂", formatted)
        formatted = _ALKENE_GENERAL_RE.sub("CₙH₂ₙ", formatted)
        formatted = _ION_CHARGE_RE.sub(
            lambda m: m.group(1) + _superscript_charge(m.group(2), m.group(3)),
            formatted,
        )
        formatted = _ELEMENT_DIGIT_RE.sub(
            lambda m: m.group(1) + _subscript_digits(m.group(2)),
            formatted,
        )
        formatted = _GENERAL_FORMULA_RE.sub(
            lambda m: m.group(1) + _subscript_digits(m.group(2)) + m.group(3),
            formatted,
        )
        out_lines.append(formatted)

    return "\n".join(out_lines)


def strip_inline_sources(text: str) -> str:
    """Remove a trailing **Sources** section (shown separately in the UI)."""
    if not text:
        return text
    lines = text.splitlines()
    for i, line in enumerate(lines):
        stripped = line.strip().lower()
        if stripped.startswith("**sources") or stripped in ("sources:", "**sources:**"):
            return "\n".join(lines[:i]).rstrip()
    return text


def strip_latex_markup(text: str) -> str:
    """Remove LaTeX/math markup and common escape sequences."""
    if not text:
        return text
    replacements = {
        r"\rightarrow": "→",
        r"\leftarrow": "←",
        r"\to": "→",
        r"\times": "×",
        r"\pm": "±",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    text = re.sub(r"\\text\{([^}]*)\}", r"\1", text)
    text = re.sub(
        r"\^\{(\d+)([+-])\}",
        lambda m: _superscript_charge(m.group(1), m.group(2)),
        text,
    )
    text = re.sub(r"\^\{([^}]+)\}", r"\1", text)
    text = re.sub(r"\^(\d+)", lambda m: m.group(1).translate(_SUP), text)
    text = re.sub(r"\$([^$]+)\$", r"\1", text)
    text = text.replace("$", "")
    text = re.sub(r"\\[a-zA-Z]+\{([^}]*)\}", r"\1", text)
    text = re.sub(r"\\[a-zA-Z]+", "", text)
    text = text.replace("{", "").replace("}", "")
    return text.replace("\\", "")


def strip_markdown_emphasis(text: str) -> str:
    """Remove markdown emphasis and asterisk bullets from chat display."""
    if not text:
        return text
    text = re.sub(r"(?m)^\s*[\*•]\s+", "- ", text)
    for _ in range(5):
        text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
        text = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"\1", text)
        text = re.sub(r"_([^_\n]+)_", r"\1", text)
    return text.replace("**", "").replace("*", "")


def clean_display_text(text: str) -> str:
    """Strip markdown, LaTeX, and heavy formatting from chat display."""
    if not text:
        return text
    lines: list[str] = []
    for line in text.splitlines():
        if re.match(r"^\s*[-*_]{3,}\s*$", line):
            continue
        lines.append(re.sub(r"^#{1,6}\s+", "", line))
    cleaned = strip_latex_markup("\n".join(lines))
    cleaned = strip_markdown_emphasis(cleaned)
    return re.sub(r"\n{3,}", "\n\n", cleaned).strip()


def format_answer_display(text: str) -> str:
    """Full pipeline for student-facing answer text."""
    if not text:
        return text
    return clean_display_text(format_chemical_text(strip_inline_sources(text)))
