"""Mock-exam study simulation runner."""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.chain import ask, get_llm
from src.eval.scorers import TurnScore, score_turn

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_SIMULATION = PROJECT_ROOT / "eval" / "mock_simulation.json"
REPORTS_DIR = PROJECT_ROOT / "eval" / "reports"


@dataclass
class TurnResult:
    session_id: str
    session_title: str
    turn_id: str
    turn_type: str
    turn_index: int
    question: str
    mode: str
    mark_style: str | None
    answer: str
    sources: list[dict]
    chunks_used: int
    latency_ms: float
    scores: dict[str, Any]
    judge_score: float | None = None
    judge_notes: str = ""
    error: str | None = None
    passed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SessionResult:
    session_id: str
    title: str
    topic: str
    priority: str
    turns: list[TurnResult] = field(default_factory=list)
    overall_score: float = 0.0
    pass_rate: float = 0.0
    passed: bool = False

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["turns"] = [t.to_dict() for t in self.turns]
        return data


@dataclass
class SimulationResult:
    simulation_name: str
    started_at: str
    finished_at: str
    duration_sec: float
    sessions: list[SessionResult] = field(default_factory=list)
    total_turns: int = 0
    passed_turns: int = 0
    overall_score: float = 0.0
    grade_estimate: str = ""
    report_json: str = ""
    report_md: str = ""
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["sessions"] = [s.to_dict() for s in self.sessions]
        return data


def _grade_estimate(score: float) -> str:
    if score >= 0.85:
        return "Grade 8-9 (strong mock readiness)"
    if score >= 0.75:
        return "Grade 7 (good — polish weak sessions)"
    if score >= 0.65:
        return "Grade 5-6 (passable — more topic focus needed)"
    if score >= 0.50:
        return "Grade 4-5 (below target — revisit weak topics)"
    return "Grade 3-4 (significant gaps — rebuild index & re-study)"


def _llm_judge(question: str, answer: str, topic: str) -> tuple[float | None, str]:
    """Optional 1-5 relevance score from Ollama."""
    prompt = f"""You are grading an IGCSE Chemistry tutor response for mock exam prep.

Topic: {topic}
Student question: {question}

Tutor answer:
{answer[:2000]}

Rate RELEVANCE and SYLLABUS ACCURACY from 1 (poor) to 5 (excellent).
Reply in exactly two lines:
SCORE: <number 1-5>
REASON: <one short sentence>"""
    try:
        response = get_llm().invoke(prompt)
        text = response.content if hasattr(response, "content") else str(response)
        score_line = next((ln for ln in text.splitlines() if "SCORE:" in ln.upper()), "")
        digits = "".join(c for c in score_line if c.isdigit() or c == ".")
        score = float(digits) if digits else None
        if score is not None:
            score = max(1.0, min(5.0, score))
        reason_line = next((ln for ln in text.splitlines() if "REASON:" in ln.upper()), "")
        reason = reason_line.split(":", 1)[-1].strip() if reason_line else text[:120]
        return score, reason
    except Exception as exc:
        return None, f"Judge unavailable: {exc}"


def _filter_sessions(sessions: list[dict], quick: bool) -> list[dict]:
    if quick:
        return sessions[:1]
    return sessions


def _merge_topic_patterns(session: dict, turn: dict) -> list[str]:
    patterns = list(session.get("topic_source_patterns", []))
    extra = turn.get("topic_source_patterns")
    if extra:
        patterns.extend(extra)
    return patterns


def _run_turn(
    *,
    session: dict,
    turn: dict,
    turn_index: int,
    history: list[dict],
    use_rerank: bool,
    use_judge: bool,
) -> TurnResult:
    turn_spec = dict(turn)
    turn_spec["topic_source_patterns"] = _merge_topic_patterns(session, turn)

    question = turn["question"]
    mode = turn.get("mode", "exam")
    mark_style = turn.get("mark_style")

    start = time.perf_counter()
    error = None
    answer = ""
    sources: list[dict] = []
    chunks_used = 0
    judge_score = None
    judge_notes = ""

    result: dict = {}
    try:
        result = ask(
            question,
            mode=mode,
            mark_style=mark_style if mark_style != "auto" else None,
            history=history if turn.get("depends_on_history") else [],
            use_rerank=use_rerank,
        )
        answer = result.get("answer", "")
        sources = result.get("sources", [])
        chunks_used = int(result.get("chunks_used", 0))
    except Exception as exc:
        error = str(exc)
        answer = ""

    latency_ms = (time.perf_counter() - start) * 1000

    if error:
        scores = TurnScore(overall=0.0, passed=False, notes=[error])
    else:
        scores = score_turn(
            answer=answer,
            sources=sources,
            chunks_used=chunks_used,
            turn_spec=turn_spec,
            context=result.get("context", result.get("context_preview", "")),
            grounding_blocked=bool(result.get("grounding_blocked", False)),
        )

    if use_judge and not error and not turn.get("expect_refusal"):
        judge_score, judge_notes = _llm_judge(question, answer, session.get("topic", ""))

    return TurnResult(
        session_id=session["id"],
        session_title=session.get("title", session["id"]),
        turn_id=turn.get("id", f"turn_{turn_index}"),
        turn_type=turn.get("type", "unknown"),
        turn_index=turn_index,
        question=question,
        mode=mode,
        mark_style=mark_style,
        answer=answer,
        sources=sources,
        chunks_used=chunks_used,
        latency_ms=round(latency_ms, 1),
        scores=scores.to_dict(),
        judge_score=judge_score,
        judge_notes=judge_notes,
        error=error,
        passed=scores.passed and error is None,
    )


def _run_session(
    session: dict,
    *,
    quick: bool,
    use_rerank: bool,
    use_judge: bool,
    on_turn=None,
) -> SessionResult:
    turns_spec = session.get("turns", [])
    history: list[dict] = []
    turn_results: list[TurnResult] = []

    for idx, turn in enumerate(turns_spec, 1):
        tr = _run_turn(
            session=session,
            turn=turn,
            turn_index=idx,
            history=history,
            use_rerank=use_rerank,
            use_judge=use_judge,
        )
        turn_results.append(tr)
        if on_turn:
            on_turn(tr)

        history.append({"role": "user", "content": turn["question"]})
        if tr.answer and not tr.error:
            history.append({"role": "assistant", "content": tr.answer})

    scored = [t for t in turn_results if t.error is None]
    overall = sum(t.scores["overall"] for t in scored) / len(scored) if scored else 0.0
    passed_count = sum(1 for t in turn_results if t.passed)
    pass_rate = passed_count / len(turn_results) if turn_results else 0.0

    return SessionResult(
        session_id=session["id"],
        title=session.get("title", session["id"]),
        topic=session.get("topic", ""),
        priority=session.get("priority", "medium"),
        turns=turn_results,
        overall_score=round(overall, 3),
        pass_rate=round(pass_rate, 3),
        passed=pass_rate >= 0.65,
    )


def _write_markdown_report(result: SimulationResult) -> str:
    lines = [
        f"# Mock Exam Simulation Report",
        "",
        f"**Simulation:** {result.simulation_name}",
        f"**Started:** {result.started_at}",
        f"**Finished:** {result.finished_at}",
        f"**Duration:** {result.duration_sec:.0f}s",
        "",
        "## Overall",
        "",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| Turns | {result.passed_turns}/{result.total_turns} passed |",
        f"| Score | **{result.overall_score:.0%}** |",
        f"| Grade estimate | {result.grade_estimate} |",
        "",
    ]

    if result.errors:
        lines.extend(["## Errors", ""] + [f"- {e}" for e in result.errors], [""])

    lines.append("## Sessions")
    lines.append("")
    for session in result.sessions:
        status = "PASS" if session.passed else "NEEDS WORK"
        lines.append(f"### {session.title} — {status}")
        lines.append("")
        lines.append(
            f"Topic: {session.topic} | Priority: {session.priority} | "
            f"Score: {session.overall_score:.0%} | Pass rate: {session.pass_rate:.0%}"
        )
        lines.append("")
        lines.append("| Turn | Type | Score | Pass | Latency |")
        lines.append("|------|------|-------|------|---------|")
        for t in session.turns:
            sc = t.scores.get("overall", 0)
            ok = "yes" if t.passed else "no"
            q_short = t.question[:50] + ("…" if len(t.question) > 50 else "")
            lines.append(
                f"| {q_short} | {t.turn_type} | {sc:.0%} | {ok} | {t.latency_ms:.0f}ms |"
            )
        lines.append("")

        failed = [t for t in session.turns if not t.passed]
        if failed:
            lines.append("**Failed / weak turns:**")
            lines.append("")
            for t in failed:
                lines.append(f"- **{t.turn_id}** ({t.turn_type}): {t.question}")
                if t.error:
                    lines.append(f"  - Error: `{t.error}`")
                for note in t.scores.get("notes", [])[:4]:
                    lines.append(f"  - {note}")
                if t.judge_notes:
                    lines.append(f"  - Judge: {t.judge_notes}")
                lines.append("")

    lines.extend(
        [
            "## Recommendations",
            "",
            _recommendations(result),
            "",
            "---",
            "*Generated by IGCSE Buddy mock exam simulation eval*",
        ]
    )
    return "\n".join(lines)


def _recommendations(result: SimulationResult) -> str:
    weak = [s for s in result.sessions if not s.passed]
    if not weak and result.overall_score >= 0.75:
        return (
            "- Strong mock readiness across simulated sessions.\n"
            "- Run a full blitz with `--judge` occasionally for qualitative checks.\n"
            "- Practice timed past papers alongside the app."
        )
    tips = []
    for s in weak:
        tips.append(f"- Re-study **{s.topic}** (scored {s.overall_score:.0%}).")
    if result.overall_score < 0.65:
        tips.append("- Re-run `BUILD_INDEX.bat` if many turns show retrieval failures.")
        tips.append("- Check Ollama is running (`ollama serve`) for answer generation.")
    tips.append("- Re-run eval after adding missing PDFs to `data/pdfs/`.")
    return "\n".join(tips)


def run_simulation(
    *,
    simulation_path: Path | None = None,
    session_filter: str | None = None,
    quick: bool = False,
    use_judge: bool = False,
    use_rerank: bool = True,
    on_turn=None,
) -> SimulationResult:
    """Run full mock-exam study simulation and write reports."""
    path = simulation_path or DEFAULT_SIMULATION
    data = json.loads(path.read_text(encoding="utf-8"))
    sim_meta = data.get("simulation", {})
    sessions = data.get("sessions", [])

    if session_filter:
        sessions = [s for s in sessions if s.get("id") == session_filter]
        if not sessions:
            raise ValueError(f"Session not found: {session_filter}")
    elif quick:
        sessions = _filter_sessions(sessions, quick=True)

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    started = datetime.now(timezone.utc)
    t0 = time.perf_counter()
    errors: list[str] = []
    session_results: list[SessionResult] = []

    for session in sessions:
        try:
            sr = _run_session(
                session,
                quick=quick,
                use_rerank=use_rerank,
                use_judge=use_judge,
                on_turn=on_turn,
            )
            session_results.append(sr)
        except Exception as exc:
            errors.append(f"Session {session.get('id')}: {exc}")

    finished = datetime.now(timezone.utc)
    duration = time.perf_counter() - t0

    all_turns = [t for s in session_results for t in s.turns]
    scored_turns = [t for t in all_turns if t.error is None]
    overall = (
        sum(t.scores["overall"] for t in scored_turns) / len(scored_turns)
        if scored_turns
        else 0.0
    )
    passed_turns = sum(1 for t in all_turns if t.passed)

    stamp = started.strftime("%Y%m%d_%H%M%S")
    json_path = REPORTS_DIR / f"mock_eval_{stamp}.json"
    md_path = REPORTS_DIR / f"mock_eval_{stamp}.md"

    result = SimulationResult(
        simulation_name=sim_meta.get("name", "Mock simulation"),
        started_at=started.isoformat(),
        finished_at=finished.isoformat(),
        duration_sec=round(duration, 1),
        sessions=session_results,
        total_turns=len(all_turns),
        passed_turns=passed_turns,
        overall_score=round(overall, 3),
        grade_estimate=_grade_estimate(overall),
        report_json=str(json_path),
        report_md=str(md_path),
        errors=errors,
    )

    json_path.write_text(json.dumps(result.to_dict(), indent=2), encoding="utf-8")
    md_path.write_text(_write_markdown_report(result), encoding="utf-8")

    return result
