"""Unit tests for past paper filename parsing."""

import unittest

from scripts.download_past_papers import parse_legacy_0620_filename, parse_paper_filename


class TestPaperParsing(unittest.TestCase):
    def test_modern_filename(self):
        meta = parse_paper_filename("june-2024-question-paper-41.pdf")
        self.assertIsNotNone(meta)
        assert meta is not None
        self.assertEqual(meta["year"], 2024)
        self.assertEqual(meta["doc_type"], "question_paper")

    def test_mark_scheme_filename(self):
        meta = parse_paper_filename("june-2024-mark-scheme-paper-41.pdf")
        self.assertIsNotNone(meta)
        assert meta is not None
        self.assertEqual(meta["doc_type"], "mark_scheme")

    def test_specimen_filename(self):
        meta = parse_paper_filename("595750-2023-specimen-paper-1.pdf")
        self.assertIsNotNone(meta)
        assert meta is not None
        self.assertEqual(meta["session"], "specimen")
        self.assertEqual(meta["doc_type"], "question_paper")

    def test_legacy_filename(self):
        meta = parse_legacy_0620_filename("0620_s18_qp_12.pdf")
        self.assertIsNotNone(meta)
        assert meta is not None
        self.assertEqual(meta["year"], 2018)
        self.assertEqual(meta["session"], "may-june")
        self.assertEqual(meta["paper"], "12")

    def test_legacy_mark_scheme(self):
        meta = parse_legacy_0620_filename("0620_w19_ms_21.pdf")
        self.assertIsNotNone(meta)
        assert meta is not None
        self.assertEqual(meta["year"], 2019)
        self.assertEqual(meta["doc_type"], "mark_scheme")


if __name__ == "__main__":
    unittest.main()
