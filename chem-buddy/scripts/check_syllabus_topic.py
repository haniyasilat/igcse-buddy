"""CLI: check if a topic is on the current 0620 syllabus (2026-2028)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.syllabus_check import check_syllabus_topic, extract_topic  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check whether a topic is on the current Cambridge 0620 syllabus.",
    )
    parser.add_argument(
        "topic",
        nargs="?",
        help='Topic or full question, e.g. "Haber process" or "Is organic chemistry on the syllabus?"',
    )
    args = parser.parse_args()

    if not args.topic:
        parser.print_help()
        return 1

    question = args.topic
    if "syllabus" not in question.lower():
        question = f"Is {question} in the current syllabus?"

    print(f"Checking: {extract_topic(question)}\n")
    result = check_syllabus_topic(question)
    print(result["answer"])
    if result.get("sources"):
        print("\nSources:")
        for s in result["sources"]:
            print(f"  - {s['file']} (page {s['page']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
