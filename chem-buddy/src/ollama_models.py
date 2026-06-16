"""Ollama model presets and installed-model discovery."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from src.config import OLLAMA_BASE_URL, OLLAMA_MODEL

# Presets shown in the UI (user picks speed vs quality)
MODEL_PRESETS: list[dict[str, str]] = [
    {
        "id": "fast",
        "label": "Fast — llama3.2:3b",
        "model": "llama3.2:3b",
        "blurb": "Fastest replies, lighter on your PC. Good for quick practice.",
    },
    {
        "id": "balanced",
        "label": "Balanced — llama3.1:8b",
        "model": "llama3.1:8b",
        "blurb": "Good mix of speed and accuracy. Recommended if Quality is too slow.",
    },
    {
        "id": "quality",
        "label": "Quality — gemma2:9b",
        "model": "gemma2:9b",
        "blurb": "Smartest answers — best for explanations. Pull: ollama pull gemma2:9b (or llama3.1:8b)",
    },
]

# Extra models users may have pulled (shown if installed)
EXTRA_MODELS: list[dict[str, str]] = [
    {
        "id": "mistral",
        "label": "Mistral 7B",
        "model": "mistral:7b",
        "blurb": "Alternative 7B — pull with: ollama pull mistral:7b",
    },
    {
        "id": "gemma",
        "label": "Gemma 2 9B",
        "model": "gemma2:9b",
        "blurb": "Strong small model — pull with: ollama pull gemma2:9b",
    },
    {
        "id": "qwen",
        "label": "Qwen 2.5 7B",
        "model": "qwen2.5:7b",
        "blurb": "Good reasoning — pull with: ollama pull qwen2.5:7b",
    },
]


def default_model_id() -> str:
    env_model = os.getenv("OLLAMA_MODEL", OLLAMA_MODEL)
    for preset in MODEL_PRESETS + EXTRA_MODELS:
        if preset["model"] == env_model:
            return preset["id"]
    return "balanced"


def _is_installed(model: str, installed: list[str]) -> bool:
    if model in installed:
        return True
    base = model.split(":")[0]
    return any(i.startswith(base) for i in installed)


def recommended_model_id(installed: list[str] | None = None) -> str:
    """Prefer Quality → Balanced → Fast based on what is pulled locally."""
    installed = installed if installed is not None else fetch_installed_models()
    for preset_id in ("quality", "balanced", "fast"):
        preset = preset_by_id(preset_id)
        if preset and _is_installed(preset["model"], installed):
            return preset_id
    return default_model_id()


def preset_by_id(model_id: str) -> dict[str, str] | None:
    for preset in MODEL_PRESETS + EXTRA_MODELS:
        if preset["id"] == model_id:
            return preset
    return None


def resolve_model_name(model_id: str | None) -> str:
    if not model_id:
        return os.getenv("OLLAMA_MODEL", OLLAMA_MODEL)
    if model_id.startswith("custom:"):
        return model_id[len("custom:") :]
    preset = preset_by_id(model_id)
    if preset:
        return preset["model"]
    return model_id


def fetch_installed_models(base_url: str | None = None) -> list[str]:
    """Return model names from local Ollama (empty if Ollama is down)."""
    url = (base_url or OLLAMA_BASE_URL).rstrip("/") + "/api/tags"
    try:
        with urllib.request.urlopen(url, timeout=4) as resp:
            data = json.loads(resp.read().decode())
    except (urllib.error.URLError, OSError, json.JSONDecodeError, TimeoutError):
        return []
    names: list[str] = []
    for entry in data.get("models", []):
        name = entry.get("name", "")
        if name:
            names.append(name)
    return names


def models_for_ui(installed: list[str] | None = None) -> list[dict[str, str]]:
    """
    Presets first, then installed extras not already listed.
    Marks whether each model is pulled locally.
    """
    installed = installed if installed is not None else fetch_installed_models()
    installed_set = {n.split(":")[0] for n in installed}
    # also match full names
    for n in installed:
        installed_set.add(n)

    def model_installed(model: str) -> bool:
        return _is_installed(model, installed)

    out: list[dict[str, str]] = []
    seen_models: set[str] = set()
    for preset in MODEL_PRESETS + EXTRA_MODELS:
        m = preset["model"]
        if m in seen_models:
            continue
        seen_models.add(m)
        row = dict(preset)
        row["installed"] = model_installed(m)
        out.append(row)

    for name in sorted(installed):
        if name in seen_models:
            continue
        if any(name.startswith(p["model"].split(":")[0]) for p in MODEL_PRESETS):
            continue
        out.append(
            {
                "id": f"custom:{name}",
                "label": name,
                "model": name,
                "blurb": "Installed on your machine",
                "installed": True,
            }
        )
        seen_models.add(name)

    return out
