"""Windows-safe helpers for Chroma file locks."""

from __future__ import annotations

import gc
import shutil
import time
from pathlib import Path


def release_chroma(vectorstore) -> None:
    """Drop Chroma client handles so Windows can delete DB files."""
    try:
        collection = getattr(vectorstore, "_collection", None)
        if collection is not None:
            client = getattr(collection, "_client", None)
            if client is not None:
                reset = getattr(client, "reset", None)
                if callable(reset):
                    try:
                        reset()
                    except Exception:
                        pass
            vectorstore._collection = None
        if hasattr(vectorstore, "_client"):
            vectorstore._client = None
    except Exception:
        pass
    del vectorstore
    gc.collect()
    time.sleep(0.5)


def safe_rmtree(path: Path, retries: int = 6, delay: float = 1.0) -> None:
    """Delete a folder even when Chroma/SQLite briefly lock files on Windows."""
    if not path.exists():
        return
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            gc.collect()
            shutil.rmtree(path)
            return
        except PermissionError as exc:
            last_error = exc
            if attempt < retries - 1:
                time.sleep(delay)
    raise PermissionError(
        f"Cannot delete {path}. Close FIX_AND_START (Ctrl+C), wait 5 seconds, "
        "then run BUILD_INDEX.bat again."
    ) from last_error
