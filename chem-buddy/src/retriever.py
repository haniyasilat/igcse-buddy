"""Hybrid retrieval: BM25 + semantic search, merged with RRF."""

from __future__ import annotations

from langchain_community.retrievers import BM25Retriever
from langchain_core.documents import Document

from src.config import BM25_TOP_K, FINAL_TOP_K, RETRIEVAL_POOL_MULTIPLIER, SEMANTIC_TOP_K
from src.ingest import load_bm25_documents, load_vectorstore
from src.rerank import rerank_documents
from src.paper_meta import enrich_paper_metadata, paper_citation
from src.practice import retrieval_query_text
from src.retrieval_filters import filter_and_rank_documents

_bm25_retriever: BM25Retriever | None = None
_bm25_doc_count: int = 0

# Lighter retrieval when reranking is off (faster)
FAST_SEMANTIC_K = 8
FAST_BM25_K = 8
PAST_PAPER_TOP_K = 10


def _get_bm25_retriever(k: int) -> BM25Retriever:
    global _bm25_retriever, _bm25_doc_count
    docs = load_bm25_documents()
    if _bm25_retriever is None or _bm25_doc_count != len(docs):
        _bm25_retriever = BM25Retriever.from_documents(docs)
        _bm25_doc_count = len(docs)
    _bm25_retriever.k = k
    return _bm25_retriever


def clear_retriever_cache() -> None:
    global _bm25_retriever, _bm25_doc_count
    _bm25_retriever = None
    _bm25_doc_count = 0


def warm_retriever() -> None:
    """Pre-load vectorstore, embeddings, and BM25 cache (call once at app startup)."""
    load_vectorstore()
    _get_bm25_retriever(FAST_BM25_K)


def _reciprocal_rank_fusion(
    result_lists: list[list[Document]],
    k: int = 60,
) -> list[Document]:
    """Merge ranked lists using Reciprocal Rank Fusion."""
    scores: dict[str, float] = {}
    doc_map: dict[str, Document] = {}
    for results in result_lists:
        for rank, doc in enumerate(results):
            key = doc.metadata.get("chunk_id") or doc.page_content[:80]
            scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank + 1)
            doc_map[key] = doc
    ordered = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    return [doc_map[key] for key, _ in ordered]


def hybrid_retrieve(
    query: str,
    use_rerank: bool = True,
    top_k: int = FINAL_TOP_K,
    *,
    mode: str = "exam",
    topic_key: str | None = None,
    exclude_mcq: bool = False,
) -> list[Document]:
    """BM25 + semantic → RRF merge → optional rerank → topic/mode filter."""
    sem_k = SEMANTIC_TOP_K if use_rerank else FAST_SEMANTIC_K
    bm25_k = BM25_TOP_K if use_rerank else FAST_BM25_K
    pool_k = max(top_k * RETRIEVAL_POOL_MULTIPLIER, sem_k, bm25_k)

    retrieval_query = retrieval_query_text(query) if exclude_mcq else query
    if exclude_mcq:
        retrieval_query = (
            f"{retrieval_query} paper 2 paper 4 paper 6 structured written theory"
        )

    vectorstore = load_vectorstore()
    bm25_retriever = _get_bm25_retriever(bm25_k)

    semantic_retriever = vectorstore.as_retriever(
        search_type="similarity",
        search_kwargs={"k": sem_k},
    )

    semantic_results = semantic_retriever.invoke(retrieval_query)
    bm25_results = bm25_retriever.invoke(retrieval_query)
    merged = _reciprocal_rank_fusion([semantic_results, bm25_results])

    if use_rerank:
        candidates = rerank_documents(retrieval_query, merged, top_k=pool_k)
    else:
        candidates = merged[:pool_k]

    return filter_and_rank_documents(
        candidates,
        mode=mode,
        topic_key=topic_key,
        top_k=top_k,
        exclude_mcq=exclude_mcq,
    )


def _merge_documents(*lists: list[Document]) -> list[Document]:
    seen: set[str] = set()
    out: list[Document] = []
    for docs in lists:
        for doc in docs:
            key = doc.metadata.get("chunk_id") or doc.page_content[:80]
            if key in seen:
                continue
            seen.add(key)
            out.append(doc)
    return out


def retrieve_past_paper_context(
    query: str,
    *,
    use_rerank: bool,
    topic_key: str | None,
    include_mark_schemes: bool,
    exclude_mcq: bool = False,
) -> list[Document]:
    """Question papers + optional mark schemes for past-paper practice."""
    qp = hybrid_retrieve(
        query,
        use_rerank=use_rerank,
        top_k=PAST_PAPER_TOP_K,
        mode="past_paper",
        topic_key=topic_key,
        exclude_mcq=exclude_mcq,
    )
    if not include_mark_schemes:
        return qp
    ms = hybrid_retrieve(
        f"{query} mark scheme examiner answer",
        use_rerank=use_rerank,
        top_k=PAST_PAPER_TOP_K,
        mode="past_paper_ms",
        topic_key=topic_key,
        exclude_mcq=exclude_mcq,
    )
    return _merge_documents(qp, ms)


def format_context(documents: list[Document]) -> str:
    """Format chunks for the LLM prompt with citation metadata."""
    blocks = []
    for i, doc in enumerate(documents, 1):
        meta = enrich_paper_metadata(dict(doc.metadata))
        source = meta.get("source_file", "unknown")
        page = meta.get("page", "?")
        cite = paper_citation(meta)
        part = meta.get("paper_part", "")
        blocks.append(
            f"[{i}] {cite} | File: {source} | Page: {page} | Part: {part}\n"
            f"{doc.page_content.strip()}"
        )
    return "\n\n---\n\n".join(blocks)


def format_sources(documents: list[Document]) -> list[dict]:
    """Structured citations for the UI."""
    seen = set()
    sources = []
    for doc in documents:
        meta = enrich_paper_metadata(dict(doc.metadata))
        source = meta.get("source_file", "unknown")
        page = meta.get("page", "?")
        key = (source, page)
        if key in seen:
            continue
        seen.add(key)
        entry = {"file": source, "page": page}
        if meta.get("year"):
            entry["year"] = meta["year"]
        if meta.get("session"):
            entry["session"] = meta["session"]
        if meta.get("paper"):
            entry["paper"] = meta["paper"]
        sources.append(entry)
    return sources
