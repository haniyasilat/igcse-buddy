"""Practice and mark-your-answer input parsing."""

from __future__ import annotations

import re

_MARK_SCHEME_RE = re.compile(r"(?im)^\s*mark\s*scheme\s*:?\s*$")
_MY_ANSWER_RE = re.compile(
    r"(?im)^\s*(?:my\s+answer|student\s+answer|your\s+answer)\s*:?\s*$"
)
_QUESTION_RE = re.compile(r"(?im)^\s*question\s*:?\s*$")
_PAST_PAPER_Q_RE = re.compile(
    r"(?i)(?:give|show|get|find|practice|some|past)\s+(?:me\s+)?(?:\d+\s+)?(?:past\s+paper\s+)?(?:exam\s+)?questions?"
)
_PAST_PAPER_MS_FOLLOWUP_RE = re.compile(
    r"(?i)(?:^\s*ms\s*$|\bits\s+ms\b|\bmark(?:ing|hing)?\s*schemes?\b|\bmark(?:ing|hing)?\s*scheme\s+for\s+(?:these|them|that|those)\b|\banswers?\s+for\s+(?:these|them|that|those)\b|\bgive\s+me\s+the\s+ms\b|\bms\s+for\s+(?:these|them|that|those)\b)"
)
_ORIGINAL_Q_RE = re.compile(
    r"(?i)(?:make\s+(?:your|up)\s+own|write\s+(?:your\s+own|new)|original\s+questions|create\s+(?:your\s+own|new)\s+questions)"
)
_WANTS_MS_RE = re.compile(
    r"(?i)(?:^\s*ms\s*$|\bms\b|mark(?:ing|hing)?\s*schemes?|with\s+(?:the\s+)?answers?|and\s+answers?|with\s+ms|include\s+answers?|solutions?)"
)
_EXCLUDES_MCQ_PATTERNS = [
    re.compile(r"(?i)\bno\s+mcqs?\b"),
    re.compile(r"(?i)\bdo\s+not\s+(?:give|include|show)\s+mcqs?\b"),
    re.compile(r"(?i)\bnot\s+multiple\s+choice\b"),
    re.compile(r"(?i)\bwithout\s+multiple\s+choice\b"),
    re.compile(r"(?i)\bavoid\s+mcqs?\b"),
    re.compile(r"(?i)\bwritten\s+questions?\s+only\b"),
    re.compile(r"(?i)\bstructured\s+questions?\s+only\b"),
    re.compile(r"(?i)\blong\s+answer\s+only\b"),
]
_MCQ_DIRECTIVE_STRIP_PATTERNS = [
    re.compile(r"(?i)\bno\s+mcqs?\b[,.]?\s*"),
    re.compile(r"(?i)\bdo\s+not\s+(?:give|include|show)\s+mcqs?\b[,.]?\s*"),
    re.compile(r"(?i)\bnot\s+multiple\s+choice\b[,.]?\s*"),
    re.compile(r"(?i)\bwithout\s+multiple\s+choice\b[,.]?\s*"),
    re.compile(r"(?i)\bavoid\s+mcqs?\b[,.]?\s*"),
    re.compile(r"(?i)\bwritten\s+questions?\s+only\b[,.]?\s*"),
    re.compile(r"(?i)\bstructured\s+questions?\s+only\b[,.]?\s*"),
    re.compile(r"(?i)\blong\s+answer\s+only\b[,.]?\s*"),
]
_DIAGRAM_RE = re.compile(
    r"(?i)(?:\bdiagram\b|\bdraw\b|\bsketch\b|\bshow\s+(?:me\s+)?(?:a\s+)?diagram\b|\bwith\s+(?:a\s+)?diagram\b)"
)


def has_mark_scheme(text: str) -> bool:
    return bool(_MARK_SCHEME_RE.search(text or ""))


def is_mark_your_answer_input(text: str) -> bool:
    return bool(_MY_ANSWER_RE.search(text or ""))


def is_topical_request(text: str) -> bool:
    """Alias for past-paper question requests."""
    return is_past_paper_question_request(text)


def is_past_paper_question_request(text: str) -> bool:
    if allows_original_questions(text):
        return False
    text = text or ""
    return bool(_PAST_PAPER_Q_RE.search(text) or _PAST_PAPER_MS_FOLLOWUP_RE.search(text))


def allows_original_questions(text: str) -> bool:
    return bool(_ORIGINAL_Q_RE.search(text or ""))


def wants_mark_schemes(text: str) -> bool:
    return bool(_WANTS_MS_RE.search(text or ""))


def wants_only_mark_schemes(text: str) -> bool:
    """True when student asks only for mark schemes/answers as a follow-up."""
    text = (text or "").strip()
    return bool(_PAST_PAPER_MS_FOLLOWUP_RE.search(text)) and not bool(
        _PAST_PAPER_Q_RE.search(text)
    )


def excludes_mcq(text: str) -> bool:
    """True when the student asked to avoid multiple-choice questions."""
    return any(p.search(text or "") for p in _EXCLUDES_MCQ_PATTERNS)


def retrieval_query_text(text: str) -> str:
    """Strip MCQ-directive phrases so retrieval does not bias toward MCQ chunks."""
    result = text or ""
    for pattern in _MCQ_DIRECTIVE_STRIP_PATTERNS:
        result = pattern.sub("", result)
    result = re.sub(r"\s{2,}", " ", result)
    result = re.sub(r"[,;:\-–—]+\s*$", "", result.strip())
    return result.strip()


def wants_diagram(text: str) -> bool:
    """True when student explicitly asks for a diagram/drawing."""
    return bool(_DIAGRAM_RE.search(text or ""))


def parse_practice_input(text: str) -> tuple[str, str | None]:
    """
    Split pasted content into question body and optional mark scheme.
    Returns (question_text, mark_scheme_or_none).
    """
    text = (text or "").strip()
    match = _MARK_SCHEME_RE.search(text)
    if not match:
        return text, None
    question = text[: match.start()].strip()
    mark_scheme = text[match.end() :].strip()
    return question or text, mark_scheme or None


def parse_mark_input(text: str) -> tuple[str, str, str | None]:
    """
    Parse mark-your-answer paste:
      Question: ...
      My answer: ...
      Mark scheme: ... (optional)
    """
    text = (text or "").strip()
    q_match = _QUESTION_RE.search(text)
    a_match = _MY_ANSWER_RE.search(text)
    ms_match = _MARK_SCHEME_RE.search(text)

    if not a_match:
        return text, "", None

    question = ""
    if q_match and q_match.start() < a_match.start():
        question = text[q_match.end() : a_match.start()].strip()
    else:
        question = text[: a_match.start()].strip()

    answer_end = ms_match.start() if ms_match and ms_match.start() > a_match.start() else len(text)
    student_answer = text[a_match.end() : answer_end].strip()
    mark_scheme = text[ms_match.end() :].strip() if ms_match else None

    return question, student_answer, mark_scheme
