import json
import unittest

from unittest.mock import patch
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


if __name__ == "__main__":

    unittest.main()