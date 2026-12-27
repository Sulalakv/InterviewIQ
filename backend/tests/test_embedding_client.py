import json
import unittest

from unittest.mock import Mock, patch
from urllib.error import URLError

from backend.app.services.analysis.embedding_client import EmbeddingClient
from backend.app.services.analysis.ollama_client import OllamaError


class TestEmbeddingClient(unittest.TestCase):

    def setUp(self):

        self.client = EmbeddingClient(
            expected_dimensions=3
        )

    def mock_response(self, mock_open, data):

        response = (
            mock_open.return_value
            .__enter__.return_value
        )

        response.read.return_value = (
            json.dumps(data).encode("utf-8")
        )

    def test_document_embeddings(self):

        with patch.object(
            self.client._opener,
            "open"
        ) as mock_open:

            self.mock_response(
                mock_open,
                {
                    "embeddings": [
                        [0.1, 0.2, 0.3],
                        [0.4, 0.5, 0.6]
                    ]
                }
            )

            result = self.client.embed_documents(
                ["Python", "Accounting"]
            )

            self.assertEqual(len(result), 2)
            self.assertEqual(len(result[0]), 3)

            request = mock_open.call_args.args[0]

            payload = json.loads(
                request.data.decode("utf-8")
            )

            self.assertEqual(
                payload["input"],
                [
                    "search_document: Python",
                    "search_document: Accounting"
                ]
            )

    def test_query_embedding(self):

        with patch.object(
            self.client._opener,
            "open"
        ) as mock_open:

            self.mock_response(
                mock_open,
                {"embeddings": [[0.1, 0.2, 0.3]]}
            )

            result = self.client.embed_query(
                "Backend development"
            )

            self.assertEqual(
                result,
                [0.1, 0.2, 0.3]
            )

            request = mock_open.call_args.args[0]

            payload = json.loads(
                request.data.decode("utf-8")
            )

            self.assertEqual(
                payload["input"],
                ["search_query: Backend development"]
            )

    def test_invalid_embedding_count(self):

        with patch.object(
            self.client._opener,
            "open"
        ) as mock_open:

            self.mock_response(
                mock_open,
                {"embeddings": []}
            )

            with self.assertRaises(OllamaError):

                self.client.embed_query("Python")

    def test_invalid_dimensions(self):

        with patch.object(
            self.client._opener,
            "open"
        ) as mock_open:

            self.mock_response(
                mock_open,
                {"embeddings": [[0.1, 0.2]]}
            )

            with self.assertRaises(OllamaError):

                self.client.embed_query("Python")

    def test_invalid_vector_values(self):

        for invalid_value in (
            "invalid",
            True,
            float("nan"),
            float("inf")
        ):

            with self.subTest(value=invalid_value):

                with patch.object(
                    self.client._opener,
                    "open"
                ) as mock_open:

                    self.mock_response(
                        mock_open,
                        {
                            "embeddings": [
                                [0.1, invalid_value, 0.3]
                            ]
                        }
                    )

                    with self.assertRaises(OllamaError):

                        self.client.embed_query("Python")

    def test_zero_vector(self):

        with patch.object(
            self.client._opener,
            "open"
        ) as mock_open:

            self.mock_response(
                mock_open,
                {"embeddings": [[0, 0, 0]]}
            )

            with self.assertRaises(OllamaError):

                self.client.embed_query("Python")

    def test_invalid_input(self):

        with patch.object(
            self.client._opener,
            "open"
        ) as mock_open:

            for invalid_input in ([], [""], [123]):

                with self.subTest(value=invalid_input):

                    with self.assertRaises(ValueError):

                        self.client.embed_documents(
                            invalid_input
                        )

            mock_open.assert_not_called()

    def test_ollama_unavailable(self):

        with patch.object(
            self.client._opener,
            "open",
            side_effect=URLError("Connection refused")
        ):

            with self.assertRaises(OllamaError):

                self.client.embed_query("Python")

    def test_invalid_json_response(self):

        with patch.object(
            self.client._opener,
            "open"
        ) as mock_open:

            response = (
                mock_open.return_value
                .__enter__.return_value
            )

            response.read.return_value = b"invalid json"

            with self.assertRaises(OllamaError):

                self.client.embed_query("Python")


class TestExactBatchEmbeddingCache(unittest.TestCase):
    def setUp(self):
        EmbeddingClient._cache.clear()
        self.addCleanup(EmbeddingClient._cache.clear)
        self.digest = "a" * 64
        self.version = "0.14.0"
        self.calls = []
        self.identity_available = True
        self.invalid = False

    def make_client(self, scope=(1, 10, 20)):
        client = EmbeddingClient(expected_dimensions=3)
        def open_request(request, **kwargs):
            url = request.full_url
            if url.endswith("/api/version"):
                data = {"version": self.version}
            elif url.endswith("/api/tags"):
                data = {"models": [{"name": client.model, "digest": self.digest}]}
                if not self.identity_available:
                    data = {"models": []}
            else:
                payload = json.loads(request.data.decode("utf-8"))
                self.calls.append(payload)
                # Deterministic distinct test vectors, dependent on exact input.
                data = {"embeddings": [
                    [float(len(text)), 1.0, float(sum(ord(c) for c in text) % 31)]
                    for text in payload["input"]
                ]}
                if self.invalid:
                    data["embeddings"][0] = [0, 0, 0]
            response = Mock()
            response.read.return_value = json.dumps(data).encode()
            response.__enter__ = lambda _: response
            response.__exit__ = lambda *_: False
            return response
        client._opener = Mock()
        client._opener.open.side_effect = open_request
        client.begin_match(scope)
        return client

    def test_exact_document_reuse_across_jobs_preserves_vectors_and_order(self):
        first = self.make_client()
        expected = first.embed_documents(["skills: Python", "education: B.Sc."])
        second = self.make_client((1, 10, 21))
        actual = second.embed_documents(["skills: Python", "education: B.Sc."])
        self.assertEqual(actual, expected)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(second.cache_stats["document_hits"], 1)
        # Callers cannot mutate shared cached vectors.
        actual[0][0] = 9999
        self.assertEqual(second.embed_documents(["skills: Python", "education: B.Sc."]), expected)
        original_payload = self.calls[0]
        self.assertEqual(original_payload["keep_alive"], "0s")
        self.assertFalse(original_payload["truncate"])

    def test_query_reuse_across_resumes_within_same_job(self):
        first = self.make_client()
        first.embed_queries(["Python", "SQL"])
        second = self.make_client((1, 11, 20))
        self.assertEqual(second.embed_queries(["Python", "SQL"]),
                         first.embed_queries(["Python", "SQL"]))
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(second.cache_stats["query_hits"], 1)
        # Different job even with identical text cannot read this cache.
        self.make_client((1, 11, 21)).embed_queries(["Python", "SQL"])
        self.assertEqual(len(self.calls), 2)

    def test_user_and_resume_isolation(self):
        self.make_client((1, 10, 20)).embed_documents(["Same text"])
        self.make_client((2, 10, 20)).embed_documents(["Same text"])
        self.make_client((1, 11, 20)).embed_documents(["Same text"])
        self.assertEqual(len(self.calls), 3)

    def test_changed_content_order_and_prefix_do_not_reuse(self):
        client = self.make_client()
        client.embed_documents(["Python", "SQL"])
        client.embed_documents(["SQL", "Python"])
        client.embed_documents(["Python", "SQLAlchemy"])
        client.embed_queries(["Python", "SQL"])
        self.assertEqual(len(self.calls), 4)

    def test_digest_and_runtime_version_invalidate(self):
        self.make_client().embed_documents(["Python"])
        self.digest = "b" * 64
        self.make_client().embed_documents(["Python"])
        self.version = "0.15.0"
        self.make_client().embed_documents(["Python"])
        self.assertEqual(len(self.calls), 3)

    def test_missing_identity_bypasses_even_existing_cache(self):
        self.make_client().embed_documents(["Python"])
        self.identity_available = False
        client = self.make_client()
        client.embed_documents(["Python"])
        client.embed_documents(["Python"])
        self.assertEqual(len(self.calls), 3)
        self.assertFalse(client.cache_stats["identity_verified"])

    def test_unscoped_client_does_not_read_or_write_cache(self):
        self.make_client().embed_documents(["Python"])
        unscoped = self.make_client(None)
        unscoped.embed_documents(["Python"])
        unscoped.embed_documents(["Python"])
        self.assertEqual(len(self.calls), 3)

    def test_invalid_embedding_never_cached(self):
        client = self.make_client()
        self.invalid = True
        with self.assertRaises(OllamaError):
            client.embed_documents(["Python"])
        self.invalid = False
        client.embed_documents(["Python"])
        client.embed_documents(["Python"])
        self.assertEqual(len(self.calls), 2)

    def test_expiring_and_bounded_cache(self):
        client = self.make_client()
        with patch.object(EmbeddingClient, "CACHE_MAX_BATCHES", 1):
            client.embed_documents(["Python"])
            client.embed_documents(["SQL"])
            client.embed_documents(["Python"])
            self.assertEqual(len(self.calls), 3)
        with patch.object(EmbeddingClient, "CACHE_TTL_SECONDS", 0):
            client.embed_documents(["Python"])
        self.assertEqual(len(self.calls), 4)

    def test_oversize_batches_are_not_retained(self):
        client = self.make_client()
        with patch.object(EmbeddingClient, "CACHE_MAX_VALUES", 2):
            client.embed_documents(["Python"])
            client.embed_documents(["Python"])
        self.assertEqual(len(self.calls), 2)

    def test_cold_and_warm_retrieval_are_identical(self):
        from backend.app.services.analysis.evidence_retriever import EvidenceRetriever
        evidence = [
            {"id": "E1", "section": "skills", "text": "Python"},
            {"id": "E2", "section": "education", "text": "B.Sc. Mathematics"},
            {"id": "E3", "section": "experience", "text": "Prepared reports"}
        ]
        queries = ["Python development", "Preparing reports"]
        cold = EvidenceRetriever(embedding_client=self.make_client())
        first = cold.retrieve(evidence, queries, top_k=2)
        warm = EvidenceRetriever(embedding_client=self.make_client())
        second = warm.retrieve(evidence, queries, top_k=2)
        self.assertEqual(first, second)
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(warm.embedding_client.cache_stats["document_hits"], 1)
        self.assertEqual(warm.embedding_client.cache_stats["query_hits"], 1)


    def test_metadata_network_error_does_not_fail_normal_embedding(self):
        client = self.make_client()
        original_open = client._opener.open.side_effect
        def open_request(request, **kwargs):
            if request.full_url.endswith("/api/version"):
                raise URLError("Metadata unavailable")
            return original_open(request, **kwargs)
        client._opener.open.side_effect = open_request
        client.begin_match((1, 10, 20))
        client.embed_documents(["Python"])
        client.embed_documents(["Python"])
        self.assertEqual(len(self.calls), 2)
        self.assertFalse(client.cache_stats["identity_verified"])


if __name__ == "__main__":

    unittest.main()
