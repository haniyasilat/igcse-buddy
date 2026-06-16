"""Project configuration for IGCSE Buddy (CAIE Chemistry 0620)."""

import os
from pathlib import Path

# Project root = parent of src/
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# PDFs in project folder (OneDrive OK)
PDF_DIR = PROJECT_ROOT / "data" / "pdfs"

# Index on local disk — avoids OneDrive "Access denied" when writing
LOCAL_DATA = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "igcse-buddy"
CHROMA_DIR = LOCAL_DATA / "chroma"
BM25_CACHE = LOCAL_DATA / "bm25" / "documents.pkl"
# Course metadata
SYLLABUS_CODE = "0620"
SUBJECT = "Chemistry"
QUALIFICATION = "Cambridge IGCSE"
SYLLABUS_URL = (
    "https://www.cambridgeinternational.org/Images/697205-2026-2028-syllabus.pdf"
)
SYLLABUS_FILENAME = "cambridge-0620-chemistry-syllabus-2026-2028.pdf"
CURRENT_SYLLABUS_FILENAME = SYLLABUS_FILENAME
CURRENT_SYLLABUS_LABEL = "2026-2028"
CURRENT_SYLLABUS_EXAM_YEARS = "2026 onwards"

PREVIOUS_SYLLABUS_URL = (
    "https://www.cambridgeinternational.org/Images/595428-2023-2025-syllabus.pdf"
)
PREVIOUS_SYLLABUS_FILENAME = "cambridge-0620-chemistry-syllabus-2023-2025.pdf"
PREVIOUS_SYLLABUS_LABEL = "2023-2025"
PREVIOUS_SYLLABUS_EXAM_YEARS = "2023–2025"

# Past papers: official Cambridge archive from this year upward
PAST_PAPER_YEAR_START = 2018
PAST_PAPER_YEAR_END = 2025

# Chunking (Module 3 defaults)
CHUNK_SIZE = 500
CHUNK_OVERLAP = 80

# Retrieval
SEMANTIC_TOP_K = 20
BM25_TOP_K = 20
FINAL_TOP_K = 5
CHAT_FINAL_TOP_K = 7
CHAT_COMPLEX_TOP_K = 10
RERANK_CANDIDATES = 20
# Fetch extra candidates before topic/mode filtering
RETRIEVAL_POOL_MULTIPLIER = 3

# Embeddings & reranker (local, free)
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"

# Ollama
OLLAMA_MODEL = "llama3.1:8b"
OLLAMA_BASE_URL = "http://localhost:11434"
CHAT_TEMPERATURE = 0.25
EXAM_TEMPERATURE = 0.1
# Optional LLM query rewrite before retrieval (set SMART_QUERY=1)
SMART_QUERY_MODEL = "llama3.2:3b"

# Exam-mode grounding (pre-LLM retrieval gate)
EXAM_MIN_RETRIEVAL_CHUNKS = 1
# Cross-encoder logit threshold; None disables rerank-score gate
EXAM_MIN_RERANK_SCORE: float | None = -1.0

# Official syllabus only — user adds other PDFs manually to data/pdfs/
ALLOWED_AUTO_DOWNLOADS = {SYLLABUS_FILENAME}
