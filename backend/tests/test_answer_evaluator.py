import unittest

from unittest.mock import Mock

from backend.app.services.analysis.answer_evaluator import (
    InterviewAnswerEvaluator
)

from backend.app.services.analysis.ollama_client import (
    OllamaError
)


class TestAnswerEvaluator(unittest.TestCase):

    def setUp(self):

        self.ollama_client = Mock()
        self.ollama_client.model = "qwen3:4b"

        self.evaluator = InterviewAnswerEvaluator(
            ollama_client=self.ollama_client
        )

        self.question = {
            "question_id": "Q1",
            "requirement": "Docker",
            "question": (
                "Explain Docker containers, images "
                "and Dockerfiles."
            ),
            "expected_points": [
                "Explain containerization",
                "Explain Docker images",
                "Explain Dockerfiles"
            ]
        }

        self.answer = (
            "Containers provide isolated environments. "
            "Images are templates."
        )

        self.model_response = {
            "assessments": [
                {
                    "criterion_id": "C1",
                    "status": "met",
                    "answer_quote": (
                        "Containers provide isolated environments."
                    ),
                    "feedback": (
                        "Correctly explained container isolation."
                    )
                },
                {
                    "criterion_id": "C2",
                    "status": "partial",
                    "answer_quote": "Images are templates.",
                    "feedback": (
                        "Basic understanding demonstrated."
                    )
                },
                {
                    "criterion_id": "C3",
                    "status": "not_demonstrated",
                    "answer_quote": "",
                    "feedback": (
                        "Dockerfiles were not explained."
                    )
                }
            ],
            "summary": "Some concepts were demonstrated.",
            "improvement_steps": [
                "Review Dockerfile fundamentals."
            ],
            "follow_up_question": (
                "How would you build a Docker image?"
            )
        }

    def evaluate_mock_response(self):

        self.ollama_client.generate_json.return_value = (
            self.model_response
        )

        return self.evaluator.evaluate(
            self.question,
            self.answer
        )

    def test_score_calculation(self):

        result = self.evaluate_mock_response()

        self.assertEqual(
            result["practice_score"],
            50
        )

        self.assertEqual(
            result["scored_criteria"],
            3
        )

    def test_exclude_questionable_criterion(self):

        self.model_response["assessments"][2]["status"] = (
            "needs_review"
        )

        result = self.evaluate_mock_response()

        self.assertEqual(
            result["practice_score"],
            75
        )

        self.assertEqual(
            result["scored_criteria"],
            2
        )

        self.assertEqual(
            result["criteria_needing_review"],
            1
        )

    def test_no_scorable_criteria(self):

        for item in self.model_response["assessments"]:

            item["status"] = "needs_review"
            item["answer_quote"] = ""

        result = self.evaluate_mock_response()

        self.assertIsNone(
            result["practice_score"]
        )

        self.assertEqual(
            result["scored_criteria"],
            0
        )

    def test_reject_fabricated_quote(self):

        self.model_response["assessments"][0]["answer_quote"] = (
            "I deployed Docker applications in production."
        )

        with self.assertRaises(OllamaError):

            self.evaluate_mock_response()

    def test_reject_missing_supporting_quote(self):

        self.model_response["assessments"][0]["answer_quote"] = ""

        with self.assertRaises(OllamaError):

            self.evaluate_mock_response()

    def test_reject_missing_criterion(self):

        self.model_response["assessments"].pop()

        with self.assertRaises(OllamaError):

            self.evaluate_mock_response()

    def test_reject_duplicate_criterion(self):

        self.model_response["assessments"][1]["criterion_id"] = (
            "C1"
        )

        with self.assertRaises(OllamaError):

            self.evaluate_mock_response()

    def test_reject_empty_answer(self):

        with self.assertRaises(ValueError):

            self.evaluator.evaluate(
                self.question,
                ""
            )

        self.ollama_client.generate_json.assert_not_called()


    def test_experience_clarification_mode(self):

        self.ollama_client.generate_json.return_value = {
            "summary": "The candidate honestly disclosed limited experience.",
            "improvement_steps": [
                "Practice explaining a hypothetical scenario."
            ],
            "follow_up_question": (
                "How would you approach this task?"
            )
        }

        result = self.evaluator.evaluate(
            self.question,
            "I have not used Docker in a project.",
            answer_mode="no_direct_experience"
        )

        self.assertIsNone(
            result["practice_score"]
        )

        self.assertEqual(
            result["scored_criteria"],
            0
        )

        self.assertEqual(
            result["answer_mode"],
            "no_direct_experience"
        )

        self.assertEqual(
            result["analysis_type"],
            "interview_experience_clarification"
        )

    def test_invalid_answer_mode(self):

        with self.assertRaises(ValueError):

            self.evaluator.evaluate(
                self.question,
                self.answer,
                answer_mode="invalid_mode"
            )

        self.ollama_client.generate_json.assert_not_called()

    def test_invalid_clarification_response(self):

        self.ollama_client.generate_json.return_value = {
            "summary": "Incomplete response."
        }

        with self.assertRaises(OllamaError):

            self.evaluator.evaluate(
                self.question,
                "I have no direct experience.",
                answer_mode="no_direct_experience"
            )

if __name__ == "__main__":

    unittest.main()