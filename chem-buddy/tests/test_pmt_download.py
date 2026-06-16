"""Unit tests for PMT download helpers."""

import unittest

from scripts.download_pmt_past_papers import (
    extract_year,
    past_paper_dest,
    topical_dest,
)


class TestPmtDownload(unittest.TestCase):
    def test_extract_year(self):
        self.assertEqual(extract_year("June 2018 (v1) QP.pdf"), 2018)
        self.assertEqual(extract_year("Specimen 2023 (9-1) MS.pdf"), 2023)
        self.assertIsNone(extract_year("Specimen QP.pdf"))

    def test_past_paper_dest_international(self):
        url = (
            "https://pmt.physicsandmathstutor.com/download/Chemistry/GCSE/Past-Papers/"
            "CIE/Paper-2/International/QP/June%202018%20%28v1%29%20QP.pdf"
        )
        dest = past_paper_dest(url)
        self.assertIsNotNone(dest)
        assert dest is not None
        self.assertIn("paper-2", str(dest))
        self.assertIn("international", str(dest))
        self.assertIn("QP", str(dest))

    def test_topical_dest(self):
        url = (
            "https://pmt.physicsandmathstutor.com/download/Chemistry/GCSE/"
            "Topic-Qs/CAIE-IGCSE/3-Stoichiometry/Set-B/3.1 Formulae QP.pdf"
        )
        dest = topical_dest(url, "stoichiometry")
        self.assertIsNotNone(dest)
        assert dest is not None
        self.assertIn("stoichiometry", str(dest))
        self.assertIn("set-b", str(dest).lower())


if __name__ == "__main__":
    unittest.main()
