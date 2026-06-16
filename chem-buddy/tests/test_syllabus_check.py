"""Unit tests for syllabus topic detection (stdlib unittest)."""

import unittest

from src.syllabus_check import extract_topic, is_syllabus_check_question


class TestSyllabusDetection(unittest.TestCase):
    def test_detects_syllabus_question(self):
        self.assertTrue(is_syllabus_check_question("Is the Haber process in the current syllabus?"))
        self.assertTrue(is_syllabus_check_question("Is organic chemistry still on the syllabus?"))
        self.assertFalse(is_syllabus_check_question("What is electrolysis?"))

    def test_extracts_topic(self):
        self.assertEqual(
            extract_topic("Is the Haber process in the current syllabus?"),
            "the Haber process",
        )
        self.assertIn("organic", extract_topic("Is organic chemistry still on the syllabus?").lower())


if __name__ == "__main__":
    unittest.main()
