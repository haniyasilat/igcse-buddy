"""Local progress tracking for revision sessions."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from src.config import LOCAL_DATA

PROGRESS_FILE = LOCAL_DATA / "progress.json"


def _load() -> dict:
    if not PROGRESS_FILE.exists():
        return {"attempts": [], "topics": {}}
    try:
        return json.loads(PROGRESS_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"attempts": [], "topics": {}}


def _save(data: dict) -> None:
    PROGRESS_FILE.parent.mkdir(parents=True, exist_ok=True)
    PROGRESS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def record_attempt(
    *,
    topic: str | None,
    mode: str,
    score: float | None = None,
    max_score: float | None = None,
    question_preview: str = "",
) -> None:
    data = _load()
    entry = {
        "at": datetime.now(timezone.utc).isoformat(),
        "topic": topic or "general",
        "mode": mode,
        "score": score,
        "max_score": max_score,
        "question": (question_preview or "")[:120],
    }
    data["attempts"].append(entry)
    data["attempts"] = data["attempts"][-200:]

    if score is not None and max_score and max_score > 0:
        key = topic or "general"
        topics = data.setdefault("topics", {})
        bucket = topics.setdefault(key, {"total": 0.0, "count": 0})
        bucket["total"] += score / max_score
        bucket["count"] += 1

    _save(data)


def get_summary() -> dict:
    data = _load()
    topics = data.get("topics", {})
    averages = {
        k: round(v["total"] / v["count"], 2) if v.get("count") else None
        for k, v in topics.items()
    }
    weak = sorted(
        (k for k, avg in averages.items() if avg is not None and avg < 0.6),
        key=lambda k: averages[k] or 0,
    )
    return {
        "attempts": len(data.get("attempts", [])),
        "topic_averages": averages,
        "weak_topics": weak[:5],
    }
