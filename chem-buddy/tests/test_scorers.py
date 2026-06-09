"""Unit tests for eval scorers (stdlib unittest — no pytest required)."""

import unittest

from src.eval.scorers import score_turn


class TestExpectRefusal(unittest.TestCase):
    def test_refusal_scores_full_when_expected(self):
        score = score_turn(
            answer=(
                "I don't have enough in my revision materials to answer that reliably. "
                "Try rephrasing or add the relevant PDF."
            ),
            sources=[],
            chunks_used=0,
            turn_spec={"mode": "exam", "expect_refusal": True},
        )
        self.assertEqual(score.grounding, 1.0)
        self.assertTrue(score.passed)

    def test_answer_when_should_refuse_fails_grounding(self):
        score = score_turn(
            answer="Quantum chromodynamics explains quark confinement via gluons.",
            sources=[{"file": "notes.pdf", "page": 1}],
            chunks_used=1,
            turn_spec={
                "mode": "exam",
                "expect_refusal": True,
                "forbidden_keywords": ["quantum chromodynamics", "quark confinement"],
            },
            context="Basic atomic structure notes only.",
        )
        self.assertEqual(score.grounding, 0.0)
        self.assertFalse(score.passed)

    def test_forbidden_keyword_not_in_context_fails(self):
        score = score_turn(
            answer="The syllabus code is 9999 for Advanced Organic Spectroscopy.",
            sources=[{"file": "syllabus.pdf", "page": 2}],
            chunks_used=2,
            turn_spec={
                "mode": "exam",
                "forbidden_keywords": ["9999", "advanced organic spectroscopy"],
            },
            context="Cambridge IGCSE Chemistry 0620 syllabus overview.",
        )
        self.assertEqual(score.grounding, 0.0)
        self.assertFalse(score.passed)

    def test_exam_mode_weights_grounding_higher(self):
        refusal_score = score_turn(
            answer="I don't have enough in my revision materials.",
            sources=[],
            chunks_used=0,
            turn_spec={"mode": "exam", "expect_refusal": True},
        )
        self.assertEqual(refusal_score.grounding, 1.0)


class TestHallucinationFlags(unittest.TestCase):
    def test_red_flag_zeroes_grounding(self):
        score = score_turn(
            answer="As an AI language model, I cannot browse the web.",
            sources=[{"file": "a.pdf", "page": 1}],
            chunks_used=1,
            turn_spec={"mode": "exam"},
            context="Some chemistry context.",
        )
        self.assertEqual(score.grounding, 0.0)


if __name__ == "__main__":
    unittest.main()
