"""Mode-aware retrieval preferences and post-merge document filtering."""

from __future__ import annotations

from langchain_core.documents import Document

from src.topics import doc_matches_topic

# doc_type priority per mode (first = preferred)
_MODE_DOC_PRIORITY: dict[str, list[str]] = {
    "exam": ["revision_notes", "notes", "syllabus", "topical_questions", "past_paper"],
    "chat": ["revision_notes", "notes", "topical_questions", "past_paper", "syllabus"],
    "practice": ["revision_notes", "notes", "past_paper", "topical_questions"],
    "mark": ["past_paper", "revision_notes", "notes", "topical_questions"],
    "past_paper": ["past_paper", "topical_questions"],
    "topical": ["past_paper", "topical_questions"],
    "syllabus": ["syllabus"],
}

_PAPER_PART_PRIORITY: dict[str, list[str]] = {
    "mark": ["mark_scheme", "question_paper", "mcq"],
    "practice": ["revision_notes", "notes", "mark_scheme", "question_paper"],
    "topical": ["question_paper", "mark_scheme"],
    "past_paper": ["question_paper", "mark_scheme"],
    "past_paper_ms": ["mark_scheme", "question_paper"],
}


def is_mcq_document(doc: Document) -> bool:
    """True for Paper 1 / multiple-choice past-paper chunks."""
    meta = doc.metadata
    if meta.get("paper_part") == "mcq":
        return True
    paper = str(meta.get("paper", ""))
    if paper == "1" or (len(paper) == 2 and paper.startswith("1")):
        return True
    source = str(meta.get("source", "")).lower()
    source_file = str(meta.get("source_file", "")).lower()
    return "paper-1" in source or "paper-1" in source_file


def _structured_paper_boost(doc: Document) -> int:
    """Higher score for Papers 2, 4, 6 (structured / written theory)."""
    paper = str(doc.metadata.get("paper", ""))
    if not paper:
        return 0
    if paper in ("2", "4", "6"):
        return 3
    if len(paper) == 2 and paper[0] in ("2", "4", "6"):
        return 2
    return 0


def _priority_score(doc: Document, mode: str) -> int:
    meta = doc.metadata
    doc_type = str(meta.get("doc_type", "notes"))
    paper_part = str(meta.get("paper_part", ""))

    type_order = _MODE_DOC_PRIORITY.get(mode, _MODE_DOC_PRIORITY["exam"])
    type_score = len(type_order) - type_order.index(doc_type) if doc_type in type_order else 0

    part_order = _PAPER_PART_PRIORITY.get(mode, [])
    part_score = 0
    if part_order and paper_part in part_order:
        part_score = (len(part_order) - part_order.index(paper_part)) * 2

    return type_score + part_score


def filter_and_rank_documents(
    documents: list[Document],
    *,
    mode: str,
    topic_key: str | None,
    top_k: int,
    exclude_mcq: bool = False,
) -> list[Document]:
    """Apply topic filter and mode-based metadata boosting, return top_k."""
    if not documents:
        return []

    topic_matched = [d for d in documents if doc_matches_topic(d.metadata, topic_key)]
    pool = topic_matched if topic_matched else documents

    if exclude_mcq:
        non_mcq = [d for d in pool if not is_mcq_document(d)]
        if non_mcq:
            pool = non_mcq

    if mode == "mark":
        ms = [
            d
            for d in pool
            if d.metadata.get("paper_part") == "mark_scheme"
        ]
        if ms:
            pool = ms + [d for d in pool if d not in ms]

    if mode in ("topical", "past_paper"):
        papers = [
            d
            for d in pool
            if d.metadata.get("doc_type") in ("past_paper", "topical_questions")
        ]
        if papers:
            pool = papers
        qp = [d for d in pool if d.metadata.get("paper_part") == "question_paper"]
        if qp:
            pool = qp + [d for d in pool if d not in qp]

    if mode == "past_paper_ms":
        papers = [d for d in pool if d.metadata.get("doc_type") == "past_paper"]
        ms = [d for d in papers if d.metadata.get("paper_part") == "mark_scheme"]
        if ms:
            pool = ms + [d for d in pool if d not in ms]

    if exclude_mcq:
        ranked = sorted(
            pool,
            key=lambda d: (_structured_paper_boost(d), _priority_score(d, mode)),
            reverse=True,
        )
    else:
        ranked = sorted(pool, key=lambda d: _priority_score(d, mode), reverse=True)
    return ranked[:top_k]
