"""Load PDFs, chunk, embed, and index into Chroma + BM25 cache."""

from __future__ import annotations

import os
import pickle
import re
from pathlib import Path

# Avoid Chroma telemetry hangs on some Windows networks
os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")

import requests
from langchain_community.document_loaders import PyPDFLoader
from langchain_community.vectorstores import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src.chroma_utils import release_chroma, safe_rmtree
from src.config import (
    BM25_CACHE,
    CHROMA_DIR,
    CHUNK_OVERLAP,
    CHUNK_SIZE,
    EMBEDDING_MODEL,
    PDF_DIR,
    SYLLABUS_FILENAME,
    SYLLABUS_URL,
)


def ensure_dirs() -> None:
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    BM25_CACHE.parent.mkdir(parents=True, exist_ok=True)


def download_official_syllabus(force: bool = False) -> Path:
    """Download the official CAIE 0620 syllabus (free, from Cambridge)."""
    ensure_dirs()
    dest = PDF_DIR / SYLLABUS_FILENAME
    if dest.exists() and not force:
        return dest
    print(f"Downloading official syllabus → {dest.name}")
    resp = requests.get(SYLLABUS_URL, timeout=60)
    resp.raise_for_status()
    dest.write_bytes(resp.content)
    return dest


def list_pdf_files() -> list[Path]:
    ensure_dirs()
    skip = {"_duplicates_removed"}
    return sorted(
        p for p in PDF_DIR.glob("**/*.pdf") if not any(part in skip for part in p.parts)
    )


def _infer_paper_from_filename(name: str) -> str | None:
    m = re.search(r"_p(\d{2})_", name.lower())
    if m:
        return m.group(1)
    m = re.search(r"paper[-_ ]?(\d)", name.lower())
    return m.group(1) if m else None


def document_metadata(pdf_path: Path) -> dict:
    """Attach doc_type, publisher, and past-paper fields from file path."""
    rel = pdf_path.relative_to(PDF_DIR)
    parts = [p.lower() for p in rel.parts]
    source = str(pdf_path).lower()

    meta: dict = {
        "doc_type": "notes",
        "publisher": "user",
    }

    if "past-papers" in parts:
        meta["doc_type"] = "past_paper"
        meta["publisher"] = "cambridge"
        idx = parts.index("past-papers")
        if idx + 1 < len(parts):
            meta["year"] = parts[idx + 1]
        if idx + 2 < len(parts):
            meta["session"] = parts[idx + 2]
        paper = _infer_paper_from_filename(pdf_path.name)
        if paper:
            meta["paper"] = paper
        low = pdf_path.name.lower()
        if "mark-scheme" in low or "mark_scheme" in low:
            meta["paper_part"] = "mark_scheme"
        elif "insert" in low:
            meta["paper_part"] = "insert"
        else:
            meta["paper_part"] = "question_paper"
    elif "pmt" in parts:
        meta["publisher"] = "pmt"
        meta["doc_type"] = "revision_notes"
    elif "syllabus" in pdf_path.name.lower() or pdf_path.name == SYLLABUS_FILENAME:
        meta["doc_type"] = "syllabus"
        meta["publisher"] = "cambridge"

    return meta


def load_documents():
    """Load all PDFs from data/pdfs/ (including subfolders)."""
    pdfs = list_pdf_files()
    if not pdfs:
        raise FileNotFoundError(
            f"No PDFs found in {PDF_DIR}. Add your Chemistry notes there."
        )

    docs = []
    loaded = 0
    skipped: list[tuple[str, str]] = []
    for pdf_path in pdfs:
        try:
            file_docs = PyPDFLoader(str(pdf_path)).load()
            if not file_docs:
                skipped.append((pdf_path.name, "no pages"))
                continue
            docs.extend(file_docs)
            loaded += 1
        except Exception as exc:
            skipped.append((pdf_path.name, str(exc)))
            print(f"  SKIP: {pdf_path.name} — {exc}")

    if skipped:
        print(f"  Loaded {loaded}/{len(pdfs)} PDFs ({len(skipped)} skipped)")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_documents(documents=docs)
    chunks = [c for c in chunks if c.page_content and c.page_content.strip()]
    if not chunks:
        raise ValueError(
            "PDFs were found but no readable text could be extracted. "
            "Your files may be scanned images — try different PDF notes."
        )
    source_paths: dict[str, Path] = {}
    for pdf_path in pdfs:
        source_paths[str(pdf_path)] = pdf_path

    for i, doc in enumerate(chunks):
        source = Path(doc.metadata.get("source", "unknown")).name
        page = doc.metadata.get("page", "?")
        doc.metadata["source_file"] = source
        doc.metadata["page"] = page
        doc.metadata["syllabus"] = "0620"
        doc.metadata["subject"] = "Chemistry"
        src_key = doc.metadata.get("source", "")
        pdf_path = source_paths.get(src_key)
        extra = document_metadata(pdf_path) if pdf_path else {}
        doc.metadata["publisher"] = extra.get(
            "publisher",
            "pmt" if "pmt" in str(src_key).lower() else "user",
        )
        doc.metadata["doc_type"] = extra.get("doc_type", "notes")
        for key in ("year", "session", "paper", "paper_part"):
            if key in extra:
                doc.metadata[key] = extra[key]
        doc.metadata["chunk_id"] = f"{source}_p{page}_{i}"
    return chunks


def get_embeddings() -> HuggingFaceEmbeddings:
    return HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)


def build_index(reset: bool = False) -> tuple[None, list]:
    """
    Build Chroma vector index and BM25 document cache.
    Returns (vectorstore, documents_for_bm25).
    """
    ensure_dirs()
    if reset and CHROMA_DIR.exists():
        safe_rmtree(CHROMA_DIR)
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    if reset and BM25_CACHE.exists():
        BM25_CACHE.unlink()

    download_official_syllabus()
    print("Loading and chunking PDFs...")
    chunks = load_documents()
    print(f"  {len(chunks)} text chunks from {len(list_pdf_files())} PDF(s)")

    print("Loading embedding model (first run downloads ~90 MB, wait 1-3 min)...")
    embeddings = get_embeddings()
    print("  Embedding model ready")

    print(f"Building search index at {CHROMA_DIR} ...")
    print("  This takes 5-20 minutes — do not close the window!")
    vectorstore = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        persist_directory=str(CHROMA_DIR),
    )
    if not any(CHROMA_DIR.iterdir()):
        raise RuntimeError(f"Index build finished but {CHROMA_DIR} is empty")

    BM25_CACHE.parent.mkdir(parents=True, exist_ok=True)
    BM25_CACHE.write_bytes(pickle.dumps(chunks))
    print(f"Indexed {len(chunks)} chunks from {len(list_pdf_files())} PDF(s).")
    print(f"Index saved: {CHROMA_DIR}")
    release_chroma(vectorstore)
    return None, chunks


def load_vectorstore() -> Chroma:
    if not CHROMA_DIR.exists() or not any(CHROMA_DIR.iterdir()):
        raise FileNotFoundError(
            "No index found. Close the app, double-click BUILD_INDEX.bat, "
            "wait for SUCCESS, then run FIX_AND_START.bat again."
        )
    return Chroma(
        persist_directory=str(CHROMA_DIR),
        embedding_function=get_embeddings(),
    )


def load_bm25_documents() -> list:
    if not BM25_CACHE.exists():
        raise FileNotFoundError(
            "No search index. Close app, run BUILD_INDEX.bat, then FIX_AND_START.bat."
        )
    return pickle.loads(BM25_CACHE.read_bytes())
