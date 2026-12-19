import unittest

from unittest.mock import Mock

from backend.app.services.analysis.evidence_retriever import (
    EvidenceRetriever,
    cosine_similarity
)


class TestEvidenceRetriever(unittest.TestCase):

    def setUp(self):

        self.embedding_client = Mock()

        self.embedding_client.embed_documents.return_value = [
            [1.0, 0.0, 0.0],
            [0.0, 1.0, 0.0],
            [0.0, 0.0, 1.0]
        ]

        self.embedding_client.embed_queries.return_value = [
            [1.0, 0.0, 0.0],
            [0.0, 1.0, 0.0]
        ]

        self.retriever = EvidenceRetriever(
            embedding_client=self.embedding_client
        )

        self.evidence = [
            {
                "id": "E1",
                "section": "experience",
                "text": "Prepared financial reports"
            },
            {
                "id": "E2",
                "section": "projects",
                "text": "Developed Python APIs"
            },
            {
                "id": "E3",
                "section": "education",
                "text": "Bachelor of Commerce"
            }
        ]

        self.queries = [
            "Financial reporting",
            "Python API development"
        ]

    def test_cosine_similarity(self):

        self.assertAlmostEqual(
            cosine_similarity(
                [1.0, 0.0],
                [1.0, 0.0]
            ),
            1.0
        )

        self.assertAlmostEqual(
            cosine_similarity(
                [1.0, 0.0],
                [0.0, 1.0]
            ),
            0.0
        )

        self.assertAlmostEqual(
            cosine_similarity(
                [1.0, 0.0],
                [-1.0, 0.0]
            ),
            -1.0
        )

    def test_invalid_vectors(self):

        with self.assertRaises(ValueError):

            cosine_similarity(
                [1.0],
                [1.0, 2.0]
            )

        with self.assertRaises(ValueError):

            cosine_similarity(
                [0.0, 0.0],
                [1.0, 0.0]
            )

    def test_correct_evidence_ranking(self):

        results = self.retriever.retrieve(
            self.evidence,
            self.queries,
            top_k=1
        )

        self.assertEqual(
            results[0]["matches"][0]["id"],
            "E1"
        )

        self.assertEqual(
            results[1]["matches"][0]["id"],
            "E2"
        )

        self.assertEqual(
            results[0]["matches"][0]["text"],
            "Prepared financial reports"
        )

        self.embedding_client.embed_documents.assert_called_once()
        self.embedding_client.embed_queries.assert_called_once()

    def test_top_k_limit(self):

        results = self.retriever.retrieve(
            self.evidence,
            self.queries,
            top_k=2
        )

        for result in results:

            self.assertEqual(
                len(result["matches"]),
                2
            )

    def test_empty_evidence(self):

        results = self.retriever.retrieve(
            [],
            self.queries
        )

        for result in results:

            self.assertEqual(
                result["matches"],
                []
            )

        self.embedding_client.embed_documents.assert_not_called()

    def test_duplicate_evidence_ids(self):

        with self.assertRaises(ValueError):

            self.retriever.retrieve(
                [self.evidence[0], self.evidence[0]],
                self.queries
            )

    def test_invalid_queries(self):

        with self.assertRaises(ValueError):

            self.retriever.retrieve(
                self.evidence,
                [""]
            )

    def test_invalid_top_k(self):

        with self.assertRaises(ValueError):

            self.retriever.retrieve(
                self.evidence,
                self.queries,
                top_k=0
            )


if __name__ == "__main__":

    unittest.main()