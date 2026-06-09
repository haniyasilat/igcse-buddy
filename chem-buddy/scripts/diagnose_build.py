"""Step-by-step check — finds why index build fails."""

from __future__ import annotations

import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.chroma_utils import release_chroma, safe_rmtree  # noqa: E402


def step(name: str, fn) -> bool:
    print(f"\n--- {name} ---")
    try:
        fn()
        print("OK")
        return True
    except Exception as e:
        print(f"FAILED: {e}")
        traceback.print_exc()
        return False


def main() -> int:
    print("=" * 60)
    print("IGCSE Buddy — BUILD DIAGNOSTICS")
    print("=" * 60)

    ok = True

    def check_imports():
        import chromadb  # noqa: F401
        import cryptography  # noqa: F401
        import langchain_community  # noqa: F401
        import langchain_huggingface  # noqa: F401
        import sentence_transformers  # noqa: F401
        from langchain_community.document_loaders import PyPDFDirectoryLoader  # noqa: F401
        from langchain_community.vectorstores import Chroma  # noqa: F401

    ok &= step("Python packages (chromadb, langchain, sentence-transformers)", check_imports)

    def check_pdfs():
        from src.ingest import list_pdf_files

        pdfs = list_pdf_files()
        print(f"Found {len(pdfs)} PDF file(s)")
        if len(pdfs) < 1:
            raise FileNotFoundError("No PDFs in data/pdfs/")
        for p in pdfs[:5]:
            print(f"  {p.name} ({p.stat().st_size // 1024} KB)")

    ok &= step("PDF files on disk", check_pdfs)

    def check_load():
        from src.ingest import load_documents

        chunks = load_documents()
        chunks = [c for c in chunks if c.page_content.strip()]
        print(f"Text chunks: {len(chunks)}")
        if not chunks:
            raise ValueError("PDFs have no readable text (scanned images?)")

    ok &= step("Load PDF text + chunking", check_load)

    def check_embeddings():
        from src.ingest import get_embeddings

        print("Downloading embedding model if needed (1-3 min first time)...")
        emb = get_embeddings()
        vec = emb.embed_query("test atom")
        print(f"Embedding vector length: {len(vec)}")

    ok &= step("Embedding model", check_embeddings)

    def check_chroma():
        import os

        from langchain_community.vectorstores import Chroma
        from langchain_core.documents import Document

        from src.config import CHROMA_DIR
        from src.ingest import get_embeddings

        os.environ["ANONYMIZED_TELEMETRY"] = "False"
        test_dir = CHROMA_DIR.parent / "chroma_test"
        if test_dir.exists():
            try:
                safe_rmtree(test_dir)
            except PermissionError:
                print("Note: old test folder locked — using chroma_test2")
                test_dir = CHROMA_DIR.parent / "chroma_test2"
                if test_dir.exists():
                    safe_rmtree(test_dir)
        test_dir.mkdir(parents=True, exist_ok=True)

        vectorstore = Chroma.from_documents(
            documents=[Document(page_content="hydrogen atom test", metadata={"source": "test"})],
            embedding=get_embeddings(),
            persist_directory=str(test_dir),
        )
        if not any(test_dir.iterdir()):
            raise RuntimeError("Chroma wrote nothing to disk")

        release_chroma(vectorstore)
        try:
            safe_rmtree(test_dir)
        except PermissionError:
            print("Note: test cleanup skipped (Windows file lock) — Chroma write itself is OK")

        print(f"Chroma write path OK: {CHROMA_DIR.parent}")

    ok &= step("Chroma vector store write", check_chroma)

    print("\n" + "=" * 60)
    if ok:
        print("ALL CHECKS PASSED — BUILD_INDEX can continue")
        return 0
    print("FAILED — fix the red FAILED step above, then retry")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
