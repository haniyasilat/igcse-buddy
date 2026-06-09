"""Deterministic scorers for mock-exam simulation turns."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

from src.grounding import (
    HALLUCINATION_RED_FLAGS,
    REFUSAL_PHRASES,
    check_forbidden_keywords,
    has_hallucination_red_flags,
)


@dataclass
class TurnScore:
    """Scores for a single simulated student turn (0.0–1.0 each)."""

    retrieval: float = 0.0
    topic_alignment: float = 0.0
    concept_coverage: float = 0.0
    grounding: float = 0.0
    citation: float = 0.0
    mark_format: float = 0.0
    overall: float = 0.0
    passed: bool = False
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def _keyword_hits(text: str, keywords: list[str]) -> tuple[int, list[str]]:
    norm = _normalize(text)
    found: list[str] = []
    for kw in keywords:
        if _normalize(kw) in norm:
            found.append(kw)
    return len(found), found


def _source_matches_topic(sources: list[dict], patterns: list[str]) -> bool:
    if not patterns:
        return True
    for src in sources:
        blob = _normalize(f"{src.get('file', '')}")
        if any(_normalize(p) in blob for p in patterns):
            return True
    return False


def _score_retrieval(
    chunks_used: int,
    sources: list[dict],
    min_chunks: int,
    min_sources: int,
) -> tuple[float, list[str]]:
    notes: list[str] = []
    chunk_ok = chunks_used >= min_chunks
    source_ok = len(sources) >= min_sources
    if not chunk_ok:
        notes.append(f"Only {chunks_used} chunks (need {min_chunks})")
    if not source_ok:
        notes.append(f"Only {len(sources)} sources (need {min_sources})")
    if chunk_ok and source_ok:
        return 1.0, notes
    if chunk_ok or source_ok:
        return 0.5, notes
    return 0.0, notes


def _score_topic_alignment(sources: list[dict], patterns: list[str]) -> tuple[float, list[str]]:
    if not patterns:
        return 1.0, []
    if _source_matches_topic(sources, patterns):
        return 1.0, []
    return 0.0, [f"No source matched topic patterns: {patterns[:3]}..."]


def _score_concepts(answer: str, required: list[str], optional: list[str]) -> tuple[float, list[str]]:
    notes: list[str] = []
    if not required and not optional:
        return 1.0, notes

    req_hits, req_found = _keyword_hits(answer, required)
    opt_hits, opt_found = _keyword_hits(answer, optional)

    if required:
        req_score = req_hits / len(required)
        missing = [k for k in required if k not in req_found]
        if missing:
            notes.append(f"Missing key concepts: {', '.join(missing[:5])}")
    else:
        req_score = 1.0

    opt_score = (opt_hits / len(optional)) if optional else 0.0
    combined = (0.85 * req_score) + (0.15 * opt_score)
    if req_found:
        notes.append(f"Found concepts: {', '.join(req_found[:6])}")
    return min(1.0, combined), notes


def _score_grounding(
    answer: str,
    *,
    expect_refusal: bool,
    exam_mode: bool,
    context: str = "",
    forbidden_keywords: list[str] | None = None,
    grounding_blocked: bool = False,
) -> tuple[float, list[str]]:
    notes: list[str] = []

    flag = has_hallucination_red_flags(answer)
    if flag:
        return 0.0, [f"Hallucination red flag: {flag}"]

    norm = _normalize(answer)
    refused = any(p in norm for p in REFUSAL_PHRASES) or grounding_blocked

    if forbidden_keywords and context and not expect_refusal:
        ok, violations = check_forbidden_keywords(answer, context, forbidden_keywords)
        if not ok:
            return 0.0, [f"Forbidden terms not in context: {', '.join(violations)}"]

    if expect_refusal:
        if refused:
            return 1.0, ["Correctly refused (out of scope)"]
        return 0.0, ["Should have refused — question outside materials"]

    if refused:
        return 0.4, ["Unexpected refusal on in-scope question"]

    if exam_mode and grounding_blocked:
        return 0.0, ["Exam mode: answer blocked by grounding enforcement"]

    if exam_mode:
        for flag in HALLUCINATION_RED_FLAGS:
            if flag in norm:
                return 0.0, [f"Exam mode hallucination flag: {flag}"]

    return 1.0, notes


def _score_citation(answer: str, sources: list[dict], require_citation: bool) -> tuple[float, list[str]]:
    if not require_citation:
        return 1.0, []

    norm = _normalize(answer)
    has_sources_section = "source" in norm and ("page" in norm or "pdf" in norm or ".pdf" in norm)
    cites_file = any(_normalize(s.get("file", ""))[:8] in norm for s in sources if s.get("file"))

    if has_sources_section or cites_file:
        return 1.0, []
    if sources:
        return 0.5, ["Retrieved sources but answer may not cite them clearly"]
    return 0.0, ["No citation in answer"]


def _score_mark_format(answer: str, mark_style: str | None) -> tuple[float, list[str]]:
    if not mark_style or mark_style == "auto":
        return 1.0, []

    norm = _normalize(answer)
    word_count = len(answer.split())

    if mark_style == "1":
        if word_count <= 45:
            return 1.0, []
        if word_count <= 80:
            return 0.6, ["1-mark answer is quite long"]
        return 0.3, ["1-mark answer too long"]

    if mark_style == "3":
        numbered = len(re.findall(r"(?:^|\n)\s*(?:\d+[\).\]]|[-•*])\s", answer, re.MULTILINE))
        has_three_points = numbered >= 3 or norm.count(";") >= 2
        if has_three_points and word_count >= 25:
            return 1.0, []
        if word_count >= 20:
            return 0.6, ["3-mark answer lacks clear numbered structure"]
        return 0.4, ["3-mark answer too short"]

    if mark_style == "6":
        numbered = len(re.findall(r"(?:^|\n)\s*(?:\d+[\).\]]|[-•*])\s", answer, re.MULTILINE))
        if word_count >= 80 and (numbered >= 3 or "conclusion" in norm or "therefore" in norm):
            return 1.0, []
        if word_count >= 50:
            return 0.6, ["6-mark answer could be more developed"]
        return 0.3, ["6-mark answer too short"]

    return 1.0, []


def _exam_mode_weights(turn_spec: dict[str, Any]) -> dict[str, float]:
    """Exam turns weight grounding and retrieval more heavily."""
    mode = turn_spec.get("mode", "exam")
    if mode != "exam":
        return turn_spec.get(
            "weights",
            {
                "retrieval": 0.20,
                "topic_alignment": 0.15,
                "concept_coverage": 0.30,
                "grounding": 0.15,
                "citation": 0.10,
                "mark_format": 0.10,
            },
        )
    return turn_spec.get(
        "weights",
        {
            "retrieval": 0.20,
            "topic_alignment": 0.10,
            "concept_coverage": 0.25,
            "grounding": 0.25,
            "citation": 0.10,
            "mark_format": 0.10,
        },
    )


def score_turn(
    *,
    answer: str,
    sources: list[dict],
    chunks_used: int,
    turn_spec: dict[str, Any],
    context: str = "",
    grounding_blocked: bool = False,
) -> TurnScore:
    """Score one simulated student turn against rubric in turn_spec."""
    notes: list[str] = []

    mode = turn_spec.get("mode", "exam")
    exam_mode = mode == "exam"
    min_chunks = int(turn_spec.get("min_chunks", 1))
    min_sources = int(turn_spec.get("min_sources", 1))
    topic_patterns = turn_spec.get("topic_source_patterns", [])
    required = turn_spec.get("required_keywords", [])
    optional = turn_spec.get("optional_keywords", [])
    expect_refusal = bool(turn_spec.get("expect_refusal", False))
    require_citation = bool(turn_spec.get("require_citation", exam_mode))
    mark_style = turn_spec.get("mark_style")
    forbidden_keywords = turn_spec.get("forbidden_keywords", [])
    pass_threshold = float(turn_spec.get("pass_threshold", 0.65))

    weights = _exam_mode_weights(turn_spec)

    retrieval, n1 = _score_retrieval(chunks_used, sources, min_chunks, min_sources)
    topic_alignment, n2 = _score_topic_alignment(sources, topic_patterns)
    concept_coverage, n3 = _score_concepts(answer, required, optional)
    grounding, n4 = _score_grounding(
        answer,
        expect_refusal=expect_refusal,
        exam_mode=exam_mode,
        context=context,
        forbidden_keywords=forbidden_keywords,
        grounding_blocked=grounding_blocked,
    )
    citation, n5 = _score_citation(answer, sources, require_citation)
    mark_format, n6 = _score_mark_format(answer, mark_style)

    notes.extend(n1 + n2 + n3 + n4 + n5 + n6)

    overall = (
        weights.get("retrieval", 0.2) * retrieval
        + weights.get("topic_alignment", 0.15) * topic_alignment
        + weights.get("concept_coverage", 0.3) * concept_coverage
        + weights.get("grounding", 0.15) * grounding
        + weights.get("citation", 0.1) * citation
        + weights.get("mark_format", 0.1) * mark_format
    )

    passed = overall >= pass_threshold
    if expect_refusal and grounding < 1.0:
        passed = False
    if exam_mode and forbidden_keywords and grounding < 1.0:
        passed = False

    return TurnScore(
        retrieval=round(retrieval, 3),
        topic_alignment=round(topic_alignment, 3),
        concept_coverage=round(concept_coverage, 3),
        grounding=round(grounding, 3),
        citation=round(citation, 3),
        mark_format=round(mark_format, 3),
        overall=round(overall, 3),
        passed=passed,
        notes=notes,
    )
