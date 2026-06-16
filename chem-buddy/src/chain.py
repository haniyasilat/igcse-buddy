"""RAG chain: retrieve → prompt → Ollama."""

from __future__ import annotations

import os
import re
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from functools import partial

from dotenv import load_dotenv
from langchain_ollama import ChatOllama
from langchain_core.messages import AIMessage, HumanMessage

from src.chem_format import format_answer_display, format_chemical_text
from src.config import (
    CHAT_TEMPERATURE,
    EXAM_MIN_RERANK_SCORE,
    EXAM_MIN_RETRIEVAL_CHUNKS,
    EXAM_TEMPERATURE,
    OLLAMA_BASE_URL,
    OLLAMA_MODEL,
)
from src.grounding import (
    EXAM_REFUSAL_MESSAGE,
    format_grounding_refusal,
    is_weak_retrieval,
    validate_exam_answer,
)
from src.multi_question import split_numbered_questions
from src.ollama_models import resolve_model_name
from src.query_understanding import enhance_retrieval_query, retrieval_top_k
from src.practice import (
    excludes_mcq,
    has_mark_scheme,
    is_mark_your_answer_input,
    is_past_paper_question_request,
    is_topical_request,
    parse_mark_input,
    parse_practice_input,
    retrieval_query_text,
    wants_diagram,
    wants_mark_schemes,
)
from src.progress import record_attempt
from src.prompts import (
    CHAT_PROMPT,
    EXAM_PROMPT,
    MARK_PROMPT,
    MARK_SCHEME_BLOCK,
    PAST_PAPER_PROMPT,
    PRACTICE_PROMPT,
    format_mark_hint,
    past_paper_extra_rules,
)
from src.retriever import (
    format_context,
    format_sources,
    hybrid_retrieve,
    retrieve_past_paper_context,
)
from src.syllabus_check import check_syllabus_topic, is_syllabus_check_question
from src.syllabus_warnings import inline_syllabus_warning
from src.topics import topic_filter_key

load_dotenv()

MAX_HISTORY_MESSAGES = 8  # last 4 Q&A turns — keeps prompts smaller/faster


def get_llm(model: str | None = None, *, mode: str = "exam") -> ChatOllama:
    temperature = CHAT_TEMPERATURE if mode == "chat" else EXAM_TEMPERATURE
    return ChatOllama(
        model=model or os.getenv("OLLAMA_MODEL", OLLAMA_MODEL),
        base_url=os.getenv("OLLAMA_BASE_URL", OLLAMA_BASE_URL),
        temperature=temperature,
    )


def history_to_messages(history: list[dict]) -> list:
    """Convert Streamlit chat history to LangChain messages."""
    messages = []
    for turn in history[-MAX_HISTORY_MESSAGES:]:
        if turn["role"] == "user":
            messages.append(HumanMessage(content=turn["content"]))
        elif turn["role"] == "assistant":
            messages.append(AIMessage(content=turn["content"]))
    return messages


def _resolve_mode(question: str, mode: str = "chat") -> str:
    """Auto-route from a single chat UI — no manual mode picker."""
    if is_syllabus_check_question(question):
        return "syllabus"
    if is_mark_your_answer_input(question):
        return "mark"
    if is_past_paper_question_request(question):
        return "past_paper"
    if has_mark_scheme(question):
        return "practice"
    return "chat"


def _prompt_for_mode(mode: str):
    return {
        "exam": EXAM_PROMPT,
        "chat": CHAT_PROMPT,
        "practice": PRACTICE_PROMPT,
        "mark": MARK_PROMPT,
        "past_paper": PAST_PAPER_PROMPT,
        "topical": PAST_PAPER_PROMPT,
    }.get(mode, CHAT_PROMPT)


def _build_question_payload(question: str, mode: str) -> tuple[str, str, str]:
    """Return (llm_question, mark_scheme_block, student_answer_for_mark_mode)."""
    mark_scheme_block = ""
    student_answer = ""

    if mode == "practice":
        q_text, ms = parse_practice_input(question)
        if ms:
            mark_scheme_block = MARK_SCHEME_BLOCK.format(mark_scheme=ms)
        return q_text, mark_scheme_block, ""

    if mode == "mark":
        q_text, student_answer, ms = parse_mark_input(question)
        if ms:
            mark_scheme_block = MARK_SCHEME_BLOCK.format(mark_scheme=ms)
        llm_q = q_text
        if student_answer:
            llm_q = f"{q_text}\n\nStudent answer:\n{student_answer}"
        return llm_q, mark_scheme_block, student_answer

    llm_q = question
    if wants_diagram(question):
        llm_q = (
            question
            + "\n\n[If relevant, include a simple text-only diagram using plain ASCII with labels.]"
        )
    return llm_q, "", ""


def _prepare_rag(
    question: str,
    *,
    mode: str,
    mark_style: str | None,
    history: list[dict],
    use_rerank: bool,
    topic_filter: str | None = None,
    ollama_model: str | None = None,
) -> tuple[str, list, dict, object]:
    """Retrieve context and build prompt messages."""
    effective_mode = _resolve_mode(question, mode)
    raw_question = question
    question = format_mark_hint(question, mark_style)
    llm_question, mark_scheme_block, _ = _build_question_payload(
        raw_question, effective_mode
    )
    topic_key = topic_filter_key(topic_filter) if topic_filter else None

    if effective_mode == "past_paper":
        exclude_mcq = excludes_mcq(raw_question)
        retrieval_query = retrieval_query_text(llm_question)
        docs = retrieve_past_paper_context(
            retrieval_query,
            use_rerank=use_rerank,
            topic_key=topic_key,
            include_mark_schemes=wants_mark_schemes(raw_question),
            exclude_mcq=exclude_mcq,
        )
    else:
        retrieval_query = enhance_retrieval_query(llm_question)
        top_k = retrieval_top_k(effective_mode, llm_question)
        docs = hybrid_retrieve(
            retrieval_query,
            use_rerank=use_rerank,
            top_k=top_k,
            mode=effective_mode,
            topic_key=topic_key,
        )
    context = format_context(docs)
    sources = format_sources(docs)

    base_result = {
        "sources": sources,
        "context_preview": context[:1500] + ("..." if len(context) > 1500 else ""),
        "context": context,
        "mode": effective_mode,
        "chunks_used": len(docs),
        "grounding_blocked": False,
        "grounding_reason": "",
    }

    if effective_mode == "exam" and is_weak_retrieval(
        docs,
        sources,
        min_chunks=EXAM_MIN_RETRIEVAL_CHUNKS,
        min_rerank_score=EXAM_MIN_RERANK_SCORE if use_rerank else None,
    ):
        return question, docs, {
            **base_result,
            "answer": EXAM_REFUSAL_MESSAGE,
            "grounding_blocked": True,
            "grounding_reason": "weak_retrieval",
        }, None

    prompt = _prompt_for_mode(effective_mode)
    format_kwargs: dict = {
        "context": context,
        "history": history_to_messages(history),
        "question": format_mark_hint(llm_question, mark_style),
    }
    if effective_mode in ("practice", "mark"):
        format_kwargs["mark_scheme_block"] = mark_scheme_block
    if effective_mode == "past_paper":
        format_kwargs["extra_rules"] = past_paper_extra_rules(raw_question)
    messages = prompt.format_messages(**format_kwargs)
    return question, docs, base_result, messages


def _finalize_answer(
    answer: str,
    *,
    mode: str,
    context: str,
    sources: list[dict],
    question: str = "",
) -> str:
    answer = format_answer_display(answer)
    warning = inline_syllabus_warning(question)
    if warning:
        answer = f"Note: {warning}\n\n{answer}"
    if mode == "exam":
        ok, reason = validate_exam_answer(answer, context, sources)
        if not ok:
            return format_grounding_refusal(sources, reason)
    return answer


def _question_label(part: str, index: int) -> str:
    heading_match = re.search(r"(?im)^\s*(?:question|q)\s*(\d+)\b", part)
    num = heading_match.group(1) if heading_match else str(index)
    return f"Question {num}"


def _dedupe_sources(sources: list[dict]) -> list[dict]:
    seen: set[tuple] = set()
    out: list[dict] = []
    for src in sources:
        key = (src.get("file"), src.get("page"))
        if key in seen:
            continue
        seen.add(key)
        out.append(src)
    return out


def _invoke_prepared(
    base_result: dict,
    messages: object | None,
    *,
    mode: str,
    question: str = "",
    ollama_model: str | None = None,
) -> dict:
    if messages is None:
        base_result["answer"] = format_chemical_text(base_result.get("answer", ""))
        return base_result

    model_name = resolve_model_name(ollama_model)
    llm_mode = base_result.get("mode", mode)
    response = get_llm(model_name, mode=llm_mode).invoke(messages)
    answer = _finalize_answer(
        response.content,
        mode=mode,
        context=base_result["context"],
        sources=base_result["sources"],
        question=question,
    )
    return {**base_result, "answer": answer}


def _ask_multiple(
    parts: list[str],
    *,
    mode: str,
    mark_style: str | None,
    history: list[dict],
    use_rerank: bool,
    topic_filter: str | None = None,
    ollama_model: str | None = None,
    on_progress: Callable[[int, int], None] | None = None,
    on_section: Callable[[str, int, int], None] | None = None,
) -> dict:
    """Answer each numbered question separately and combine into one response."""
    prepare = partial(
        _prepare_rag,
        mode=mode,
        mark_style=mark_style,
        history=history,
        use_rerank=use_rerank,
        topic_filter=topic_filter,
        ollama_model=ollama_model,
    )
    workers = min(4, len(parts))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        prepared = list(pool.map(prepare, parts))

    sections: list[str] = []
    all_sources: list[dict] = []
    total_chunks = 0
    blocked = False

    for i, (part, (_, _docs, base_result, messages)) in enumerate(
        zip(parts, prepared), start=1
    ):
        if on_progress:
            on_progress(i, len(parts))
        result = _invoke_prepared(
            base_result,
            messages,
            mode=base_result.get("mode", mode),
            question=part,
            ollama_model=ollama_model,
        )
        label = _question_label(part, i)
        sections.append(f"{label}\n\n{result['answer']}")
        combined = "\n\n".join(sections)
        if on_section:
            on_section(combined, i, len(parts))
        all_sources.extend(result.get("sources", []))
        total_chunks += result.get("chunks_used", 0)
        blocked = blocked or result.get("grounding_blocked", False)

    return {
        "answer": "\n\n".join(sections),
        "sources": _dedupe_sources(all_sources),
        "context_preview": "",
        "context": "",
        "mode": mode,
        "chunks_used": total_chunks,
        "grounding_blocked": blocked,
        "grounding_reason": "multi_question",
        "questions_answered": len(parts),
    }


def _ask_single(
    question: str,
    *,
    mode: str = "exam",
    mark_style: str | None = None,
    history: list[dict] | None = None,
    use_rerank: bool = True,
    topic_filter: str | None = None,
    ollama_model: str | None = None,
) -> dict:
    """Single-question RAG query (no multi-question splitting)."""
    history = history or []

    if is_syllabus_check_question(question):
        result = check_syllabus_topic(question, ollama_model=ollama_model)
        result["answer"] = format_chemical_text(result.get("answer", ""))
        return result

    _, docs, base_result, messages = _prepare_rag(
        question,
        mode=mode,
        mark_style=mark_style,
        history=history,
        use_rerank=use_rerank,
        topic_filter=topic_filter,
        ollama_model=ollama_model,
    )

    result = _invoke_prepared(
        base_result,
        messages,
        mode=base_result.get("mode", mode),
        question=question,
        ollama_model=ollama_model,
    )
    _maybe_record_progress(question, result)
    return result


def _maybe_record_progress(question: str, result: dict) -> None:
    mode = result.get("mode", "")
    if mode != "mark":
        return
    answer = result.get("answer", "")
    m = re.search(r"score:\s*(\d+(?:\.\d+)?)\s*/\s*(\d+)", answer, re.I)
    if m:
        record_attempt(
            topic=None,
            mode=mode,
            score=float(m.group(1)),
            max_score=float(m.group(2)),
            question_preview=question,
        )


def ask(
    question: str,
    *,
    mode: str = "exam",
    mark_style: str | None = None,
    history: list[dict] | None = None,
    use_rerank: bool = True,
    topic_filter: str | None = None,
    ollama_model: str | None = None,
    on_progress: Callable[[int, int], None] | None = None,
) -> dict:
    """
    Full RAG query.
    Returns: {answer, sources, context_preview, mode, chunks_used, ...}
    """
    parts = split_numbered_questions(question)
    if len(parts) > 1:
        return _ask_multiple(
            parts,
            mode=mode,
            mark_style=mark_style,
            history=history or [],
            use_rerank=use_rerank,
            topic_filter=topic_filter,
            on_progress=on_progress,
            ollama_model=ollama_model,
        )
    return _ask_single(
        question,
        mode=mode,
        mark_style=mark_style,
        history=history,
        use_rerank=use_rerank,
        topic_filter=topic_filter,
        ollama_model=ollama_model,
    )


def stream_answer(
    question: str,
    *,
    mode: str = "chat",
    mark_style: str | None = None,
    history: list[dict] | None = None,
    use_rerank: bool = True,
    topic_filter: str | None = None,
    ollama_model: str | None = None,
    result: dict | None = None,
    on_progress: Callable[[int, int], None] | None = None,
) -> Iterator[str]:
    """
    Stream answer tokens (single question) or cumulative sections (multi-question).
    Pass a dict in `result` to receive sources + final answer.
    """
    history = history or []
    holder = result if result is not None else {}

    parts = split_numbered_questions(question)
    if len(parts) > 1:
        prepare = partial(
            _prepare_rag,
            mode=mode,
            mark_style=mark_style,
            history=history,
            use_rerank=use_rerank,
            topic_filter=topic_filter,
            ollama_model=ollama_model,
        )
        workers = min(4, len(parts))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            prepared = list(pool.map(prepare, parts))

        sections: list[str] = []
        all_sources: list[dict] = []
        total_chunks = 0
        blocked = False
        for i, (part, (_, _docs, base_result, messages)) in enumerate(
            zip(parts, prepared), start=1
        ):
            if on_progress:
                on_progress(i, len(parts))
            one = _invoke_prepared(
                base_result,
                messages,
                mode=base_result.get("mode", mode),
                question=part,
                ollama_model=ollama_model,
            )
            label = _question_label(part, i)
            sections.append(f"{label}\n\n{one['answer']}")
            all_sources.extend(one.get("sources", []))
            total_chunks += one.get("chunks_used", 0)
            blocked = blocked or one.get("grounding_blocked", False)
            yield "\n\n".join(sections)

        holder.update(
            {
                "answer": "\n\n".join(sections),
                "sources": _dedupe_sources(all_sources),
                "context_preview": "",
                "context": "",
                "mode": mode,
                "chunks_used": total_chunks,
                "grounding_blocked": blocked,
                "grounding_reason": "multi_question",
                "questions_answered": len(parts),
            }
        )
        return

    if is_syllabus_check_question(question):
        single = _ask_single(
            question,
            mode=mode,
            mark_style=mark_style,
            history=history,
            use_rerank=use_rerank,
            topic_filter=topic_filter,
            ollama_model=ollama_model,
        )
        holder.update(single)
        yield single["answer"]
        return

    _, _, base_result, messages = _prepare_rag(
        question,
        mode=mode,
        mark_style=mark_style,
        history=history,
        use_rerank=use_rerank,
        topic_filter=topic_filter,
        ollama_model=ollama_model,
    )
    holder.update(base_result)

    if messages is None:
        answer = format_chemical_text(holder.get("answer", ""))
        holder["answer"] = answer
        yield answer
        return

    model_name = resolve_model_name(ollama_model)
    llm_mode = holder.get("mode", mode)
    tokens: list[str] = []
    for chunk in get_llm(model_name, mode=llm_mode).stream(messages):
        token = chunk.content if hasattr(chunk, "content") else str(chunk)
        if token:
            tokens.append(token)
            yield token

    holder["answer"] = _finalize_answer(
        "".join(tokens),
        mode=holder.get("mode", mode),
        context=holder["context"],
        sources=holder["sources"],
        question=question,
    )
    _maybe_record_progress(question, holder)


def stream_chat(
    question: str,
    *,
    mark_style: str | None = None,
    history: list[dict] | None = None,
    use_rerank: bool = True,
    topic_filter: str | None = None,
    ollama_model: str | None = None,
    result: dict | None = None,
    on_progress: Callable[[int, int], None] | None = None,
) -> Iterator[str]:
    """Stream chat-mode tokens (alias for stream_answer with mode='chat')."""
    yield from stream_answer(
        question,
        mode="chat",
        mark_style=mark_style,
        history=history,
        use_rerank=use_rerank,
        topic_filter=topic_filter,
        ollama_model=ollama_model,
        result=result,
        on_progress=on_progress,
    )




