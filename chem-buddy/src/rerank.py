"""Cross-encoder reranking for retrieved chunks."""

from __future__ import annotations

from langchain_core.documents import Document
from sentence_transformers import CrossEncoder

from src.config import FINAL_TOP_K, RERANK_CANDIDATES, RERANKER_MODEL

_cross_encoder: CrossEncoder | None = None


def get_reranker() -> CrossEncoder:
    global _cross_encoder
    if _cross_encoder is None:
        _cross_encoder = CrossEncoder(RERANKER_MODEL)
    return _cross_encoder


def rerank_documents(
    query: str,
    documents: list[Document],
    top_k: int = FINAL_TOP_K,
) -> list[Document]:
    """Re-score candidates with a cross-encoder and return top_k."""
    if not documents:
        return []
    candidates = documents[:RERANK_CANDIDATES]
    pairs = [(query, doc.page_content) for doc in candidates]
    scores = get_reranker().predict(pairs)
    ranked = sorted(zip(candidates, scores), key=lambda x: x[1], reverse=True)
    result: list[Document] = []
    for doc, score in ranked[:top_k]:
        doc.metadata["rerank_score"] = float(score)
        result.append(doc)
    return result
