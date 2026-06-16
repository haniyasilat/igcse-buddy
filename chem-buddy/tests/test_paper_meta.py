"""Tests for past-paper citation metadata."""

import unittest

from src.paper_meta import enrich_paper_metadata, paper_citation, session_from_filename


class TestPaperMeta(unittest.TestCase):
    def test_session_from_filename(self):
        self.assertEqual(session_from_filename("June 2023 (v1) QP.pdf"), "June")
        self.assertEqual(session_from_filename("November 2022 MS.pdf"), "November")

    def test_paper_citation(self):
        meta = enrich_paper_metadata(
            {
                "source_file": "June 2023 (v1) QP.pdf",
                "paper": "2",
                "paper_part": "question_paper",
            }
        )
        cite = paper_citation(meta)
        self.assertIn("June", cite)
        self.assertIn("2023", cite)


if __name__ == "__main__":
    unittest.main()
