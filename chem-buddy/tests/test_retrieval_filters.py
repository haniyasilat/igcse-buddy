"""Tests for retrieval filter helpers."""

import unittest

from langchain_core.documents import Document

from src.retrieval_filters import filter_and_rank_documents, is_mcq_document


class TestIsMcqDocument(unittest.TestCase):
    def test_paper_part_mcq(self):
        doc = Document(page_content="q", metadata={"paper_part": "mcq"})
        self.assertTrue(is_mcq_document(doc))

    def test_paper_number_one(self):
        doc = Document(
            page_content="q",
            metadata={"paper_part": "question_paper", "paper": "1"},
        )
        self.assertTrue(is_mcq_document(doc))

    def test_paper_number_eleven(self):
        doc = Document(
            page_content="q",
            metadata={"paper_part": "question_paper", "paper": "11"},
        )
        self.assertTrue(is_mcq_document(doc))

    def test_paper_one_in_source_path(self):
        doc = Document(
            page_content="q",
            metadata={
                "paper_part": "question_paper",
                "source": "data/pdfs/past-papers/pmt/paper-1/international/QP/June 2023 QP.pdf",
            },
        )
        self.assertTrue(is_mcq_document(doc))

    def test_structured_paper_not_mcq(self):
        doc = Document(
            page_content="q",
            metadata={
                "paper_part": "question_paper",
                "paper": "21",
                "source": "data/pdfs/past-papers/2024/may-june/0620_mayjune_2024_p21_question-paper.pdf",
            },
        )
        self.assertFalse(is_mcq_document(doc))

    def test_filter_excludes_mcq(self):
        docs = [
            Document(
                page_content="mcq",
                metadata={
                    "doc_type": "past_paper",
                    "paper_part": "question_paper",
                    "paper": "11",
                },
            ),
            Document(
                page_content="structured",
                metadata={
                    "doc_type": "past_paper",
                    "paper_part": "question_paper",
                    "paper": "21",
                },
            ),
        ]
        out = filter_and_rank_documents(
            docs, mode="past_paper", topic_key=None, top_k=2, exclude_mcq=True
        )
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0].page_content, "structured")

    def test_filter_prefers_paper_2_4_6(self):
        docs = [
            Document(
                page_content="other",
                metadata={
                    "doc_type": "past_paper",
                    "paper_part": "question_paper",
                    "paper": "3",
                },
            ),
            Document(
                page_content="p2",
                metadata={
                    "doc_type": "past_paper",
                    "paper_part": "question_paper",
                    "paper": "21",
                },
            ),
        ]
        out = filter_and_rank_documents(
            docs, mode="past_paper", topic_key=None, top_k=1, exclude_mcq=True
        )
        self.assertEqual(out[0].page_content, "p2")


if __name__ == "__main__":
    unittest.main()
