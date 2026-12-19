import unittest

from unittest.mock import Mock

from backend.app.services.analysis.interview_coach import (
    InterviewCoach
)

from backend.app.services.analysis.ollama_client import (
    OllamaError
)


class TestInterviewCoach(unittest.TestCase):

    def setUp(self):

        self.ollama_client = Mock()
        self.ollama_client.model = "qwen3:4b"

        self.coach = InterviewCoach(
            ollama_client=self.ollama_client
        )

        self.analysis = {
            "requirement_assessments": [
                {
                    "requirement": "Python",
                    "kind": "skill",
                    "priority": "required",
                    "status": "matched",
                    "job_quote": "Python",
                    "resume_evidence": [
                        {
                            "id": "E1",
                            "section": "skills",
                            "text": "Python"
                        }
                    ]
                },
                {
                    "requirement": "Docker",
                    "kind": "skill",
                    "priority": "preferred",
                    "status": "unconfirmed",
                    "job_quote": "Docker",
                    "resume_evidence": []
                },
                {
                    "requirement": "REST API development",
                    "kind": "experience",
                    "priority": "required",
                    "status": "matched",
                    "job_quote": "REST API development",
                    "resume_evidence": [
                        {
                            "id": "E2",
                            "section": "projects",
                            "text": "Developed REST APIs using FastAPI."
                        }
                    ]
                }
            ]
        }

        self.model_response = {
            "questions": [
                {
                    "topic_id": "T1",
                    "question": "How does Python exception handling work?",
                    "difficulty": "beginner",
                    "evidence_ids": [],
                    "expected_points": [
                        "Explain try and except",
                        "Explain finally"
                    ],
                    "preparation_hint": "Review exception handling."
                },
                {
                    "topic_id": "T2",
                    "question": "What is Docker?",
                    "difficulty": "beginner",
                    "evidence_ids": [],
                    "expected_points": [
                        "Explain containers",
                        "Explain Docker images"
                    ],
                    "preparation_hint": "Review Docker fundamentals."
                },
                {
                    "topic_id": "T3",
                    "question": "Explain the REST API you developed.",
                    "difficulty": "intermediate",
                    "evidence_ids": ["E2"],
                    "expected_points": [
                        "Describe the API endpoints",
                        "Explain request and response flow"
                    ],
                    "preparation_hint": "Review your FastAPI project."
                }
            ]
        }

    def test_question_modes(self):

        topics = self.coach.build_question_context(
            self.analysis
        )

        self.assertEqual(
            topics[0]["question_mode"],
            "knowledge_check"
        )

        self.assertEqual(
            topics[1]["question_mode"],
            "gap_preparation"
        )

        self.assertEqual(
            topics[2]["question_mode"],
            "experience_based"
        )

    def test_generate_questions(self):

        self.ollama_client.generate_json.return_value = (
            self.model_response
        )

        result = self.coach.generate_questions(
            self.analysis
        )

        self.assertEqual(
            result["total_questions"],
            3
        )

        self.assertEqual(
            result["questions"][1]["question_type"],
            "gap_preparation"
        )

        self.assertEqual(
            result["questions"][2]["question_type"],
            "evidence_based"
        )

        self.assertEqual(
            result["questions"][2]["question_id"],
            "Q3"
        )

        self.assertEqual(
            result["questions"][2]["resume_evidence"][0]["id"],
            "E2"
        )

    def test_reject_invalid_evidence(self):

        self.model_response["questions"][1]["evidence_ids"] = [
            "E1"
        ]

        self.ollama_client.generate_json.return_value = (
            self.model_response
        )

        with self.assertRaises(OllamaError):

            self.coach.generate_questions(
                self.analysis
            )

    def test_missing_question(self):

        self.model_response["questions"].pop()

        self.ollama_client.generate_json.return_value = (
            self.model_response
        )

        with self.assertRaises(OllamaError):

            self.coach.generate_questions(
                self.analysis
            )

    def test_invalid_analysis(self):

        with self.assertRaises(ValueError):

            self.coach.generate_questions({})


if __name__ == "__main__":

    unittest.main()