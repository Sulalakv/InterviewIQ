import unittest

from unittest.mock import Mock

from backend.app.services.analysis.rag_job_client import (
    RAGJobClient
)

from backend.app.services.analysis.ollama_client import (
    OllamaError
)


class TestRAGJobClient(unittest.TestCase):

    def setUp(self):

        self.ollama_client = Mock()
        self.ollama_client.model = "qwen3:4b"

        self.retriever = Mock()

        self.retriever.embedding_client.model = (
            "nomic-embed-text:v1.5"
        )

        self.client = RAGJobClient(
            ollama_client=self.ollama_client,
            retriever=self.retriever
        )

    def test_preserve_preferred_skill(self):

        self.ollama_client.generate_json.return_value = {
            "requirements": [
                {
                    "requirement": "Financial reporting",
                    "kind": "skill",
                    "priority": "required",
                    "job_quote": "Required experience: Financial reporting."
                }
            ]
        }

        description = """
Required skills: Tally, GST, Microsoft Excel.
Preferred skill: SAP.
Required experience: Financial reporting.
"""

        requirements = self.client.extract_requirements(
            description
        )

        self.assertEqual(len(requirements), 5)

        lookup = {
            item["requirement"]: item
            for item in requirements
        }

        self.assertEqual(
            lookup["SAP"]["priority"],
            "preferred"
        )

        self.assertEqual(
            lookup["Financial reporting"]["kind"],
            "experience"
        )

    def test_reject_invalid_job_quote(self):

        self.ollama_client.generate_json.return_value = {
            "requirements": [
                {
                    "requirement": "Java",
                    "kind": "skill",
                    "priority": "required",
                    "job_quote": "Java"
                }
            ]
        }

        with self.assertRaises(OllamaError):

            self.client.extract_requirements(
                "The candidate must know Python."
            )

    def test_reject_cross_requirement_evidence(self):

        requirements = [
            {
                "requirement_id": "R1",
                "requirement": "Python",
                "kind": "skill",
                "priority": "required",
                "job_quote": "Python",
                "retrieved_evidence": [
                    {
                        "id": "E1",
                        "section": "skills",
                        "text": "Python"
                    }
                ]
            }
        ]

        self.ollama_client.generate_json.return_value = {
            "assessments": [
                {
                    "requirement_id": "R1",
                    "status": "matched",
                    "evidence_ids": ["E2"],
                    "explanation": "Candidate knows Python.",
                    "preparation_topic": "Practice Python."
                }
            ]
        }

        with self.assertRaises(OllamaError):

            self.client.assess_batch(requirements)

    def test_missing_assessment(self):

        requirements = [
            {
                "requirement_id": "R1",
                "requirement": "Python",
                "kind": "skill",
                "priority": "required",
                "job_quote": "Python",
                "retrieved_evidence": []
            },
            {
                "requirement_id": "R2",
                "requirement": "Docker",
                "kind": "skill",
                "priority": "preferred",
                "job_quote": "Docker",
                "retrieved_evidence": []
            }
        ]

        self.ollama_client.generate_json.return_value = {
            "assessments": [
                {
                    "requirement_id": "R1",
                    "status": "unconfirmed",
                    "evidence_ids": [],
                    "explanation": "No supporting evidence.",
                    "preparation_topic": "Review Python basics."
                }
            ]
        }

        with self.assertRaises(OllamaError):

            self.client.assess_batch(requirements)

    def test_complete_rag_pipeline(self):

        resume_data = {
            "skills": ["Tally"],
            "sections": {
                "experience": [
                    "Performed bank reconciliations."
                ]
            }
        }

        description = """
Required skill: Tally.
Preferred skill: SAP.
"""

        self.retriever.retrieve.return_value = [
            {
                "query": "Tally. Tally",
                "matches": [
                    {
                        "id": "E1",
                        "section": "skills",
                        "text": "Tally",
                        "similarity": 0.9
                    },
                    {
                        "id": "E2",
                        "section": "experience",
                        "text": "Performed bank reconciliations.",
                        "similarity": 0.5
                    }
                ]
            },
            {
                "query": "SAP. SAP",
                "matches": [
                    {
                        "id": "E2",
                        "section": "experience",
                        "text": "Performed bank reconciliations.",
                        "similarity": 0.4
                    }
                ]
            }
        ]

        self.ollama_client.generate_json.return_value = {
            "assessments": [
                {
                    "requirement_id": "R1",
                    "status": "matched",
                    "evidence_ids": ["E1", "E2"],
                    "explanation": "Candidate knows Tally.",
                    "preparation_topic": "Practice Tally reports."
                },
                {
                    "requirement_id": "R2",
                    "status": "unconfirmed",
                    "evidence_ids": [],
                    "explanation": "No SAP evidence.",
                    "preparation_topic": "Learn SAP basics."
                }
            ]
        }

        result = self.client.match_job(
            resume_data,
            description
        )

        self.assertEqual(
            result["analysis_type"],
            "rag_evidence_based"
        )

        self.assertEqual(
            result["match_score"],
            50
        )

        self.assertEqual(
            result["matched_skills"],
            ["Tally"]
        )

        self.assertEqual(
            result["unconfirmed_skills"],
            ["SAP"]
        )

        self.assertEqual(
            result["requirement_assessments"][0]["evidence_ids"],
            ["E1"]
        )

        self.assertEqual(
            len(result["requirement_assessments"]),
            2
        )

    def test_related_skill_does_not_prove_different_skill(self):

        requirement = {
            "requirement": "Docker",
            "kind": "skill",
            "source_type": "explicit_skill_list",
            "retrieved_evidence": [
                {
                    "id": "E1",
                    "section": "projects",
                    "text": "Developed FastAPI applications."
                }
            ]
        }

        assessment = {
            "status": "matched",
            "evidence_ids": ["E1"],
            "explanation": "Candidate has Docker experience.",
            "preparation_topic": "Practice Docker."
        }

        result = self.client.validate_direct_skill_evidence(
            requirement,
            assessment
        )

        self.assertEqual(
            result["status"],
            "unconfirmed"
        )

        self.assertEqual(
            result["evidence_ids"],
            []
        )

if __name__ == "__main__":

    unittest.main()