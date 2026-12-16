import json
import unittest

from unittest.mock import MagicMock, patch
from urllib.error import URLError

from backend.app.services.analysis.ollama_client import (
    OllamaClient,
    OllamaError
)


class TestOllamaClient(unittest.TestCase):

    def setUp(self):

        self.client = OllamaClient()

        self.schema = {
            "type": "object",
            "properties": {
                "matched_skills": {
                    "type": "array",
                    "items": {"type": "string"}
                }
            },
            "required": ["matched_skills"]
        }

    def generate(self):

        return self.client.generate_json(
            system_prompt="Test system prompt",
            user_prompt="Test user prompt",
            schema=self.schema
        )

    def mock_response(self, response_data):

        response = MagicMock()

        response.__enter__.return_value.read.return_value = (
            json.dumps(response_data).encode("utf-8")
        )

        return response

    def test_valid_json_response(self):

        response = self.mock_response({
            "done": True,
            "done_reason": "stop",
            "message": {
                "content": '{"matched_skills": ["Python"]}'
            }
        })

        with patch.object(
            self.client._opener,
            "open",
            return_value=response
        ):

            result = self.generate()

        self.assertEqual(
            result["matched_skills"],
            ["Python"]
        )

    def test_invalid_json_response(self):

        response = self.mock_response({
            "done": True,
            "done_reason": "stop",
            "message": {
                "content": "This is not valid JSON."
            }
        })

        with patch.object(
            self.client._opener,
            "open",
            return_value=response
        ):

            with self.assertRaises(OllamaError):
                self.generate()

    def test_truncated_response(self):

        response = self.mock_response({
            "done": True,
            "done_reason": "length",
            "message": {
                "content": '{"matched_skills": ['
            }
        })

        with patch.object(
            self.client._opener,
            "open",
            return_value=response
        ):

            with self.assertRaises(OllamaError):
                self.generate()

    def test_ollama_unavailable(self):

        with patch.object(
            self.client._opener,
            "open",
            side_effect=URLError("Connection refused")
        ):

            with self.assertRaises(OllamaError):
                self.generate()


if __name__ == "__main__":
    unittest.main()