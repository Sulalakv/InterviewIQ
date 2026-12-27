import unittest
from copy import deepcopy
import json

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

        # Return the original fixture and then a compact independent
        # evidence-review fixture. Invalid initial responses still fail
        # after the bounded retry rather than being accepted.
        def generate(**kwargs):
            payload = json.loads(kwargs["user_prompt"])
            if "positive_assessments" in payload:
                return {"reviews": [
                    {"criterion_id": item["criterion_id"],
                     "status": item["status"], "replacement_quote": "",
                     "feedback": ""}
                    for item in payload["positive_assessments"]
                ]}
            return deepcopy(self.model_response)
        self.ollama_client.generate_json.side_effect = generate
        return self.evaluator.evaluate(self.question, self.answer)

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

    def review_fixture(self, status1="met", status2="partial"):
        return {"reviews": [
            {"criterion_id": "C1", "status": status1,
             "replacement_quote": "", "feedback":
             "" if status1 == "met" else "The answer only establishes part of this criterion."},
            {"criterion_id": "C2", "status": status2,
             "replacement_quote": "", "feedback":
             "" if status2 == "partial" else "The relevant concept is not established."},
        ]}

    def test_positive_review_keeps_supported_scores(self):
        result = self.evaluate_mock_response()
        self.assertEqual(result["practice_score"], 50)
        self.assertEqual(result["evaluation_diagnostics"]["model_calls"], 2)
        self.assertEqual(result["evaluation_diagnostics"]["positive_criteria_reviewed"], 2)
        self.assertEqual(result["evaluation_diagnostics"]["positive_criteria_downgraded"], 0)
        self.assertEqual(result["evaluation_version"], "coaching-phase1")

    def test_dynamic_schema_constrains_criterion_ids_and_count(self):
        self.evaluate_mock_response()
        first, second = self.ollama_client.generate_json.call_args_list
        schema = first.kwargs["schema"]
        self.assertEqual(schema["properties"]["assessments"]["minItems"], 3)
        self.assertEqual(schema["properties"]["assessments"]["maxItems"], 3)
        self.assertEqual(schema["$defs"]["CriterionAssessment"]["properties"]["criterion_id"]["enum"],
                         ["C1", "C2", "C3"])
        review = second.kwargs["schema"]
        self.assertEqual(review["properties"]["reviews"]["maxItems"], 2)
        self.assertEqual(review["$defs"]["PositiveEvidenceReview"]["properties"]["criterion_id"]["enum"],
                         ["C1", "C2"])

    def test_quote_exact_but_semantically_unsupported_review_removes_credit(self):
        self.question = {
            "question_id": "Q3", "requirement": "PostgreSQL",
            "question": "Compare JOIN, UNION and duplicate handling.",
            "expected_points": ["JOIN matches related rows", "UNION combines result sets",
                                "UNION removes duplicates by default"]
        }
        self.answer = "JOIN joins two tables on particular columns. UNION includes both tables."
        raw = deepcopy(self.model_response)
        for item, status, quote in zip(raw["assessments"],
                                       ["partial", "not_demonstrated", "partial"],
                                       ["JOIN joins two tables on particular columns.", "",
                                        "UNION includes both tables."]):
            item.update(status=status, answer_quote=quote)
        raw["summary"] = "The answer partly covers duplicate handling."
        reviewed = {"reviews": [
            {"criterion_id": "C1", "status": "partial",
             "replacement_quote": "", "feedback": ""},
            {"criterion_id": "C3", "status": "not_demonstrated",
             "replacement_quote": "", "feedback": "No duplicate handling is described."}
        ]}
        self.ollama_client.generate_json.side_effect = [raw, reviewed]
        result = self.evaluator.evaluate(self.question, self.answer)
        self.assertEqual(result["practice_score"], 17)
        self.assertEqual(result["criterion_assessments"][2]["answer_quote"], "")
        self.assertIn("No duplicate handling", result["improvement_steps"][0])
        self.assertNotEqual(result["summary"], raw["summary"])

    def test_review_corrects_weak_quote_using_full_answer(self):
        review = self.review_fixture()
        # Use another exact excerpt, not invented evidence.
        review["reviews"][0].update(
            replacement_quote="Containers provide isolated environments",
            feedback="Correct isolation concept."
        )
        self.ollama_client.generate_json.side_effect = [self.model_response, review]
        result = self.evaluator.evaluate(self.question, self.answer)
        self.assertEqual(result["criterion_assessments"][0]["answer_quote"],
                         "Containers provide isolated environments")
        self.assertEqual(result["practice_score"], 50)

    def test_review_cannot_upgrade(self):
        review = self.review_fixture(status2="met")
        self.ollama_client.generate_json.side_effect = [self.model_response, review, review]
        with self.assertRaisesRegex(OllamaError, "review_attempted_upgrade"):
            self.evaluator.evaluate(self.question, self.answer)
        self.assertEqual(self.ollama_client.generate_json.call_count, 3)

    def test_review_rejects_invented_replacement_quote(self):
        review = self.review_fixture()
        review["reviews"][0]["replacement_quote"] = "I deployed Docker."
        self.ollama_client.generate_json.side_effect = [self.model_response, review, review]
        with self.assertRaisesRegex(OllamaError, "invalid_review_quote"):
            self.evaluator.evaluate(self.question, self.answer)

    def test_review_rejects_missing_or_duplicate_ids(self):
        review = self.review_fixture()
        review["reviews"][1]["criterion_id"] = "C1"
        self.ollama_client.generate_json.side_effect = [self.model_response, review, review]
        with self.assertRaisesRegex(OllamaError, "invalid_or_duplicate_review_criterion"):
            self.evaluator.evaluate(self.question, self.answer)

    def test_all_negative_skips_positive_review(self):
        for item in self.model_response["assessments"]:
            item.update(status="not_demonstrated", answer_quote="")
        result = self.evaluate_mock_response()
        self.assertEqual(result["practice_score"], 0)
        self.assertEqual(result["evaluation_diagnostics"]["model_calls"], 1)
        self.assertEqual(result["evaluation_diagnostics"]["positive_criteria_reviewed"], 0)

    def test_schema_failure_recovered_once(self):
        self.ollama_client.generate_json.side_effect = [
            {}, self.model_response, self.review_fixture()
        ]
        result = self.evaluator.evaluate(self.question, self.answer)
        self.assertEqual(result["practice_score"], 50)
        self.assertEqual(result["evaluation_diagnostics"]["recovery_attempts"], 1)
        self.assertIn("invalid_schema", self.ollama_client.generate_json.call_args_list[1].kwargs["system_prompt"])

    def test_bad_answer_quote_recovered_once(self):
        bad = deepcopy(self.model_response)
        bad["assessments"][0]["answer_quote"] = "fabricated quote"
        self.ollama_client.generate_json.side_effect = [
            bad, self.model_response, self.review_fixture()
        ]
        result = self.evaluator.evaluate(self.question, self.answer)
        self.assertEqual(result["practice_score"], 50)
        self.assertEqual(result["evaluation_diagnostics"]["recovery_attempts"], 1)

    def test_recovery_budget_shared_between_stages(self):
        self.ollama_client.generate_json.side_effect = [
            {}, self.model_response, {"reviews": []}
        ]
        with self.assertRaises(OllamaError):
            self.evaluator.evaluate(self.question, self.answer)
        self.assertEqual(self.ollama_client.generate_json.call_count, 3)

    def test_transport_failure_not_retried(self):
        self.ollama_client.generate_json.side_effect = OllamaError(
            "Unable to communicate with local Ollama. Check whether Ollama is running."
        )
        with self.assertRaises(OllamaError):
            self.evaluator.evaluate(self.question, self.answer)
        self.assertEqual(self.ollama_client.generate_json.call_count, 1)

    def test_invalid_model_json_recovered(self):
        self.ollama_client.generate_json.side_effect = [
            OllamaError("The model did not return valid JSON."),
            self.model_response, self.review_fixture()
        ]
        result = self.evaluator.evaluate(self.question, self.answer)
        self.assertEqual(result["practice_score"], 50)
        self.assertEqual(result["evaluation_diagnostics"]["recovery_attempts"], 1)

    def test_clipped_feedback_recovered(self):
        bad = deepcopy(self.model_response)
        bad["assessments"][0]["feedback"] = "x" * 400
        self.ollama_client.generate_json.side_effect = [
            bad, self.model_response, self.review_fixture()
        ]
        result = self.evaluator.evaluate(self.question, self.answer)
        self.assertEqual(result["evaluation_diagnostics"]["recovery_attempts"], 1)
        self.assertEqual(result["criterion_assessments"][0]["feedback"],
                         self.model_response["assessments"][0]["feedback"])

    def test_clarification_recovery_does_not_assign_score(self):
        good = {"summary": "No direct experience disclosed.",
                "improvement_steps": ["Practice a hypothetical scenario"],
                "follow_up_question": "How would you approach the task?"}
        self.ollama_client.generate_json.side_effect = [{}, good]
        result = self.evaluator.evaluate(self.question, self.answer,
                                         answer_mode="no_direct_experience")
        self.assertIsNone(result["practice_score"])
        self.assertEqual(result["evaluation_diagnostics"]["recovery_attempts"], 1)
        self.assertEqual(result["evaluation_diagnostics"]["model_calls"], 2)

    def test_safe_timing_logging_does_not_include_answer_or_evidence(self):
        with self.assertLogs("uvicorn.error", level="INFO") as logs:
            self.evaluate_mock_response()
        joined = " ".join(logs.output)
        self.assertIn("InterviewIQ coaching timing", joined)
        self.assertNotIn(self.answer, joined)
        self.assertNotIn(self.question["expected_points"][0], joined)

if __name__ == "__main__":

    unittest.main()
