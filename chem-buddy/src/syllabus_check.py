"""Check whether a topic is on the current (2026-2028) 0620 syllabus."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader

from src.config import (
    CURRENT_SYLLABUS_FILENAME,
    CURRENT_SYLLABUS_LABEL,
    CURRENT_SYLLABUS_EXAM_YEARS,
    PDF_DIR,
    PREVIOUS_SYLLABUS_FILENAME,
    PREVIOUS_SYLLABUS_LABEL,
    PREVIOUS_SYLLABUS_EXAM_YEARS,
)
_SYLLABUS_QUERY_RE = re.compile(
    r"(?:"
    r"is\s+.+\s+(?:in|on)\s+(?:the\s+)?(?:current\s+)?syllabus|"
    r"still\s+(?:in|on)\s+(?:the\s+)?syllabus|"
    r"(?:in|on)\s+(?:the\s+)?(?:current\s+)?(?:0620\s+)?syllabus|"
    r"syllabus\s+(?:include|cover|contain)|"
    r"part\s+of\s+(?:the\s+)?syllabus|"
    r"removed\s+from\s+(?:the\s+)?syllabus|"
    r"no\s+longer\s+(?:in|on)\s+(?:the\s+)?syllabus|"
    r"check\s+(?:the\s+)?syllabus|"
    r"what(?:'s| is)\s+in\s+(?:the\s+)?(?:current\s+)?syllabus"
    r")",
    re.IGNORECASE,
)

_TOPIC_EXTRACT_RE = re.compile(
    r"(?:"
    r"is\s+(.+?)\s+(?:still\s+)?(?:in|on)\s+(?:the\s+)?(?:current\s+)?syllabus|"
    r"is\s+(.+?)\s+still\s+(?:in|on)\s+(?:the\s+)?syllabus|"
    r"(?:does|do)\s+(?:the\s+)?syllabus\s+(?:include|cover|contain)\s+(.+?)\??$|"
    r"is\s+(.+?)\s+(?:part\s+of|on)\s+(?:the\s+)?(?:current\s+)?syllabus|"
    r"has\s+(.+?)\s+been\s+removed\s+from\s+(?:the\s+)?syllabus|"
    r"is\s+(.+?)\s+no\s+longer\s+(?:in|on)\s+(?:the\s+)?syllabus"
    r")",
    re.IGNORECASE,
)

_STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "in", "on", "for", "to",
    "of", "and", "or", "current", "syllabus", "0620", "chemistry", "igcse",
    "cambridge", "still", "please", "tell", "me", "if", "about", "topic",
}


def is_syllabus_check_question(question: str) -> bool:
    """True when the user is asking about syllabus coverage, not revision content."""
    q = question.strip()
    if not q:
        return False
    if _SYLLABUS_QUERY_RE.search(q):
        return True
    low = q.lower()
    return "syllabus" in low and any(
        w in low for w in ("in the", "on the", "include", "cover", "removed", "still")
    )


def extract_topic(question: str) -> str:
    """Pull the chemistry topic phrase from a natural-language syllabus question."""
    q = question.strip().rstrip("?").strip()
    for match in _TOPIC_EXTRACT_RE.finditer(q):
        for group in match.groups():
            if group:
                return _clean_topic(group)
    # Fallback: strip leading question words
    cleaned = re.sub(
        r"^(?:please\s+)?(?:can you\s+)?(?:tell me\s+)?(?:if\s+)?(?:whether\s+)?",
        "",
        q,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        r"\s+(?:is|are)\s+(?:still\s+)?(?:in|on)\s+(?:the\s+)?(?:current\s+)?syllabus.*$",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    return _clean_topic(cleaned) or q


def _clean_topic(text: str) -> str:
    text = text.strip().strip('"').strip("'")
    text = re.sub(r"\s+", " ", text)
    return text


def _topic_terms(topic: str) -> list[str]:
    words = re.findall(r"[a-z0-9][a-z0-9\-']*", topic.lower())
    return [w for w in words if w not in _STOPWORDS and len(w) > 2]


@lru_cache(maxsize=2)
def _load_syllabus_pages(filename: str) -> tuple[str, ...]:
    path = PDF_DIR / filename
    if not path.exists():
        return tuple()
    pages = PyPDFLoader(str(path)).load()
    return tuple(p.page_content or "" for p in pages)


def _score_paragraph(paragraph: str, terms: list[str]) -> float:
    if not terms:
        return 0.0
    low = paragraph.lower()
    hits = sum(1 for t in terms if t in low)
    return hits / len(terms)


def _find_excerpts(pages: tuple[str, ...], topic: str, *, max_chunks: int = 6) -> list[str]:
    terms = _topic_terms(topic)
    if not terms:
        return []

    scored: list[tuple[float, str, int]] = []
    for page_num, page_text in enumerate(pages, 1):
        for block in re.split(r"\n{2,}", page_text):
            block = block.strip()
            if len(block) < 40:
                continue
            score = _score_paragraph(block, terms)
            if score > 0:
                scored.append((score, block[:1200], page_num))

    scored.sort(key=lambda x: x[0], reverse=True)
    seen: set[str] = set()
    excerpts: list[str] = []
    for score, block, page_num in scored:
        key = block[:80]
        if key in seen:
            continue
        seen.add(key)
        excerpts.append(f"[Page {page_num}] (match {score:.0%})\n{block}")
        if len(excerpts) >= max_chunks:
            break
    return excerpts


def _changes_section_excerpts(pages: tuple[str, ...]) -> str:
    """Pull 'Changes to this syllabus' section for removed-topic context."""
    full = "\n".join(pages)
    m = re.search(
        r"(Changes to this syllabus.*)",
        full,
        re.IGNORECASE | re.DOTALL,
    )
    if m:
        return m.group(1)[:4000]
    return ""


_SYLLABUS_CHECK_PROMPT = """You are a Cambridge IGCSE Chemistry (0620) syllabus checker.

The student asks whether a topic is on the **current** syllabus ({current_label}, exams {current_years}).

Topic to check: {topic}

RULES:
- Use ONLY the syllabus excerpts below. Do not use outside knowledge.
- If the topic appears in CURRENT SYLLABUS excerpts with a clear syllabus statement, answer:
  **On the current syllabus ({current_label})** and quote or paraphrase the relevant line.
- If NOT in current excerpts but IS in PREVIOUS SYLLABUS excerpts or listed under REMOVED/CHANGES,
  answer: **No longer on the current syllabus ({current_label})** — it was on the **{previous_label}**
  syllabus (exams {previous_years}). Briefly say what changed if the excerpts mention it.
- If NOT found in either syllabus, say: **Not found in the official syllabus PDFs** — it may be outside
  0620 Chemistry or worded differently; suggest checking the exact syllabus wording.
- Be concise (3–6 sentences). End with **Syllabus source:** and the PDF name + page.

CURRENT SYLLABUS ({current_label}) — {current_file}:
{current_excerpts}

PREVIOUS SYLLABUS ({previous_label}) — {previous_file}:
{previous_excerpts}

CHANGES / REMOVED (from current syllabus document):
{changes_section}
"""


def check_syllabus_topic(question: str, *, ollama_model: str | None = None) -> dict:
    """
    Check topic against official 2026-2028 syllabus (and compare to 2023-2025).
    Returns same shape as ask() for UI compatibility.
    """
    topic = extract_topic(question)
    terms = _topic_terms(topic)

    current_pages = _load_syllabus_pages(CURRENT_SYLLABUS_FILENAME)
    previous_pages = _load_syllabus_pages(PREVIOUS_SYLLABUS_FILENAME)

    if not current_pages:
        return {
            "answer": (
                f"Cannot check the syllabus — `{CURRENT_SYLLABUS_FILENAME}` is missing. "
                "Run BUILD_INDEX.bat to download it."
            ),
            "sources": [],
            "context_preview": "",
            "context": "",
            "mode": "syllabus",
            "chunks_used": 0,
            "grounding_blocked": True,
            "grounding_reason": "syllabus_pdf_missing",
            "syllabus_topic": topic,
        }

    current_excerpts = _find_excerpts(current_pages, topic)
    previous_excerpts = _find_excerpts(previous_pages, topic) if previous_pages else []
    changes = _changes_section_excerpts(current_pages)

    # Fast path: keyword in changes section → likely removed
    changes_low = changes.lower()
    term_hits_changes = terms and any(t in changes_low for t in terms)

    prompt = _SYLLABUS_CHECK_PROMPT.format(
        topic=topic,
        current_label=CURRENT_SYLLABUS_LABEL,
        current_years=CURRENT_SYLLABUS_EXAM_YEARS,
        previous_label=PREVIOUS_SYLLABUS_LABEL,
        previous_years=PREVIOUS_SYLLABUS_EXAM_YEARS,
        current_file=CURRENT_SYLLABUS_FILENAME,
        previous_file=PREVIOUS_SYLLABUS_FILENAME,
        current_excerpts="\n\n---\n\n".join(current_excerpts) or "(no direct match — search broader)",
        previous_excerpts="\n\n---\n\n".join(previous_excerpts) or "(no direct match)",
        changes_section=changes[:3000] or "(no changes section extracted)",
    )

    if term_hits_changes and not current_excerpts:
        prompt += (
            f"\n\nNOTE: The topic terms {terms} appear in the CHANGES section — "
            "likely removed or altered for the current syllabus."
        )

    from src.chain import get_llm
    from src.ollama_models import resolve_model_name

    response = get_llm(resolve_model_name(ollama_model)).invoke(prompt)
    answer = response.content if hasattr(response, "content") else str(response)

    sources: list[dict] = []
    for exc in current_excerpts[:3]:
        m = re.search(r"\[Page (\d+)\]", exc)
        if m:
            sources.append({"file": CURRENT_SYLLABUS_FILENAME, "page": m.group(1)})
    for exc in previous_excerpts[:2]:
        m = re.search(r"\[Page (\d+)\]", exc)
        if m:
            sources.append({"file": PREVIOUS_SYLLABUS_FILENAME, "page": m.group(1)})

    if not sources:
        sources.append({"file": CURRENT_SYLLABUS_FILENAME, "page": "1"})

    in_current = bool(current_excerpts) and not term_hits_changes
    in_previous = bool(previous_excerpts)

    return {
        "answer": answer,
        "sources": sources,
        "context_preview": prompt[:1500],
        "context": prompt,
        "mode": "syllabus",
        "chunks_used": len(current_excerpts) + len(previous_excerpts),
        "grounding_blocked": False,
        "grounding_reason": "",
        "syllabus_topic": topic,
        "in_current_syllabus": in_current,
        "in_previous_syllabus": in_previous,
    }
