# IGCSE Buddy

**Cambridge IGCSE Chemistry (0620) revision assistant** — hybrid RAG with LangChain, Ollama, Chroma, and a modern web chat UI.

## How it works

One chat — no mode picker. Buddy auto-detects what you want:

| You say… | Buddy does… |
|----------|-------------|
| Normal chemistry question | **Chat** — explains using your PDFs |
| “Give me past paper questions on …” | **Past paper** — real questions with citations |
| “ms” / “mark scheme for these” | Mark schemes for questions already given |
| Paste `Question:` + `My answer:` | **Mark** — scores your answer |
| Paste question + `Mark Scheme:` | **Practice** — model answer |
| “Is X on the syllabus?” | **Syllabus check** |

### Features

- Web chat at **http://localhost:8080** (model picker, stop button, thinking phrases)
- In-chat option chips (paper type, marks, no MCQ) — no cluttered sidebar
- Plain English answers (no `*`, LaTeX, or markdown junk)
- Collapsed “Show sources”, confidence badge, study insights
- Typo tolerance (`ms` = mark scheme), no-MCQ when asked, ASCII diagrams on request
- Smarter retrieval + Fast / Balanced / Quality model presets

Optional in `.env`:

```cmd
SMART_QUERY=1
SMART_QUERY_MODEL=llama3.2:3b
```

## Quick start

**First time:**

```cmd
RUN_ME_FIRST.bat
```

**Every session:**

```cmd
START_WEB.bat
```

Open http://localhost:8080 — hard-refresh after updates (`Ctrl+Shift+R`).

## Useful scripts

| File | When |
|------|------|
| `START_WEB.bat` | Daily — open the app |
| `RUN_ME_FIRST.bat` | One-time setup |
| `BUILD_INDEX.bat` | After adding/changing PDFs |
| `DOWNLOAD_PAST_PAPERS.bat` | Fetch official 0620 papers |
| `DOWNLOAD_PMT_PAPERS.bat` | Fetch PMT paper archive |
| `download_pmt.bat` | PMT revision notes only |
| `DEDUPE_PDFS.bat` / `DEDUPE_PDFS_APPLY.bat` | Clean duplicate PDFs |
| `CHECK_STATUS.bat` / `DIAGNOSE.bat` | Troubleshooting |
| `CHECK_SYLLABUS.bat` | CLI syllabus topic check |
| `RUN_EVAL.bat` / `RUN_MOCK_EVAL.bat` | Automated eval (portfolio) |

## Prerequisites

| Tool | Purpose |
|------|---------|
| Python 3.10+ | Runtime |
| Ollama | Local LLM (`llama3.1:8b` recommended) |

```cmd
ollama pull llama3.1:8b
ollama pull gemma2:9b
```

## Content & legal

| Source | How |
|--------|-----|
| CAIE 0620 syllabus | Auto-downloaded |
| Past papers 2021–2025 | `DOWNLOAD_PAST_PAPERS.bat` |
| Your PDFs | `data/pdfs/` |
| PMT | `download_pmt.bat` (CC BY-NC-ND 4.0) |

Study aid only — not an official Cambridge product.

## Project structure

```
chem-buddy/
├── START_WEB.bat           # Launch app
├── app/
│   ├── web_server.py       # FastAPI + streaming
│   └── static/             # Chat UI
├── src/                    # RAG, prompts, retrieval, formatting
├── scripts/                # Download, ingest, eval
├── tests/
└── data/pdfs/              # Revision PDFs
```

Index is stored at `%LOCALAPPDATA%\igcse-buddy\` (not in OneDrive).

## Evaluation

```cmd
python scripts\run_eval.py
RUN_MOCK_EVAL.bat
```

Reports: `eval/reports/`.

## Tech stack

LangChain · Chroma · BM25 · sentence-transformers · Ollama · FastAPI

## License

Code: MIT. PDF content: respective publishers.
