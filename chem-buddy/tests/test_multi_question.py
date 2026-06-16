"""Unit tests for numbered question splitting."""

import unittest

from src.multi_question import split_numbered_questions


class TestMultiQuestion(unittest.TestCase):
    def test_single_question_unchanged(self):
        text = "Question 1 Describe the structure of a carboxylic acid. (3 marks)"
        self.assertEqual(split_numbered_questions(text), [text])

    def test_splits_numbered_questions(self):
        text = """Here are five questions:

Question 1 Describe the general structure of a carboxylic acid. (3 marks)

Mark Scheme:
- hydroxyl group

Question 2 State the general formula for carboxylic acids. (1 mark)

Mark Scheme:
- CnH2n+1COOH

Question 3 Explain why ethanoic acid is acidic. (2 marks)"""
        parts = split_numbered_questions(text)
        self.assertEqual(len(parts), 3)
        self.assertIn("Here are five questions", parts[0])
        self.assertIn("Question 1", parts[0])
        self.assertIn("hydroxyl group", parts[0])
        self.assertIn("Question 2", parts[1])
        self.assertIn("CnH2n+1COOH", parts[1])
        self.assertIn("Question 3", parts[2])

    def test_q_prefix(self):
        text = "Q1 What is ethanol?\n\nQ2 What is ethanoic acid?"
        parts = split_numbered_questions(text)
        self.assertEqual(len(parts), 2)
        self.assertTrue(parts[0].startswith("Q1"))
        self.assertTrue(parts[1].startswith("Q2"))

    def test_empty_text(self):
        self.assertEqual(split_numbered_questions(""), [])
        self.assertEqual(split_numbered_questions("   "), [])


if __name__ == "__main__":
    unittest.main()
