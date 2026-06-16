"""Tests for practice/mark input parsing."""

import unittest

from src.practice import (
    allows_original_questions,
    excludes_mcq,
    has_mark_scheme,
    is_mark_your_answer_input,
    is_past_paper_question_request,
    is_topical_request,
    parse_mark_input,
    parse_practice_input,
    retrieval_query_text,
    wants_diagram,
    wants_mark_schemes,
    wants_only_mark_schemes,
)


class TestPractice(unittest.TestCase):
    def test_has_mark_scheme(self):
        self.assertTrue(has_mark_scheme("Q1\nMark Scheme:\n- point"))
        self.assertFalse(has_mark_scheme("What is an acid?"))

    def test_parse_practice(self):
        text = "Describe ethene. (2 marks)\nMark Scheme:\n- double bond\n- CnH2n"
        q, ms = parse_practice_input(text)
        self.assertIn("ethene", q)
        self.assertIn("double bond", ms or "")

    def test_parse_mark_input(self):
        text = (
            "Question:\nDescribe a carboxylic acid.\n\n"
            "My answer:\nIt has COOH.\n\n"
            "Mark scheme:\n- hydroxyl\n- carbonyl"
        )
        q, ans, ms = parse_mark_input(text)
        self.assertIn("carboxylic", q)
        self.assertIn("COOH", ans)
        self.assertIn("hydroxyl", ms or "")

    def test_topical_request(self):
        self.assertTrue(is_past_paper_question_request("Give me 5 questions on alkenes"))
        self.assertTrue(
            is_past_paper_question_request("give me 3 past paper questions on acids")
        )
        self.assertFalse(is_past_paper_question_request("What is ethene?"))

    def test_wants_mark_schemes(self):
        self.assertTrue(wants_mark_schemes("give me 3 questions with mark schemes"))
        self.assertTrue(wants_mark_schemes("questions and answers on alkenes"))
        self.assertTrue(wants_mark_schemes("its ms"))
        self.assertFalse(wants_mark_schemes("give me 3 questions on alkenes"))

    def test_follow_up_mark_scheme_request(self):
        self.assertTrue(is_past_paper_question_request("its ms"))
        self.assertTrue(is_past_paper_question_request("ms"))
        self.assertTrue(is_past_paper_question_request("markhing scheme for these"))
        self.assertTrue(wants_only_mark_schemes("its ms"))
        self.assertTrue(wants_only_mark_schemes("ms"))
        self.assertTrue(wants_only_mark_schemes("marking scheme"))
        self.assertTrue(wants_only_mark_schemes("mark scheme for these"))
        self.assertFalse(wants_only_mark_schemes("give me 3 questions with mark schemes"))

    def test_wants_diagram(self):
        self.assertTrue(wants_diagram("show me a diagram of electrolysis"))
        self.assertTrue(wants_diagram("draw the setup"))
        self.assertTrue(wants_diagram("explain with diagram"))
        self.assertFalse(wants_diagram("explain electrolysis"))

    def test_original_questions(self):
        self.assertTrue(allows_original_questions("make your own questions on metals"))
        self.assertFalse(
            is_past_paper_question_request("make your own questions on metals")
        )

    def test_mark_your_answer_detect(self):
        self.assertTrue(is_mark_your_answer_input("Question:\nx\nMy answer:\ny"))

    def test_excludes_mcq(self):
        self.assertTrue(excludes_mcq("give me 3 questions on alkenes, no mcqs"))
        self.assertTrue(excludes_mcq("do not give MCQs please"))
        self.assertTrue(excludes_mcq("not multiple choice questions"))
        self.assertTrue(excludes_mcq("without multiple choice"))
        self.assertTrue(excludes_mcq("avoid mcq"))
        self.assertTrue(excludes_mcq("written questions only on acids"))
        self.assertTrue(excludes_mcq("structured questions only"))
        self.assertTrue(excludes_mcq("long answer only"))
        self.assertFalse(excludes_mcq("give me 3 questions on alkenes"))

    def test_retrieval_query_text(self):
        self.assertEqual(
            retrieval_query_text("give me 3 questions on alkenes, no mcqs"),
            "give me 3 questions on alkenes",
        )
        self.assertEqual(
            retrieval_query_text("do not give MCQs — acids topic"),
            "— acids topic",
        )
        self.assertEqual(
            retrieval_query_text("structured questions only on metals"),
            "on metals",
        )
        self.assertEqual(
            retrieval_query_text("give me past paper questions"),
            "give me past paper questions",
        )


if __name__ == "__main__":
    unittest.main()
