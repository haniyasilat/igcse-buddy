"""Run mock-exam study simulation eval."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import CHROMA_DIR  # noqa: E402
from src.eval.runner import DEFAULT_SIMULATION, run_simulation  # noqa: E402


def _index_ready() -> bool:
    return CHROMA_DIR.exists() and any(CHROMA_DIR.iterdir())


def _print_turn(tr) -> None:
    status = "PASS" if tr.passed else "FAIL"
    score = tr.scores.get("overall", 0)
    q = tr.question if len(tr.question) <= 55 else tr.question[:55] + "…"
    print(f"    [{status}] {tr.turn_type}: {q}")
    print(f"           Score {score:.0%} | {tr.latency_ms:.0f}ms")
    if tr.error:
        print(f"           Error: {tr.error}")
    elif not tr.passed:
        for note in tr.scores.get("notes", [])[:2]:
            print(f"           {note}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="IGCSE Buddy — mock exam study simulation eval",
    )
    parser.add_argument(
        "--simulation",
        type=Path,
        default=DEFAULT_SIMULATION,
        help="Path to simulation JSON (default: eval/mock_simulation.json)",
    )
    parser.add_argument(
        "--session",
        type=str,
        default=None,
        help="Run only one session id (e.g. session_electrochemistry)",
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Fast run: first session only",
    )
    parser.add_argument(
        "--judge",
        action="store_true",
        help="Use Ollama LLM judge (slower, 1-5 relevance score per turn)",
    )
    parser.add_argument(
        "--no-rerank",
        action="store_true",
        help="Disable cross-encoder reranking during retrieval",
    )
    args = parser.parse_args()

    print("=" * 60)
    print("IGCSE Buddy — Mock Exam Simulation Eval")
    print("=" * 60)

    if not _index_ready():
        print("\nERROR: Search index not built.")
        print("Close the app, run BUILD_INDEX.bat, wait for SUCCESS, then retry.")
        return 1

    if not args.simulation.exists():
        print(f"\nERROR: Simulation file not found: {args.simulation}")
        return 1

    mode_bits = []
    if args.quick:
        mode_bits.append("quick")
    if args.judge:
        mode_bits.append("LLM judge")
    if args.no_rerank:
        mode_bits.append("no rerank")
    if args.session:
        mode_bits.append(f"session={args.session}")
    print(f"Mode: {', '.join(mode_bits) or 'full simulation'}")
    print(f"Simulation: {args.simulation}")
    print("\nThis simulates a student revising topics before mock exams.")
    print("Each session: warmup → 1-mark → 3-mark → 6-mark → follow-up → drill\n")

    last_session = [None]

    def on_turn(tr) -> None:
        if tr.session_id != last_session[0]:
            last_session[0] = tr.session_id
            print(f"\n--- {tr.session_title} ---")
        _print_turn(tr)

    try:
        result = run_simulation(
            simulation_path=args.simulation,
            session_filter=args.session,
            quick=args.quick,
            use_judge=args.judge,
            use_rerank=not args.no_rerank,
            on_turn=on_turn,
        )
    except Exception as exc:
        print(f"\nFATAL: {exc}")
        return 1

    print("\n" + "=" * 60)
    print("SIMULATION COMPLETE")
    print("=" * 60)
    print(f"Turns passed:  {result.passed_turns}/{result.total_turns}")
    print(f"Overall score: {result.overall_score:.0%}")
    print(f"Grade estimate: {result.grade_estimate}")
    print(f"Duration:      {result.duration_sec:.0f}s")
    print()
    print(f"JSON report: {result.report_json}")
    print(f"MD report:   {result.report_md}")

    for session in result.sessions:
        flag = "OK" if session.passed else "WEAK"
        print(f"  [{flag}] {session.title}: {session.overall_score:.0%}")

    if result.errors:
        print("\nErrors:")
        for e in result.errors:
            print(f"  - {e}")

    return 0 if result.overall_score >= 0.55 and result.passed_turns > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
