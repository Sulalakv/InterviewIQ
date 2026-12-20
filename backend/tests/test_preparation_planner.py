import unittest

from backend.app.services.analysis.preparation_planner import (
    PreparationPlanner
)


def sample_analysis():

    return {
        "match_score": 80,
        "requirement_assessments": [
            {
                "requirement": "Python",
                "kind": "skill",
                "priority": "required",
                "status": "matched",
                "preparation_topic": "Python OOP"
            },
            {
                "requirement": "PostgreSQL",
                "kind": "skill",
                "priority": "required",
                "status": "matched",
                "preparation_topic": "SQL optimization"
            },
            {
                "requirement": "Docker",
                "kind": "skill",
                "priority": "preferred",
                "status": "unconfirmed",
                "preparation_topic": "Docker fundamentals"
            }
        ]
    }


class TestPreparationPlanner(unittest.TestCase):

    def setUp(self):

        self.planner = PreparationPlanner()

        self.analysis = sample_analysis()

    def test_total_time_allocation(self):

        result = self.planner.generate_plan(
            self.analysis,
            days=7,
            minutes_per_day=120
        )

        self.assertEqual(
            result["total_study_minutes"],
            840
        )

        self.assertEqual(
            len(result["daily_plan"]),
            7
        )

        allocated = sum(
            topic["allocated_minutes"]
            for topic in result["priority_topics"]
        )

        self.assertEqual(allocated, 840)

        for day in result["daily_plan"]:

            daily_minutes = sum(
                session["duration_minutes"]
                for session in day["sessions"]
            )

            self.assertEqual(daily_minutes, 120)

    def test_unconfirmed_skill_priority(self):

        result = self.planner.generate_plan(
            self.analysis,
            days=7,
            minutes_per_day=120
        )

        topics = {
            topic["requirement"]: topic
            for topic in result["priority_topics"]
        }

        self.assertGreater(
            topics["Docker"]["allocated_minutes"],
            topics["Python"]["allocated_minutes"]
        )

        self.assertEqual(
            topics["Docker"]["requirement_status"],
            "unconfirmed"
        )

    def test_adaptive_low_practice_score(self):

        base_result = self.planner.generate_plan(
            self.analysis,
            days=7,
            minutes_per_day=120
        )

        question_data = {
            "questions": [
                {
                    "question_id": "Q1",
                    "requirement": "PostgreSQL"
                }
            ]
        }

        answer_data = {
            "Q1": {
                "evaluation": {
                    "practice_score": 25,
                    "scored_criteria": 4,
                    "improvement_steps": [
                        "Practise reading query execution plans."
                    ]
                }
            }
        }

        adapted_result = self.planner.generate_plan(
            self.analysis,
            days=7,
            minutes_per_day=120,
            question_data=question_data,
            answer_data=answer_data
        )

        base_topics = {
            topic["requirement"]: topic
            for topic in base_result["priority_topics"]
        }

        adapted_topics = {
            topic["requirement"]: topic
            for topic in adapted_result["priority_topics"]
        }

        self.assertTrue(
            adapted_result["adaptive_feedback_used"]
        )

        self.assertEqual(
            adapted_topics["PostgreSQL"]["practice_score"],
            25
        )

        self.assertGreater(
            adapted_topics["PostgreSQL"]["priority_weight"],
            base_topics["PostgreSQL"]["priority_weight"]
        )

        self.assertGreater(
            adapted_topics["PostgreSQL"]["allocated_minutes"],
            base_topics["PostgreSQL"]["allocated_minutes"]
        )

    def test_experience_clarification_no_penalty(self):

        question_data = {
            "questions": [
                {
                    "question_id": "Q1",
                    "requirement": "Docker"
                }
            ]
        }

        answer_data = {
            "Q1": {
                "evaluation": {
                    "answer_mode": "no_direct_experience",
                    "practice_score": None,
                    "scored_criteria": 0,
                    "improvement_steps": [
                        "Practise a hypothetical containerization scenario."
                    ]
                }
            }
        }

        result = self.planner.generate_plan(
            self.analysis,
            days=7,
            minutes_per_day=120,
            question_data=question_data,
            answer_data=answer_data
        )

        docker = next(
            topic
            for topic in result["priority_topics"]
            if topic["requirement"] == "Docker"
        )

        self.assertIsNone(docker["practice_score"])

        self.assertEqual(
            docker["priority_weight"],
            3.0
        )

        self.assertTrue(
            docker["improvement_steps"]
        )

    def test_limited_preparation_time(self):

        result = self.planner.generate_plan(
            self.analysis,
            days=1,
            minutes_per_day=15
        )

        self.assertEqual(
            result["total_study_minutes"],
            15
        )

        self.assertEqual(
            len(result["unallocated_topics"]),
            2
        )

    def test_invalid_schedule(self):

        with self.assertRaises(ValueError):

            self.planner.generate_plan(
                self.analysis,
                days=0,
                minutes_per_day=120
            )

        with self.assertRaises(ValueError):

            self.planner.generate_plan(
                self.analysis,
                days=7,
                minutes_per_day=17
            )

    def test_empty_analysis(self):

        with self.assertRaises(ValueError):

            self.planner.generate_plan(
                {},
                days=7,
                minutes_per_day=120
            )


if __name__ == "__main__":
    unittest.main()