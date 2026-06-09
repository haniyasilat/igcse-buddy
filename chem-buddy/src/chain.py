"""RAG chain: retrieve → prompt → Ollama."""

from __future__ import annotations

import os

from dotenv import load_dotenv
from langchain_ollama import ChatOllama
from langchain_core.messages import AIMessage, HumanMessage

from src.config import (
    EXAM_MIN_RERANK_SCORE,
    EXAM_MIN_RETRIEVAL_CHUNKS,
    OLLAMA_BASE_URL,
    OLLAMA_MODEL,
)
from src.grounding import (
    EXAM_REFUSAL_MESSAGE,
    format_grounding_refusal,
    is_weak_retrieval,
    validate_exam_answer,
)
from src.prompts import CHAT_PROMPT, EXAM_PROMPT, format_mark_hint
from src.retriever import format_context, format_sources, hybrid_retrieve

load_dotenv()


def get_llm() -> ChatOllama:
    return ChatOllama(
        model=os.getenv("OLLAMA_MODEL", OLLAMA_MODEL),
        base_url=os.getenv("OLLAMA_BASE_URL", OLLAMA_BASE_URL),
        temperature=0.1,
    )


def history_to_messages(history: list[dict]) -> list:
    """Convert Streamlit chat history to LangChain messages."""
    messages = []
    for turn in history:
        if turn["role"] == "user":
            messages.append(HumanMessage(content=turn["content"]))
        elif turn["role"] == "assistant":
            messages.append(AIMessage(content=turn["content"]))
    return messages


def ask(
    question: str,
    *,
    mode: str = "exam",
    mark_style: str | None = None,
    history: list[dict] | None = None,
    use_rerank: bool = True,
) -> dict:
    """
    Full RAG query.
    Returns: {answer, sources, context_preview, mode, chunks_used, ...}
    """
    history = history or []
    question = format_mark_hint(question, mark_style)

    docs = hybrid_retrieve(question, use_rerank=use_rerank)
    context = format_context(docs)
    sources = format_sources(docs)
    chunks_used = len(docs)

    base_result = {
        "sources": sources,
        "context_preview": context[:1500] + ("..." if len(context) > 1500 else ""),
        "context": context,
        "mode": mode,
        "chunks_used": chunks_used,
        "grounding_blocked": False,
        "grounding_reason": "",
    }

    if mode == "exam" and is_weak_retrieval(
        docs,
        sources,
        min_chunks=EXAM_MIN_RETRIEVAL_CHUNKS,
        min_rerank_score=EXAM_MIN_RERANK_SCORE if use_rerank else None,
    ):
        return {
            **base_result,
            "answer": EXAM_REFUSAL_MESSAGE,
            "grounding_blocked": True,
            "grounding_reason": "weak_retrieval",
        }

    prompt = EXAM_PROMPT if mode == "exam" else CHAT_PROMPT
    messages = prompt.format_messages(
        context=context,
        history=history_to_messages(history),
        question=question,
    )

    llm = get_llm()
    response = llm.invoke(messages)
    answer = response.content

    if mode == "exam":
        ok, reason = validate_exam_answer(answer, context, sources)
        if not ok:
            answer = format_grounding_refusal(sources, reason)
            return {
                **base_result,
                "answer": answer,
                "grounding_blocked": True,
                "grounding_reason": reason,
            }

    return {**base_result, "answer": answer}

