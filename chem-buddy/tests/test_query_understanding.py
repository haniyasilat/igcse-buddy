"""Tests for query understanding and retrieval tuning."""

import unittest

from src.config import CHAT_COMPLEX_TOP_K, CHAT_FINAL_TOP_K, FINAL_TOP_K
from src.query_understanding import (
    enhance_retrieval_query,
    is_complex_question,
    retrieval_top_k,
    rule_based_query_expand,
    smart_query_enabled,
)


class TestQueryUnderstanding(unittest.TestCase):
    def test_simple_question_not_complex(self):
        self.assertFalse(is_complex_question("What is ethanol?"))

    def test_explain_is_complex(self):
        self.assertTrue(is_complex_question("Explain why ionic compounds have high melting points."))

    def test_compare_is_complex(self):
        self.assertTrue(is_complex_question("Compare alkanes and alkenes."))

    def test_multi_part_is_complex(self):
        self.assertTrue(is_complex_question("(a) Name the product. (b) State the catalyst."))

    def test_chat_top_k_simple(self):
        self.assertEqual(retrieval_top_k("chat", "What is water?"), CHAT_FINAL_TOP_K)

    def test_chat_top_k_complex(self):
        self.assertEqual(
            retrieval_top_k("chat", "Explain why metals conduct electricity."),
            CHAT_COMPLEX_TOP_K,
        )

    def test_exam_top_k_unchanged(self):
        self.assertEqual(retrieval_top_k("exam", "Explain bonding."), FINAL_TOP_K)

    def test_rule_expand_adds_topic_hints(self):
        expanded = rule_based_query_expand("Tell me about alkanes")
        self.assertIn("alkane", expanded.lower())
        self.assertIn("hydrocarbon", expanded.lower())

    def test_enhance_without_smart_query(self):
        original = smart_query_enabled()
        try:
            import os

            os.environ.pop("SMART_QUERY", None)
            self.assertEqual(enhance_retrieval_query("alkanes"), rule_based_query_expand("alkanes"))
        finally:
            if original:
                import os

                os.environ["SMART_QUERY"] = "1"


if __name__ == "__main__":
    unittest.main()
