import json
import unittest

from copy import deepcopy

from backend.tests.test_preparation_planner import (
    sample_analysis
)

from backend.app.services.analysis.preparation_planner import (
    PreparationPlanner
)

from backend.app.services.analysis.preparation_activity_generator import (
    PreparationActivityGenerator
)

from backend.app.services.analysis.ollama_client import (
    OllamaError
)


class FakeOllamaClient:

    model = "test-model"

    def __init__(self, mode="success"):

        self.mode = mode

        self.call_count = 0

    def generate_json(
        self,
        system_prompt,
        user_prompt,
        schema,
        num_predict=650
    ):

        self.call_count += 1

        if self.mode == "unavailable":

            raise OllamaError(
                "Test model unavailable."
            )

        context = json.loads(
            user_prompt.split("\n", 1)[1]
        )

        topic_id = context["topic_id"]

        requirement = context["requirement"]

        if self.mode == "wrong_topic":

            topic_id = "INVALID_TOPIC"

        if self.mode == "invalid_schema":

            return {
                "topic_id": topic_id
            }

        return {
            "topic_id": topic_id,
            "review": {
                "task":
                    f"Review the fundamentals of {requirement}.",
                "completion_criterion":
                    "Explain three relevant concepts."
            },
            "practical": {
                "task":
                    f"Complete a sample {requirement} exercise.",
                "completion_criterion":
                    "Produce a completed worked example."
            },
            "interview": {
                "task":
                    f"Answer an interview question about {requirement}.",
                "completion_criterion":
                    "Provide a clear explanation with an example."
            },
            "self_check": {
                "task":
                    f"Identify knowledge gaps in {requirement}.",
                "completion_criterion":
                    "List two areas for further revision."
            }
        }


class TestPreparationActivityGenerator(unittest.TestCase):

    def setUp(self):

        self.planner = PreparationPlanner()

        self.plan = self.planner.generate_plan(
            sample_analysis(),
            days=7,
            minutes_per_day=120
        )

    def test_successful_generation(self):

        client = FakeOllamaClient()

        generator = PreparationActivityGenerator(
            ollama_client=client
        )

        result = generator.enrich_plan(self.plan)

        self.assertEqual(
            result["activity_generation"]["status"],
            "llm_enriched"
        )

        self.assertEqual(
            result["activity_generation"][
                "enriched_topic_count"
            ],
            3
        )

        self.assertEqual(client.call_count, 3)

        for day in result["daily_plan"]:

            for session in day["sessions"]:

                self.assertEqual(
                    session["activity_source"],
                    "llm_generated"
                )

                self.assertTrue(
                    session["completion_criterion"]
                )

    def test_preserve_original_plan(self):

        original = deepcopy(self.plan)

        generator = PreparationActivityGenerator(
            ollama_client=FakeOllamaClient()
        )

        result = generator.enrich_plan(self.plan)

        self.assertEqual(
            self.plan,
            original
        )

        self.assertEqual(
            result["total_study_minutes"],
            self.plan["total_study_minutes"]
        )

        for before, after in zip(
            self.plan["daily_plan"],
            result["daily_plan"]
        ):

            before_schedule = [
                (
                    session["topic_id"],
                    session["duration_minutes"]
                )
                for session in before["sessions"]
            ]

            after_schedule = [
                (
                    session["topic_id"],
                    session["duration_minutes"]
                )
                for session in after["sessions"]
            ]

            self.assertEqual(
                before_schedule,
                after_schedule
            )

    def test_reject_wrong_topic_id(self):

        generator = PreparationActivityGenerator(
            ollama_client=FakeOllamaClient(
                mode="wrong_topic"
            )
        )

        result = generator.enrich_plan(self.plan)

        self.assertEqual(
            result["activity_generation"]["status"],
            "deterministic_fallback"
        )

        self.assertEqual(
            result["activity_generation"][
                "enriched_topic_count"
            ],
            0
        )

    def test_invalid_response_schema(self):

        generator = PreparationActivityGenerator(
            ollama_client=FakeOllamaClient(
                mode="invalid_schema"
            )
        )

        result = generator.enrich_plan(self.plan)

        self.assertEqual(
            result["activity_generation"]["status"],
            "deterministic_fallback"
        )

        self.assertTrue(
            result["activity_generation"]["warnings"]
        )

    def test_ollama_unavailable(self):

        client = FakeOllamaClient(
            mode="unavailable"
        )

        generator = PreparationActivityGenerator(
            ollama_client=client
        )

        result = generator.enrich_plan(self.plan)

        self.assertEqual(
            result["activity_generation"]["status"],
            "deterministic_fallback"
        )

        # Stop after the first failed model request.
        self.assertEqual(
            client.call_count,
            1
        )

        self.assertEqual(
            result["total_study_minutes"],
            840
        )

        for day in result["daily_plan"]:

            for session in day["sessions"]:

                self.assertEqual(
                    session["activity_source"],
                    "deterministic"
                )

    def test_unconfirmed_skill_review(self):

        generator = PreparationActivityGenerator(
            ollama_client=FakeOllamaClient()
        )

        result = generator.enrich_plan(self.plan)

        docker_review = next(
            session
            for day in result["daily_plan"]
            for session in day["sessions"]
            if (
                session["requirement"] == "Docker"
                and session["activity_type"] == "review"
            )
        )

        self.assertIn(
            "Confirm whether further preparation",
            docker_review["activity"]
        )

    def test_skip_unallocated_topics(self):

        limited_plan = self.planner.generate_plan(
            sample_analysis(),
            days=1,
            minutes_per_day=15
        )

        client = FakeOllamaClient()

        generator = PreparationActivityGenerator(
            ollama_client=client
        )

        result = generator.enrich_plan(limited_plan)

        self.assertEqual(
            client.call_count,
            1
        )

        self.assertEqual(
            result["activity_generation"][
                "enriched_topic_count"
            ],
            1
        )
    def test_reject_incomplete_activity(self):

        class IncompleteActivityClient(
            FakeOllamaClient
        ):

            def generate_json(self, *args, **kwargs):

                result = super().generate_json(
                    *args,
                    **kwargs
                )

                result["review"][
                    "completion_criterion"
                ] = (
                    "Explain the basic concepts and"
                )

                return result

        generator = PreparationActivityGenerator(
            ollama_client=IncompleteActivityClient()
        )

        result = generator.enrich_plan(self.plan)

        self.assertEqual(
            result["activity_generation"]["status"],
            "deterministic_fallback"
        )

        self.assertEqual(
            result["activity_generation"][
                "enriched_topic_count"
            ],
            0
        )

        self.assertTrue(
            result["activity_generation"]["warnings"]
        )

if __name__ == "__main__":
    unittest.main()