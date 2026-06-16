"""Lightweight query analysis and optional rewrite before retrieval."""

from __future__ import annotations

import os
import re

from src.config import (
    CHAT_COMPLEX_TOP_K,
    CHAT_FINAL_TOP_K,
    FINAL_TOP_K,
    OLLAMA_BASE_URL,
    SMART_QUERY_MODEL,
)

_COMPLEX_PATTERNS = re.compile(
    r"\b(explain|compare|contrast|why|how does|how do|difference between|"
    r"describe|evaluate|discuss|advantages|disadvantages|relationship between)\b",
    re.I,
)

_TOPIC_HINTS: dict[str, str] = {
    "alkane": "hydrocarbon saturated",
    "alkene": "hydrocarbon unsaturated double bond",
    "ionic": "ions ionic bonding",
    "covalent": "shared electrons molecules",
    "electrolysis": "electrode anode cathode",
    "mole": "moles Avogadro mass",
    "titration": "acid base neutralisation",
    "exothermic": "energy released heat",
    "endothermic": "energy absorbed heat",
    "equilibrium": "reversible reaction Le Chatelier",
    "periodic": "periodic table groups periods",
}


def smart_query_enabled() -> bool:
    return os.getenv("SMART_QUERY", "").strip().lower() in ("1", "true", "yes")


def is_complex_question(query: str) -> bool:
    text = query.strip()
    if not text:
        return False
    if _COMPLEX_PATTERNS.search(text):
        return True
    if re.search(r"\([a-z]\)", text, re.I):
        return True
    if text.count("?") >= 2:
        return True
    sentences = [s for s in re.split(r"[.!?]+\s+", text) if len(s.strip()) > 10]
    if len(sentences) >= 2 and len(text) > 60:
        return True
    return len(text) > 120


def retrieval_top_k(mode: str, query: str) -> int:
    if mode == "chat":
        return CHAT_COMPLEX_TOP_K if is_complex_question(query) else CHAT_FINAL_TOP_K
    return FINAL_TOP_K


def rule_based_query_expand(query: str) -> str:
    """Zero-latency retrieval boost — expand chemistry shorthand."""
    q = query.strip()
    if not q:
        return q
    lower = q.lower()
    extras: list[str] = []
    for term, hint in _TOPIC_HINTS.items():
        if term in lower and hint.split()[0] not in lower:
            extras.append(hint)
    if is_complex_question(q):
        extras.append("IGCSE chemistry Cambridge 0620")
    if extras:
        return f"{q} {' '.join(dict.fromkeys(extras))}"
    return q


def _llm_rewrite_query(query: str) -> str:
    from langchain_core.messages import HumanMessage, SystemMessage
    from langchain_ollama import ChatOllama

    model = os.getenv("SMART_QUERY_MODEL", SMART_QUERY_MODEL)
    llm = ChatOllama(
        model=model,
        base_url=os.getenv("OLLAMA_BASE_URL", OLLAMA_BASE_URL),
        temperature=0,
        num_predict=60,
    )
    prompt = [
        SystemMessage(
            content=(
                "Rewrite this IGCSE Chemistry student question for document search. "
                "Fix typos, keep meaning, add 2-4 key chemistry terms if helpful. "
                "Output ONLY the rewritten query — one line, no quotes."
            )
        ),
        HumanMessage(content=query),
    ]
    response = llm.invoke(prompt)
    text = (response.content or "").strip().strip('"').strip("'")
    return text if text and len(text) < 500 else query


def enhance_retrieval_query(query: str) -> str:
    """Return a retrieval-optimised query (rule-based, optional LLM rewrite)."""
    expanded = rule_based_query_expand(query)
    if not smart_query_enabled():
        return expanded
    try:
        rewritten = _llm_rewrite_query(expanded)
        return rewritten or expanded
    except Exception:
        return expanded
