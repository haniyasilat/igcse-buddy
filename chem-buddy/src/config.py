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

# Chunking (Module 3 defaults)
CHUNK_SIZE = 500
CHUNK_OVERLAP = 80

# Retrieval
SEMANTIC_TOP_K = 20
BM25_TOP_K = 20
FINAL_TOP_K = 5
RERANK_CANDIDATES = 20

# Embeddings & reranker (local, free)
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"

# Ollama
OLLAMA_MODEL = "llama3.1:8b"
OLLAMA_BASE_URL = "http://localhost:11434"

# Exam-mode grounding (pre-LLM retrieval gate)
EXAM_MIN_RETRIEVAL_CHUNKS = 1
# Cross-encoder logit threshold; None disables rerank-score gate
EXAM_MIN_RERANK_SCORE: float | None = -1.0

# Official syllabus only — user adds other PDFs manually to data/pdfs/
ALLOWED_AUTO_DOWNLOADS = {SYLLABUS_FILENAME}
