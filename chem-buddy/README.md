# IGCSE Buddy

**Cambridge IGCSE Chemistry (0620) revision assistant** — hybrid RAG with LangChain, Ollama, Chroma, and Streamlit.

Built as a portfolio project: retrieval, reranking, exam-style answers, citations, and evaluation.

## Features

- **Hybrid search** — BM25 (keywords) + semantic embeddings, merged with RRF
- **Reranking** — cross-encoder rescores top candidates
- **Exam mode** — answers only from your uploaded materials, with enforced grounding checks
- **Chat mode** — materials first, may add brief general explanations
- **Mark formats** — 1-mark, 3-mark, 6-mark exam-style answers
- **Citations** — source file + page number
- **Chat history** — multi-turn conversations
- **Eval suite** — quick smoke test + mock exam simulation with rubric scoring

## Quick start (Windows Command Prompt)

**Easiest — double-click or run once:**

```cmd
cd "C:\Users\hnsil\OneDrive - Middlesex University\IGCSE\igcse-buddy"
RUN_ME_FIRST.bat
```

This will: install packages → pull Ollama model → **download all PMT notes** → build the RAG index.

Then every time you want to study:

```cmd
start.bat
```

Open http://localhost:8501

**Optional:** copy your own Chemistry PDFs into `data\pdfs\` before `RUN_ME_FIRST.bat`, then run `ingest.bat --reset` to re-index.

### Remove duplicate PDFs

If you have many overlapping note files (e.g. shortened PMT names vs full topic PDFs):

```cmd
DEDUPE_PDFS.bat          :: preview only (dry run)
DEDUPE_PDFS_APPLY.bat    :: move duplicates to data\pdfs\_duplicates_removed\
```

### Download official past papers (0620, 2021–2025)

```cmd
DOWNLOAD_PAST_PAPERS.bat
```

Saves Cambridge question papers and mark schemes to `data\pdfs\past-papers\{year}\{session}\`. See `data\pdfs\past-papers\SYLLABUS_NOTES.txt` for how papers align with the 2023–2025 vs 2026–2028 syllabus. Then run `BUILD_INDEX.bat` to include them in search.

## Prerequisites

| Tool | Purpose |
|------|---------|
| Python 3.10+ | Runtime |
| Ollama | Local LLM (`llama3.1:8b`) |
| ~2 GB disk | Embeddings + models (first run downloads) |

```cmd
ollama pull llama3.1:8b
```

## Content & legal notice

| Source | Status |
|--------|--------|
| Official CAIE 0620 syllabus | Auto-downloaded (Cambridge International) |
| Official past papers (2021–2025) | **Auto-download** via `DOWNLOAD_PAST_PAPERS.bat` |
| Your PDFs | You provide |
| Physics & Maths Tutor | **Auto-download** via `download_pmt.bat` (CC BY-NC-ND 4.0) |
| Save My Exams | **Not auto-scraped** (paid). Personal copies only if you subscribe |

**For other students:** This is a study aid, not an official Cambridge product. Include the disclaimer in any public demo.

## Project structure

```
igcse-buddy/
├── app/streamlit_app.py    # Web UI
├── src/
│   ├── ingest.py           # PDF → chunks → Chroma
│   ├── retriever.py        # Hybrid search
│   ├── rerank.py           # Cross-encoder rerank
│   ├── chain.py            # RAG + Ollama + exam grounding
│   ├── grounding.py        # Pre/post-LLM exam-mode checks
│   └── prompts.py          # Exam vs chat prompts
├── src/eval/
│   ├── runner.py           # Mock simulation runner
│   └── scorers.py          # Turn scoring rubrics
├── scripts/
│   ├── dedupe_pdfs.py
│   ├── download_past_papers.py
│   ├── ingest_documents.py
│   ├── run_eval.py
│   └── run_mock_eval.py
├── DEDUPE_PDFS.bat
├── DOWNLOAD_PAST_PAPERS.bat
├── eval/
│   ├── questions.json
│   ├── mock_simulation.json
│   └── reports/            # Eval output (JSON + MD)
└── data/pdfs/              # Your revision PDFs
```

## Evaluation

Simple retrieval smoke test (10 questions):

```cmd
call .venv\Scripts\activate.bat
python scripts\run_eval.py
```

### Exam mode grounding

In **exam mode**, answers are not prompt-only — enforcement runs in `src/chain.py`:

1. **Pre-LLM gate** — if retrieval is weak (no chunks/sources, below `EXAM_MIN_RETRIEVAL_CHUNKS`, or rerank score below `EXAM_MIN_RERANK_SCORE`), the LLM is never called and a fixed refusal is returned.
2. **Post-LLM check** — hallucination red flags and ungrounded answers (no citations and key terms not in context) are replaced with a refusal plus the sources that were found.

Configure thresholds in `src/config.py` (`EXAM_MIN_RETRIEVAL_CHUNKS`, `EXAM_MIN_RERANK_SCORE`).

### Mock exam simulation eval

Simulates a student **one week before mocks**: topic sessions (electrochemistry,
organic, rates, acids, atoms) with warmup → 1-mark → 3-mark → 6-mark →
follow-up (chat history) → drill, plus a mixed mock blitz.

**Double-click:** `RUN_MOCK_EVAL.bat` (runs `--quick` by default)

```cmd
python scripts\run_mock_eval.py                    :: full simulation (~30-60 min)
python scripts\run_mock_eval.py --quick            :: warmup + drills only
python scripts\run_mock_eval.py --session session_electrochemistry
python scripts\run_mock_eval.py --judge            :: add Ollama 1-5 relevance scores
python scripts\run_eval.py --mock --quick          :: delegate to mock eval
```

**Deterministic scoring per turn:** retrieval, topic-aligned sources, keyword
concept coverage, grounding/refusal, citations, mark-format heuristics.

Reports: `eval/reports/mock_eval_YYYYMMDD_HHMMSS.json` and `.md` (session
scores, failed turns, grade estimate).

## Tech stack

- **LangChain** — document pipeline
- **Chroma** — vector database
- **sentence-transformers** — embeddings + reranker
- **rank-bm25** — keyword search
- **Ollama** — local LLM
- **Streamlit** — web interface

## RAG pipeline

```
PDFs → chunk (500 tokens) → embed → Chroma + BM25
Question → hybrid retrieve (20+20) → RRF → rerank → top 5
→ augmented prompt → Ollama → answer + citations
```

## License

Code: MIT (portfolio use).  
Revision PDF content: belongs to respective publishers — use only materials you have rights to.
