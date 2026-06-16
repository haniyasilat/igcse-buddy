"""FastAPI web server for IGCSE Buddy (modern chat UI)."""

from __future__ import annotations

import json
import re
import sys
from contextlib import asynccontextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from src.chain import stream_answer
from src.chem_format import format_answer_display
from src.config import CHROMA_DIR
from src.ingest import list_pdf_files
from src.ollama_models import fetch_installed_models, models_for_ui, recommended_model_id
from src.retriever import warm_retriever

STATIC_DIR = Path(__file__).resolve().parent / "static"


def _display_answer(text: str) -> str:
    return format_answer_display(text)


def _stream_display(text: str) -> str:
    """Full cleanup while tokens stream so formatting never flashes on screen."""
    return format_answer_display(text)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if CHROMA_DIR.exists() and any(CHROMA_DIR.iterdir()):
        try:
            warm_retriever()
        except Exception:
            pass
    yield


app = FastAPI(title="IGCSE Buddy", lifespan=lifespan)


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    history: list[ChatMessage] = Field(default_factory=list)
    model_id: str = "balanced"
    difficulty: str = "mixed"
    marks: str = "auto"
    paper_scope: str = "auto"
    student_profile: dict = Field(default_factory=dict)


def _augment_message(body: ChatRequest) -> str:
    """Attach hidden steering hints from UI controls/profile."""
    hints: list[str] = []
    if body.difficulty in {"easy", "medium", "hard"}:
        hints.append(f"Difficulty: {body.difficulty}")
    if body.marks in {"1", "3", "6"}:
        hints.append(f"Prefer {body.marks}-mark style responses/questions when relevant")
    if body.paper_scope in {"p2", "p4", "p6", "written_only"}:
        if body.paper_scope == "written_only":
            hints.append("Use written/structured papers only (no MCQ)")
        else:
            hints.append(f"Prefer Paper {body.paper_scope[1]} style questions")

    weak_topics = body.student_profile.get("weak_topics") or []
    strong_topics = body.student_profile.get("strong_topics") or []
    if weak_topics:
        hints.append(f"Student weaker topics: {', '.join(weak_topics[:4])}")
    if strong_topics:
        hints.append(f"Student stronger topics: {', '.join(strong_topics[:3])}")

    if not hints:
        return body.message
    return body.message + "\n\n[Student study preferences]\n- " + "\n- ".join(hints)


def _confidence_label(result: dict, question: str) -> str:
    """Simple confidence heuristic for UI badge."""
    if result.get("grounding_blocked"):
        return "Low"
    chunks = int(result.get("chunks_used", 0) or 0)
    sources = len(result.get("sources", []))
    q_len = len((question or "").split())
    if chunks >= 7 and sources >= 3:
        return "High"
    if chunks >= 4 and sources >= 1:
        return "Medium"
    if q_len <= 8 and chunks >= 2:
        return "Medium"
    return "Low"


def _self_check_note(question: str, answer: str) -> str | None:
    q = (question or "").lower()
    a = (answer or "").lower()
    if q.startswith("compare") and not re.search(r"\bwhereas|while|however|both\b", a):
        return "Quick check: include at least one similarity and one difference for a full compare answer."
    if q.startswith("explain") and not re.search(r"\bbecause|therefore|so that|this means\b", a):
        return "Quick check: explain questions usually need a clear cause-and-effect link."
    if q.startswith("state") and len(answer.split()) > 45:
        return "Quick check: a 'state' question usually needs a short direct point."
    return None


@app.get("/")
async def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/status")
async def status():
    index_ok = CHROMA_DIR.exists() and any(CHROMA_DIR.iterdir())
    return {
        "index_ready": index_ok,
        "pdf_count": len(list_pdf_files()),
    }


@app.get("/api/models")
async def models():
    installed = fetch_installed_models()
    rows = models_for_ui(installed)
    return {
        "default_model_id": recommended_model_id(installed),
        "models": [
            {
                "id": r["id"],
                "label": r["label"],
                "model": r["model"],
                "blurb": r.get("blurb", ""),
                "installed": r.get("installed", True),
            }
            for r in rows
        ]
    }


@app.post("/api/chat")
async def chat_stream(body: ChatRequest):
    if not body.message.strip():
        raise HTTPException(400, "Empty message")

    history = [{"role": m.role, "content": m.content} for m in body.history]
    enhanced_message = _augment_message(body)

    def event_stream():
        result: dict = {}
        accumulated = ""
        try:
            preview = {
                "type": "preview",
                "content": "Got it — I am mapping the best answer from your notes now.",
            }
            yield f"data: {json.dumps(preview)}\n\n"
            for chunk in stream_answer(
                enhanced_message,
                mode="chat",
                history=history,
                use_rerank=False,
                ollama_model=body.model_id,
                result=result,
            ):
                if len(chunk) > len(accumulated) and chunk.startswith(accumulated[: max(1, len(accumulated) // 2)]):
                    accumulated = chunk
                else:
                    accumulated += chunk
                payload = {
                    "type": "chunk",
                    # Keep chunk path lightweight for faster visible typing.
                    # Full cleanup/formatting happens once at "done".
                    "content": _stream_display(accumulated),
                }
                yield f"data: {json.dumps(payload)}\n\n"

            final = _display_answer(result.get("answer", accumulated))
            note = _self_check_note(body.message, final)
            if note:
                final = f"{final}\n\nNote: {note}"
            done = {
                "type": "done",
                "content": final,
                "sources": result.get("sources", []),
                "confidence": _confidence_label(result, body.message),
            }
            yield f"data: {json.dumps(done)}\n\n"
        except FileNotFoundError as exc:
            err = {"type": "error", "message": str(exc)}
            yield f"data: {json.dumps(err)}\n\n"
        except Exception as exc:
            err = {"type": "error", "message": f"{exc}"}
            yield f"data: {json.dumps(err)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def main():
    import uvicorn

    uvicorn.run(
        "app.web_server:app",
        host="127.0.0.1",
        port=8080,
        reload=False,
    )


if __name__ == "__main__":
    main()
