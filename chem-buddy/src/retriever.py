"""Hybrid retrieval: BM25 + semantic search, merged with RRF."""

from __future__ import annotations

from langchain_community.retrievers import BM25Retriever
from langchain_core.documents import Document

from src.config import BM25_TOP_K, FINAL_TOP_K, SEMANTIC_TOP_K
from src.ingest import load_bm25_documents, load_vectorstore
from src.rerank import rerank_documents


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
) -> list[Document]:
    """BM25 + semantic → RRF merge → optional rerank."""
    vectorstore = load_vectorstore()
    bm25_docs = load_bm25_documents()

    semantic_retriever = vectorstore.as_retriever(
        search_type="similarity",
        search_kwargs={"k": SEMANTIC_TOP_K},
    )
    bm25_retriever = BM25Retriever.from_documents(bm25_docs)
    bm25_retriever.k = BM25_TOP_K

    semantic_results = semantic_retriever.invoke(query)
    bm25_results = bm25_retriever.invoke(query)
    merged = _reciprocal_rank_fusion([semantic_results, bm25_results])

    if use_rerank:
        return rerank_documents(query, merged, top_k=top_k)
    return merged[:top_k]


def format_context(documents: list[Document]) -> str:
    """Format chunks for the LLM prompt with citation metadata."""
    blocks = []
    for i, doc in enumerate(documents, 1):
        source = doc.metadata.get("source_file", "unknown")
        page = doc.metadata.get("page", "?")
        blocks.append(
            f"[{i}] Source: {source} | Page: {page}\n{doc.page_content.strip()}"
        )
    return "\n\n---\n\n".join(blocks)


def format_sources(documents: list[Document]) -> list[dict]:
    """Structured citations for the UI."""
    seen = set()
    sources = []
    for doc in documents:
        source = doc.metadata.get("source_file", "unknown")
        page = doc.metadata.get("page", "?")
        key = (source, page)
        if key in seen:
            continue
        seen.add(key)
        sources.append({"file": source, "page": page})
    return sources
