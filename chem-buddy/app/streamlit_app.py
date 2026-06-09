"""IGCSE Buddy — Streamlit web UI."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st
from src.chain import ask
from src.config import CHROMA_DIR, PDF_DIR, QUALIFICATION, SUBJECT, SYLLABUS_CODE
from src.ingest import list_pdf_files

st.set_page_config(
    page_title="IGCSE Buddy",
    page_icon="🧪",
    layout="wide",
)

DISCLAIMER = """
**Disclaimer:** IGCSE Buddy is a study aid, not an official Cambridge resource.
Always verify answers with your teacher and the official 0620 syllabus.
Answers in **Exam mode** use only your uploaded revision materials.

**Attribution:** Revision notes from [PMT Education](https://www.physicsandmathstutor.com/)
(CC BY-NC-ND 4.0) when PMT PDFs are included.
"""

# --- Sidebar ---
with st.sidebar:
    st.title("🧪 IGCSE Buddy")
    st.caption(f"{QUALIFICATION} {SUBJECT} ({SYLLABUS_CODE})")

    mode = st.radio(
        "Mode",
        options=["exam", "chat"],
        format_func=lambda x: "📝 Exam mode (notes only)" if x == "exam" else "💬 Chat mode",
        help="Exam mode: strict — only your materials. Chat mode: may add general explanations.",
    )

    mark_style = st.selectbox(
        "Answer format",
        options=["auto", "1", "3", "6"],
        format_func=lambda x: {
            "auto": "Auto (from question)",
            "1": "1-mark answer",
            "3": "3-mark answer",
            "6": "6-mark answer",
        }[x],
    )

    use_rerank = st.checkbox("Use reranking", value=True)

    st.divider()
    pdfs = list_pdf_files()
    index_ok = CHROMA_DIR.exists() and any(CHROMA_DIR.iterdir())
    st.markdown(f"**PDFs loaded:** {len(pdfs)}")
    st.markdown(f"**Search index:** {'Ready' if index_ok else 'NOT BUILT'}")
    if not index_ok:
        st.error("Run BUILD_INDEX.bat first (close this app before building).")
    st.caption(f"Index: `{CHROMA_DIR}`")
    for p in pdfs[:8]:
        st.caption(f"• {p.name}")
    if len(pdfs) > 8:
        st.caption(f"… and {len(pdfs) - 8} more")
    st.caption(f"Folder: `{PDF_DIR}`")

    st.divider()
    st.markdown(DISCLAIMER)

# --- Main chat ---
st.header("IGCSE Chemistry Revision")
st.caption("Cambridge 0620 · Hybrid RAG · Ollama · LangChain")

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("sources"):
            with st.expander("Sources"):
                for s in msg["sources"]:
                    st.text(f"{s['file']} — page {s['page']}")

if prompt := st.chat_input("Ask a Chemistry question…"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Searching notes and thinking…"):
            try:
                history = [
                    {"role": m["role"], "content": m["content"]}
                    for m in st.session_state.messages[:-1]
                ]
                result = ask(
                    prompt,
                    mode=mode,
                    mark_style=mark_style if mark_style != "auto" else None,
                    history=history,
                    use_rerank=use_rerank,
                )
                st.markdown(result["answer"])
                if result["sources"]:
                    with st.expander("Sources used"):
                        for s in result["sources"]:
                            st.text(f"📄 {s['file']} — page {s['page']}")
                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": result["answer"],
                        "sources": result["sources"],
                    }
                )
            except FileNotFoundError as e:
                st.error(str(e))
                st.info(
                    "**Fix:** 1) Close this app window (Ctrl+C). "
                    "2) Double-click **BUILD_INDEX.bat**. "
                    "3) Wait for SUCCESS. "
                    "4) Double-click **FIX_AND_START.bat** again. "
                    "Do not just refresh — restart the app."
                )
            except Exception as e:
                st.error(f"Error: {e}")
                st.info("Is Ollama running? Try: `ollama serve` then `ollama pull llama3.1:8b`")
