"""Run evaluation questions against the RAG pipeline."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.chain import ask  # noqa: E402

EVAL_FILE = Path(__file__).resolve().parent.parent / "eval" / "questions.json"


def run_simple_eval() -> int:
    """Original quick eval: 10 questions, sources-only pass check."""
    questions = json.loads(EVAL_FILE.read_text(encoding="utf-8"))
    passed = 0
    print("=" * 50)
    print("IGCSE Buddy — Quick Evaluation (10 questions)")
    print("=" * 50)
    print("Tip: For full mock-exam simulation, run:")
    print("  python scripts\\run_mock_eval.py")
    print("  or double-click RUN_MOCK_EVAL.bat")
    print()

    for i, item in enumerate(questions, 1):
        q = item["question"]
        mode = item.get("mode", "exam")
        mark = item.get("mark_style")
        print(f"\n[{i}/{len(questions)}] {q}")
        try:
            result = ask(q, mode=mode, mark_style=mark, history=[])
            answer = result["answer"]
            sources = result["sources"]
            print(f"  Chunks: {result['chunks_used']} | Sources: {len(sources)}")
            print(f"  Answer preview: {answer[:200]}...")
            if sources:
                passed += 1
                print("  OK Retrieved sources")
            else:
                print("  FAIL No sources retrieved")
        except Exception as e:
            print(f"  FAIL Error: {e}")

    print(f"\n{'=' * 50}")
    print(f"Questions with sources: {passed}/{len(questions)}")
    print("For rubric scoring and mock prep simulation, use run_mock_eval.py")
    return 0 if passed >= len(questions) // 2 else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="IGCSE Buddy quick eval")
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Delegate to mock exam simulation eval",
    )
    parser.add_argument("--quick", action="store_true", help="Passed to mock eval")
    args, rest = parser.parse_known_args()

    if args.mock:
        import subprocess

        cmd = [sys.executable, str(Path(__file__).parent / "run_mock_eval.py")]
        if args.quick:
            cmd.append("--quick")
        cmd.extend(rest)
        raise SystemExit(subprocess.call(cmd))

    raise SystemExit(run_simple_eval())


if __name__ == "__main__":
    main()
