"""Tests for progress tracking."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src import progress as prog


class TestProgress(unittest.TestCase):
    def test_record_and_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "progress.json"
            with mock.patch.object(prog, "PROGRESS_FILE", path):
                prog.record_attempt(
                    topic="organic",
                    mode="mark",
                    score=2,
                    max_score=3,
                    question_preview="alkenes",
                )
                summary = prog.get_summary()
                self.assertEqual(summary["attempts"], 1)
                self.assertIn("organic", summary["topic_averages"])


if __name__ == "__main__":
    unittest.main()
