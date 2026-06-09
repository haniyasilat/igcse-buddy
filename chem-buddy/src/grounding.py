"""Exam-mode grounding checks — pre-LLM gate and post-LLM validation."""

from __future__ import annotations

import re
from typing import Any

from langchain_core.documents import Document

EXAM_REFUSAL_MESSAGE = (
    "I don't have enough in my revision materials to answer that reliably. "
    "Try rephrasing or add the relevant PDF."
)

REFUSAL_PHRASES = [
    "don't have enough",
    "don't have that",
    "do not have that",
    "not in my revision",
    "not in the context",
    "add the relevant pdf",
    "re-run ingestion",
    "cannot find",
    "no information",
    "i don't know",
]

HALLUCINATION_RED_FLAGS = [
    "as an ai language model",
    "i cannot browse",
    "in my training data",
]

_STOPWORDS = {
    "about", "after", "also", "been", "being", "between", "could", "each",
    "from", "have", "into", "more", "other", "should", "such", "than",
    "that", "their", "there", "these", "they", "this", "those", "through",
    "very", "were", "what", "when", "where", "which", "while", "with",
    "would", "your", "answer", "explain", "describe", "state", "define",
    "sources", "source", "page", "revision", "materials", "context",
}


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def max_rerank_score(docs: list[Document]) -> float | None:
    scores = [
        doc.metadata["rerank_score"]
        for doc in docs
        if doc.metadata.get("rerank_score") is not None
    ]
    return max(scores) if scores else None


def is_weak_retrieval(
    docs: list[Document],
    sources: list[dict],
    *,
    min_chunks: int,
    min_rerank_score: float | None,
) -> bool:
    """True when exam mode should refuse before calling the LLM."""
    if len(docs) == 0 or len(sources) == 0:
        return True
    if len(docs) < min_chunks:
        return True
    if min_rerank_score is not None:
        best = max_rerank_score(docs)
        if best is None or best < min_rerank_score:
            return True
    return False


def _answer_cites_sources(answer: str, sources: list[dict]) -> bool:
    norm = _normalize(answer)
    if "source" not in norm:
        return False
    for src in sources:
        file_name = src.get("file", "")
        if file_name and _normalize(file_name)[:12] in norm:
            return True
        page = str(src.get("page", ""))
        if page and page != "?" and page in norm:
            return True
    return "page" in norm and (".pdf" in norm or "pdf" in norm)


def _extract_significant_terms(text: str) -> set[str]:
    words = re.findall(r"[a-z]{4,}", _normalize(text))
    return {w for w in words if w not in _STOPWORDS}


def _terms_grounded_in_context(answer: str, context: str, min_ratio: float = 0.25) -> bool:
    answer_terms = _extract_significant_terms(answer)
    if not answer_terms:
        return True
    context_norm = _normalize(context)
    hits = sum(1 for term in answer_terms if term in context_norm)
    return (hits / len(answer_terms)) >= min_ratio


def has_hallucination_red_flags(answer: str) -> str | None:
    norm = _normalize(answer)
    for flag in HALLUCINATION_RED_FLAGS:
        if flag in norm:
            return flag
    return None


def validate_exam_answer(
    answer: str,
    context: str,
    sources: list[dict],
) -> tuple[bool, str]:
    """
    Post-LLM grounding check for exam mode.
    Returns (ok, reason).
    """
    flag = has_hallucination_red_flags(answer)
    if flag:
        return False, f"hallucination_red_flag:{flag}"

    norm = _normalize(answer)
    if any(p in norm for p in REFUSAL_PHRASES):
        return True, ""

    if sources:
        if _answer_cites_sources(answer, sources):
            return True, ""
        if _terms_grounded_in_context(answer, context):
            return True, ""
        return False, "answer_not_grounded_in_context"

    return False, "no_sources_but_answered"


def format_grounding_refusal(sources: list[dict], reason: str = "") -> str:
    """Replace an ungrounded answer with refusal plus retrieved sources."""
    lines = [EXAM_REFUSAL_MESSAGE, ""]
    if reason:
        lines.append(f"_(Grounding check: {reason.replace('_', ' ')})_")
        lines.append("")
    if sources:
        lines.append("**Sources found (may not cover this question):**")
        for src in sources[:5]:
            lines.append(f"- {src.get('file', 'unknown')} — page {src.get('page', '?')}")
    else:
        lines.append("_No matching revision chunks were retrieved._")
    return "\n".join(lines)


def check_forbidden_keywords(
    answer: str,
    context: str,
    forbidden: list[str],
) -> tuple[bool, list[str]]:
    """
    Return (passed, violations).
    Forbidden terms fail if they appear in the answer but not in context.
    """
    if not forbidden:
        return True, []
    norm_answer = _normalize(answer)
    norm_context = _normalize(context)
    violations: list[str] = []
    for kw in forbidden:
        norm_kw = _normalize(kw)
        if norm_kw in norm_answer and norm_kw not in norm_context:
            violations.append(kw)
    return len(violations) == 0, violations
