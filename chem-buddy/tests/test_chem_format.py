"""Unit tests for chemical formula display formatting."""

import unittest

from src.chem_format import (
    clean_display_text,
    format_answer_display,
    format_chemical_text,
    strip_inline_sources,
    strip_latex_markup,
    strip_markdown_emphasis,
)


class TestChemFormat(unittest.TestCase):
    def test_alkene_formula(self):
        self.assertIn("C₂H₄", format_chemical_text("Alkenes have formula C2H4."))
        self.assertIn("CₙH₂ₙ", format_chemical_text("General formula CnH2n for alkenes."))

    def test_sulfuric_acid(self):
        self.assertEqual(
            format_chemical_text("H2SO4 is a strong acid."),
            "H₂SO₄ is a strong acid.",
        )

    def test_ion_charge(self):
        self.assertIn("Ca²⁺", format_chemical_text("Calcium ion Ca2+"))

    def test_skips_sources_section(self):
        text = "Answer C2H4.\n\n**Sources**\n- notes.pdf page 2"
        out = format_chemical_text(text)
        self.assertIn("C₂H₄", out.split("**Sources**")[0])
        self.assertIn("page 2", out)

    def test_strip_inline_sources(self):
        text = "Answer here.\n\n**Sources**\n- notes.pdf page 2"
        self.assertEqual(strip_inline_sources(text), "Answer here.")

    def test_clean_display_text(self):
        raw = "### Question 1\n\nEthanol is C2H4.\n\n---\n\n### Question 2\n\nAcidic."
        out = clean_display_text(raw)
        self.assertNotIn("###", out)
        self.assertNotIn("---", out)
        self.assertIn("Question 1", out)
        self.assertIn("Question 2", out)

    def test_strip_markdown_emphasis(self):
        text = "**Score:** *3/6*\n* point one\n* point two"
        out = strip_markdown_emphasis(text)
        self.assertNotIn("*", out)
        self.assertIn("Score:", out)
        self.assertIn("- point one", out)

    def test_strip_latex_markup(self):
        text = "**Potassium** $\\rightarrow$ **Sodium**"
        out = strip_latex_markup(text)
        self.assertNotIn("$", out)
        self.assertNotIn("\\", out)
        self.assertIn("→", out)

    def test_format_answer_display_plain(self):
        raw = (
            "**Reactivity Series**\n"
            "Potassium $\\rightarrow$ Sodium\n"
            "*   **Top Metals:** react fast\n"
        )
        out = format_answer_display(raw)
        self.assertNotIn("*", out)
        self.assertNotIn("$", out)
        self.assertNotIn("\\", out)
        self.assertIn("Reactivity Series", out)
        self.assertIn("Potassium", out)

    def test_format_practice_question_sample(self):
        raw = (
            "**Question 1: The \"Will it React?\" Test (Warm-up)**\n"
            "You have **Magnesium sulfate solution** ($\\text{Mg}^{2+}$ ions).\n"
            "*   **A)** Is Iron more reactive than Magnesium?\n"
            "*   **B)** Will a displacement reaction occur?\n"
        )
        out = format_answer_display(raw)
        self.assertNotIn("*", out)
        self.assertNotIn("$", out)
        self.assertIn("Question 1:", out)
        self.assertIn("- A)", out)


if __name__ == "__main__":
    unittest.main()
