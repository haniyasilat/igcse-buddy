"""Tests for topic filtering."""

import unittest

from langchain_core.documents import Document

from src.retrieval_filters import filter_and_rank_documents
from src.topics import doc_matches_topic, topic_filter_key, topics_from_pdfs


class TestTopics(unittest.TestCase):
    def test_topic_from_filename_match(self):
        meta = {"source_file": "11.7 Carboxylic acids.pdf", "topic": "carboxylic acids"}
        self.assertTrue(doc_matches_topic(meta, "carboxylic"))
        self.assertTrue(doc_matches_topic(meta, "carboxylic acids"))

    def test_topic_filter_key(self):
        self.assertIsNone(topic_filter_key("All topics"))
        self.assertEqual(topic_filter_key("Organic chemistry"), "organic-chemistry")

    def test_filter_prefers_mark_scheme_in_mark_mode(self):
        docs = [
            Document(page_content="qp", metadata={"doc_type": "past_paper", "paper_part": "question_paper"}),
            Document(page_content="ms", metadata={"doc_type": "past_paper", "paper_part": "mark_scheme"}),
        ]
        out = filter_and_rank_documents(docs, mode="mark", topic_key=None, top_k=1)
        self.assertEqual(out[0].metadata["paper_part"], "mark_scheme")

    def test_topics_from_pdfs(self):
        from pathlib import Path

        paths = [Path("11.5 Alkenes.pdf"), Path("pmt/topical/organic-chemistry/set-b.pdf")]
        opts = topics_from_pdfs(paths)
        self.assertIn("All topics", opts[0])


if __name__ == "__main__":
    unittest.main()
