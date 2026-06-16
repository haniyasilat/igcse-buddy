"""Tests for multi-question answer formatting in chain."""

import unittest
from unittest.mock import patch

from src.chain import _ask_multiple, _question_label


class TestChainFormat(unittest.TestCase):
    def test_question_label_from_heading(self):
        part = "Question 3 Explain acidity. (2 marks)"
        self.assertEqual(_question_label(part, 1), "Question 3")

    def test_question_label_fallback_index(self):
        self.assertEqual(_question_label("What is ethanol?", 2), "Question 2")

    @patch("src.chain._invoke_prepared")
    @patch("src.chain._prepare_rag")
    def test_multi_answer_no_markdown_headers(self, mock_prepare, mock_invoke):
        mock_prepare.return_value = ("q", [], {"sources": [], "context": ""}, object())
        mock_invoke.return_value = {
            "answer": "Ethanol is an alcohol.",
            "sources": [],
            "chunks_used": 1,
            "grounding_blocked": False,
        }
        result = _ask_multiple(
            ["Question 1 What is ethanol?", "Question 2 What is ethanoic acid?"],
            mode="exam",
            mark_style=None,
            history=[],
            use_rerank=False,
        )
        self.assertNotIn("###", result["answer"])
        self.assertNotIn("---", result["answer"])
        self.assertIn("Question 1", result["answer"])
        self.assertIn("Question 2", result["answer"])


if __name__ == "__main__":
    unittest.main()
