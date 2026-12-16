import unittest

from unittest.mock import Mock

from backend.app.services.analysis.llm_job_client import (
    LLMJobClient
)

from backend.app.services.analysis.ollama_client import (
    OllamaError
)


class TestLLMJobClient(unittest.TestCase):

    def setUp(self):

        self.ollama = Mock()
        self.ollama.model = "qwen3:4b"

        self.client = LLMJobClient(
            ollama_client=self.ollama
        )

        self.resume = {
            "skills": ["Tally"],
            "sections": {}
        }

        self.job = (
            "Required skills: Tally\n"
            "Preferred skill: SAP"
        )

        self.assessment = {
            "requirement": "Tally",
            "kind": "experience",
            "priority": "required",
            "status": "matched",
            "job_quote": "Tally",
            "evidence_ids": ["E1"],
            "explanation": "Tally is listed in the resume.",
            "preparation_topic": "None"
        }

    def test_correct_skill_classification(self):

        self.ollama.generate_json.return_value = {
            "assessments": [self.assessment]
        }

        result = self.client.match_job(
            self.resume,
            self.job
        )

        self.assertEqual(
            result["matched_skills"],
            ["Tally"]
        )

        self.assertEqual(
            result["requirement_assessments"][0]["kind"],
            "skill"
        )

        self.assertNotIn(
            "None",
            result["recommendations"]
        )

    def test_reject_unknown_evidence(self):

        self.assessment["evidence_ids"] = ["E999"]

        self.ollama.generate_json.return_value = {
            "assessments": [self.assessment]
        }

        with self.assertRaises(OllamaError):

            self.client.match_job(
                self.resume,
                self.job
            )

    def test_reject_invalid_job_quote(self):

        self.assessment["job_quote"] = "Python"

        self.ollama.generate_json.return_value = {
            "assessments": [self.assessment]
        }

        with self.assertRaises(OllamaError):

            self.client.match_job(
                self.resume,
                self.job
            )


if __name__ == "__main__":
    unittest.main()