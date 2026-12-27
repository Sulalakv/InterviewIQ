import unittest

from unittest.mock import Mock

from backend.app.services.analysis.rag_job_client import (
    RAGJobClient
)

from backend.app.services.analysis.ollama_client import (
    OllamaError
)


def component_response(requirement_id, status, evidence_ids, explanation, preparation_topic):
    """Model fixture for a single backend source component."""
    return {
        "requirement_id": requirement_id,
        "components": [{
            "component_id": requirement_id + "C1",
            "status": status,
            "evidence_ids": evidence_ids
        }],
        "explanation": explanation,
        "preparation_topic": preparation_topic
    }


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

        self.ollama_client.generate_json.assert_not_called()

    def test_reject_invalid_job_quote(self):

        # Legacy or hallucinated generated quotations are forbidden.
        # Only source IDs and classifications are accepted.
        self.ollama_client.generate_json.return_value = {
            "decisions": [{
                "source_id": "S1",
                "kind": "skill",
                "priority": "required",
                "job_quote": "Java"
            }]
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
                component_response('R1', 'matched', ['E2'], 'Candidate knows Python.', 'Practice Python.')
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
                component_response('R1', 'unconfirmed', [], 'No supporting evidence.', 'Review Python basics.')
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
                component_response('R1', 'matched', ['E1', 'E2'], 'Candidate knows Tally.', 'Practice Tally reports.'),
                component_response('R2', 'unconfirmed', [], 'No SAP evidence.', 'Learn SAP basics.')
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


    def test_recover_invalid_evidence_reference(self):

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
            },
            {
                "requirement_id": "R2",
                "requirement": "Docker",
                "kind": "skill",
                "priority": "preferred",
                "job_quote": "Docker",
                "retrieved_evidence": [
                    {
                        "id": "E2",
                        "section": "skills",
                        "text": "Docker"
                    }
                ]
            }
        ]

        python_assessment = component_response('R1', 'matched', ['E1'], 'Resume lists Python.', 'Practice Python.')

        docker_assessment = component_response('R2', 'matched', ['E2'], 'Resume lists Docker.', 'Practice Docker.')

        invalid_assessment = {
            **python_assessment,
            "components": [{
                "component_id": "R1C1",
                "status": "matched",
                "evidence_ids": ["E2"]
            }]
        }

        self.ollama_client.generate_json.side_effect = [
            {
                "assessments": [
                    invalid_assessment,
                    docker_assessment
                ]
            },
            {
                "assessments": [python_assessment]
            },
            {
                "assessments": [docker_assessment]
            }
        ]

        results = self.client.assess_batch_with_recovery(
            requirements
        )

        self.assertEqual(len(results), 2)

        self.assertEqual(
            results[0]["evidence_ids"],
            ["E1"]
        )

        self.assertEqual(
            results[1]["evidence_ids"],
            ["E2"]
        )

        self.assertEqual(
            self.ollama_client.generate_json.call_count,
            3
        )

    def test_recovery_rejects_repeated_invalid_evidence(self):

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
                component_response('R1', 'matched', ['E99'], 'Candidate knows Python.', 'Practice Python.')
            ]
        }

        with self.assertRaises(OllamaError):

            self.client.assess_batch_with_recovery(
                requirements
            )

        self.assertEqual(
            self.ollama_client.generate_json.call_count,
            3
        )
        self.assertEqual(self.client.assessment_recovery_metrics["unrecovered_context_errors"], 1)


    def test_recovery_does_not_retry_unrelated_errors(self):

        requirements = [
            {
                "requirement_id": "R1",
                "requirement": "Python",
                "kind": "skill",
                "priority": "required",
                "job_quote": "Python",
                "retrieved_evidence": []
            }
        ]

        self.ollama_client.generate_json.side_effect = (
            OllamaError("Ollama unavailable.")
        )

        with self.assertRaises(OllamaError):

            self.client.assess_batch_with_recovery(
                requirements
            )

        self.assertEqual(
            self.ollama_client.generate_json.call_count,
            1
        )
    def test_extract_multiline_requirements(self):

        description = """
Required skills:
- Python
- SQL
- Database management

Preferred skills:
- Docker
- Cloud computing

Required experience:
- Developing REST APIs.

Educational qualification:
- Bachelor's degree in Computer Science.

Preferred qualification:
- AWS certification.
"""

        requirements = (
            self.client.extract_requirements(description)
        )

        lookup = {
            item["requirement"]: item
            for item in requirements
        }

        self.assertEqual(len(requirements), 8)

        self.assertEqual(
            lookup["Python"]["priority"],
            "required"
        )

        self.assertEqual(
            lookup["Docker"]["priority"],
            "preferred"
        )

        self.assertEqual(
            lookup["Developing REST APIs"]["kind"],
            "experience"
        )

        self.assertEqual(
            lookup["AWS certification."]["kind"],
            "qualification"
        )

        self.assertEqual(
            lookup["AWS certification."]["priority"],
            "preferred"
        )

        self.ollama_client.generate_json.assert_not_called()

    def test_preserve_compound_bullet_requirement(self):

        description = """
Required skills:
- Python or Java
- At least 2 years of SQL experience
"""

        requirements = (
            self.client.extract_requirements(description)
        )

        names = [
            item["requirement"]
            for item in requirements
        ]

        self.assertEqual(
            names,
            [
                "Python or Java",
                "At least 2 years of SQL experience"
            ]
        )

        self.ollama_client.generate_json.assert_not_called()
    def test_prioritized_requirement_limit(self):

        requirements = [
            {
                "requirement": f"Preferred skill {i}",
                "priority": "preferred"
            }
            for i in range(4)
        ]

        requirements += [
            {
                "requirement": f"Required skill {i}",
                "priority": "required"
            }
            for i in range(8)
        ]

        selected, unassessed = (
            self.client.select_assessment_requirements(
                requirements
            )
        )

        self.assertEqual(len(selected), 8)

        self.assertEqual(len(unassessed), 4)

        self.assertTrue(
            all(
                item["priority"] == "required"
                for item in selected
            )
        )

        self.assertTrue(
            all(
                item["priority"] == "preferred"
                for item in unassessed
            )
        )
    def test_related_teaching_skill_not_equivalent(self):

        description = """
Preferred skills:
- Smart classroom technology
"""

        requirement = (
            self.client.extract_requirements(description)[0]
        )

        requirement["retrieved_evidence"] = [
            {
                "id": "E1",
                "section": "skills",
                "text": "Google Classroom"
            }
        ]

        assessment = {
            "status": "matched",
            "evidence_ids": ["E1"],
            "explanation": "Uses digital teaching tools.",
            "preparation_topic": "Practice teaching tools."
        }

        result = (
            self.client.validate_direct_skill_evidence(
                requirement,
                assessment
            )
        )

        self.assertEqual(
            result["status"],
            "unconfirmed"
        )

        self.assertEqual(
            result["evidence_ids"],
            []

       )
    def test_explicit_only_extraction_recovery(self):

        description = """
We are seeking a qualified candidate.

Required skills:
- Python
- SQL
- FastAPI
- PostgreSQL
- Git
- Linux
- Docker
- HTML

Preferred skills:
- JavaScript
"""

        self.ollama_client.generate_json.return_value = {
            "decisions": [
                {
                    "source_id": "S99",
                    "kind": "skill",
                    "priority": "required"
                }
            ]
        }

        requirements, status = (
            self.client.extract_requirements_with_recovery(
                description
            )
        )

        self.assertEqual(
            status,
            "explicit_only_fallback"
        )

        self.assertEqual(
            len(requirements),
            9
        )

        self.assertNotIn(
            "Java",
            [
                item["requirement"]
                for item in requirements
            ]
        )
    def test_recovery_rejects_insufficient_requirements(self):

        description = """
            We are seeking a qualified candidate.

            Required skills:
            - Python
            - SQL
            """

        self.ollama_client.generate_json.side_effect = (
            OllamaError("Ollama unavailable.")
        )

        with self.assertRaises(OllamaError):

            self.client.extract_requirements_with_recovery(
                description
            )

    def test_complete_multi_batch_pipeline(self):

        import json

        skills = [
            "Python",
            "FastAPI",
            "PostgreSQL",
            "Docker",
            "Git",
            "Linux",
            "HTML",
            "JavaScript"
        ]

        resume_data = {
            "skills": skills,
            "sections": {}
        }

        description = (
            "Required skills:\n"
            + "\n".join(
                f"- {skill}"
                for skill in skills
            )
        )

        def mock_retrieve(evidence, queries, top_k):

            lookup = {
                item["text"]: item
                for item in evidence
            }

            return [
                {
                    "query": query,
                    "matches": [
                        {
                            **lookup[skill],
                            "similarity": 0.95
                        }
                    ]
                }
                for query, skill in zip(
                    queries,
                    skills
                )
            ]

        self.retriever.retrieve.side_effect = (
            mock_retrieve
        )

        def mock_generate(**kwargs):

            requirements = json.loads(
                kwargs["user_prompt"]
            )

            return {
                "assessments": [
                    component_response(item['requirement_id'], 'matched', [item['retrieved_evidence'][0]['id']], 'Resume explicitly lists the required skill.', f"Practice {item['requirement']}.")
                    for item in requirements
                ]
            }

        self.ollama_client.generate_json.side_effect = (
            mock_generate
        )

        result = self.client.match_job(
            resume_data,
            description
        )

        self.assertEqual(
            len(result["requirement_assessments"]),
            8
        )

        self.assertEqual(
            result["requirement_scope"]["assessed_count"],
            8
        )

        self.assertEqual(
            result["matched_skills"],
            skills
        )

        self.assertEqual(
            result["match_score"],
            100
        )

        self.assertEqual(
            self.ollama_client.generate_json.call_count,
            3
        )
    def test_classification_uses_original_quote_and_all_sources(self):
        import json

        duties = [
            "Provide comprehensive nursing care to patients, including assessing, planning, implementing, and evaluating individualized care plans.",
            "Administer medications, perform medical procedures, and maintain accurate patient records.",
            "Collaborate with interdisciplinary teams to develop and implement effective care strategies.",
            "Monitor patient conditions, report changes to physicians, and provide emotional support to patients and their families.",
            "Maintain a clean and safe environment, adhering to infection control policies and promoting patient safety.",
            "Participate in ongoing education and training to stay updated on best practices and industry developments."
        ]

        candidate_requirements = [
            "Required Qualification: ANM/ GNM/ BSC Nursing, with a strong academic record and relevant clinical experience.",
            "Possess excellent communication and interpersonal skills, with the ability to work effectively in a team environment.",
            "Demonstrate strong critical thinking and problem-solving skills, with the ability to prioritize tasks and manage time efficiently.",
            "Ability to work flexible hours, including evenings, weekends, and holidays, as required by the job.",
            "Commitment to delivering high-quality patient care, with a focus on patient satisfaction and outcomes.",
            "Familiarity with healthcare software and technology, with the ability to learn new systems quickly."
        ]

        description = (
            "Roles and Responsibility\n"
            + "\n".join("- " + item for item in duties)
            + "\n\nJob Requirements\n"
            + "\n".join("- " + item for item in candidate_requirements)
            + "\nIndustry Type: Hospital"
        )

        seen_sources = []

        def mock_classify(**kwargs):
            units = json.loads(kwargs["user_prompt"])
            seen_sources.extend(unit["source_id"] for unit in units)
            decisions = []

            for unit in units:
                text = unit["text"]

                if text.startswith("Industry Type:"):
                    kind, priority = "ignore", "unspecified"
                elif text in duties:
                    # Even if the model marks every duty required,
                    # mandatory candidate requirements rank ahead of them.
                    kind, priority = "responsibility", "required"
                elif text.startswith("Required Qualification:"):
                    kind, priority = "qualification", "required"
                else:
                    kind, priority = "skill", "required"

                decisions.append({
                    "source_id": unit["source_id"],
                    "kind": kind,
                    "priority": priority
                })

            return {"decisions": list(reversed(decisions))}

        self.ollama_client.generate_json.side_effect = mock_classify

        requirements, status = (
            self.client.extract_requirements_with_recovery(description)
        )

        self.assertEqual(status, "standard")
        self.assertEqual(len(requirements), 12)
        self.assertEqual(len(seen_sources), 13)
        self.assertEqual(len(set(seen_sources)), 13)
        self.assertGreater(self.ollama_client.generate_json.call_count, 1)

        self.assertEqual(requirements[0]["job_quote"], duties[0])
        self.assertEqual(requirements[0]["requirement"], duties[0])

        for item in requirements:
            self.assertIn(item["job_quote"], description)

        selected, unassessed = (
            self.client.select_assessment_requirements(requirements)
        )

        self.assertEqual(len(selected), 8)
        self.assertEqual(len(unassessed), 4)
        self.assertEqual(selected[0]["kind"], "qualification")
        self.assertEqual(
            selected[0]["job_quote"], candidate_requirements[0]
        )
        self.assertEqual(
            {item["job_quote"] for item in unassessed}, set(duties[2:])
        )

    def test_source_units_preserve_alternatives_and_wrapping(self):

        description = (
            "Job Requirements:\n"
            "\u2022 Bachelor of Nursing or equivalent, with\n"
            "  at least one year of clinical experience.\n"
            "\u2022 Python or Java\n"
            "\u2022 Communication skills\n"
        )

        units = self.client.build_job_source_units(description)

        self.assertEqual(len(units), 3)
        self.assertEqual(units[0]["heading"], "Job Requirements:")
        self.assertEqual(
            units[0]["text"],
            "Bachelor of Nursing or equivalent, with\n"
            "  at least one year of clinical experience."
        )
        self.assertEqual(units[1]["text"], "Python or Java")

        for unit in units:
            self.assertIn(unit["text"], description)

    def test_reject_unknown_job_source_id(self):

        self.ollama_client.generate_json.return_value = {
            "decisions": [
                {
                    "source_id": "S99",
                    "kind": "skill",
                    "priority": "required"
                }
            ]
        }

        with self.assertRaises(OllamaError):
            self.client.extract_requirements("The candidate must know Python.")

        self.assertEqual(self.ollama_client.generate_json.call_count, 2)

    def test_reject_duplicate_job_source_id(self):

        decision = {
            "source_id": "S1",
            "kind": "skill",
            "priority": "required"
        }

        self.ollama_client.generate_json.return_value = {
            "decisions": [decision, decision]
        }

        with self.assertRaises(OllamaError):
            self.client.extract_requirements("The candidate must know Python.")

    def test_reject_missing_job_source_id(self):

        self.ollama_client.generate_json.return_value = {
            "decisions": [{
                "source_id": "S1",
                "kind": "skill",
                "priority": "required"
            }]
        }

        with self.assertRaises(OllamaError):
            self.client.extract_requirements(
                "Must know Python.\nMust know SQL."
            )

    def test_recover_invalid_source_classification(self):

        self.ollama_client.generate_json.side_effect = [
            {
                "decisions": [{
                    "source_id": "S99",
                    "kind": "skill",
                    "priority": "required"
                }]
            },
            {
                "decisions": [{
                    "source_id": "S1",
                    "kind": "skill",
                    "priority": "required"
                }]
            }
        ]

        source = "The candidate must know Python."
        requirements = self.client.extract_requirements(source)

        self.assertEqual(len(requirements), 1)
        self.assertEqual(requirements[0]["job_quote"], source)
        self.assertEqual(self.ollama_client.generate_json.call_count, 2)

    def test_source_classification_does_not_retry_transport_failure(self):

        self.ollama_client.generate_json.side_effect = (
            OllamaError("Ollama unavailable.")
        )

        with self.assertRaises(OllamaError):
            self.client.extract_requirements("The candidate must know Python.")

        self.assertEqual(self.ollama_client.generate_json.call_count, 1)

    def test_classification_can_ignore_non_requirement(self):

        self.ollama_client.generate_json.return_value = {
            "decisions": [
                {"source_id": "S1", "kind": "ignore", "priority": "unspecified"},
                {"source_id": "S2", "kind": "skill", "priority": "required"}
            ]
        }

        result = self.client.extract_requirements(
            "We are a growing company.\nThe candidate must know Python."
        )

        self.assertEqual(len(result), 1)
        self.assertEqual(
            result[0]["job_quote"], "The candidate must know Python."
        )

    def test_unicode_bullets_keep_deterministic_skill_extraction(self):

        result = self.client.extract_requirements(
            "Required skills:\n\u2022 Python\n\u2022 SQL"
        )

        self.assertEqual(
            [item["requirement"] for item in result], ["Python", "SQL"]
        )

        self.ollama_client.generate_json.assert_not_called()


    def test_prose_units_preserve_degree_abbreviation(self):

        text = (
            "We are a school. "
            "B.Sc. Mathematics is required. "
            "The candidate must know algebra."
        )

        units = self.client.build_job_source_units(text)

        self.assertEqual(
            [item["text"] for item in units],
            [
                "We are a school.",
                "B.Sc. Mathematics is required.",
                "The candidate must know algebra."
            ]
        )

    def test_source_pipeline_scope_counts_and_quotes(self):
        import json

        lines = [
            f"- Candidate competency number {index}"
            for index in range(1, 11)
        ]

        description = "Job Requirements\n" + "\n".join(lines)
        self.retriever.retrieve.side_effect = (
            lambda evidence, queries, top_k: [
                {"query": query, "matches": []}
                for query in queries
            ]
        )

        def mock_generate(**kwargs):
            payload = json.loads(kwargs["user_prompt"])

            if "source_id" in payload[0]:
                return {
                    "decisions": [
                        {
                            "source_id": item["source_id"],
                            "kind": "skill",
                            "priority": "required"
                        }
                        for item in payload
                    ]
                }

            return {
                "assessments": [
                    component_response(item['requirement_id'], 'unconfirmed', [], 'No retrieved evidence.', 'Review the requirement.')
                    for item in payload
                ]
            }

        self.ollama_client.generate_json.side_effect = mock_generate

        result = self.client.match_job(
            {"skills": ["Python"], "sections": {}},
            description
        )

        self.assertEqual(result["requirement_scope"]["identified_count"], 10)
        self.assertEqual(result["requirement_scope"]["assessed_count"], 8)
        self.assertEqual(result["requirement_scope"]["unassessed_count"], 2)
        self.assertEqual(len(result["requirement_assessments"]), 8)
        self.assertEqual(result["match_score"], 0)

        quotes = [
            item["job_quote"]
            for item in result["requirement_assessments"]
        ]

        self.assertEqual(quotes, [line[2:] for line in lines[:8]])
        self.assertEqual(
            [
                item["job_quote"]
                for item in result["requirement_scope"]["unassessed_requirements"]
            ],
            [line[2:] for line in lines[8:]]
        )

    def test_explicit_duties_do_not_become_prior_experience(self):

        unit = {
            "source_id": "S1",
            "heading": "Recruitment",
            "text": "Assist in sourcing candidates through job portals."
        }

        for kind in ("experience", "responsibility", "skill"):
            result = self.client.normalize_source_classification(
                unit, kind, "required"
            )
            self.assertEqual(result, ("responsibility", "unspecified"))

        mandatory = {
            **unit,
            "text": "Maintain a valid nursing registration."
        }

        self.assertEqual(
            self.client.normalize_source_classification(
                mandatory, "qualification", "required"
            ),
            ("qualification", "required")
        )

    def test_candidate_criteria_rank_ahead_of_routine_duties(self):

        values = [
            {"requirement": "Routine duty", "priority": "unspecified", "kind": "responsibility"},
            {"requirement": "Preferred qualification", "priority": "preferred", "kind": "qualification"},
            {"requirement": "Required duty", "priority": "required", "kind": "responsibility"},
            {"requirement": "Required skill", "priority": "required", "kind": "skill"},
            {"requirement": "Unspecified candidate experience", "priority": "unspecified", "kind": "experience"}
        ]

        selected, _ = self.client.select_assessment_requirements(values)

        self.assertEqual(
            [item["requirement"] for item in selected],
            [
                "Required skill",
                "Required duty",
                "Unspecified candidate experience",
                "Preferred qualification",
                "Routine duty"
            ]
        )

    def test_extraction_cache_reuses_first_validated_result(self):

        first = RAGJobClient(
            ollama_client=self.ollama_client,
            retriever=self.retriever,
            use_extraction_cache=True
        )

        another_model = Mock()
        another_model.model = self.ollama_client.model
        second = RAGJobClient(
            ollama_client=another_model,
            retriever=self.retriever,
            use_extraction_cache=True
        )

        with first._extraction_cache_lock:
            first._extraction_cache.clear()
        self.addCleanup(first._extraction_cache.clear)

        source = "The candidate must know Python."
        self.ollama_client.generate_json.return_value = {
            "decisions": [{
                "source_id": "S1",
                "kind": "skill",
                "priority": "required"
            }]
        }
        another_model.generate_json.return_value = {
            "decisions": [{
                "source_id": "S1",
                "kind": "experience",
                "priority": "preferred"
            }]
        }

        requirements, status = first.extract_requirements_with_recovery(source)
        self.assertEqual(status, "standard")
        self.assertFalse(first.extraction_reused)
        baseline = first.select_assessment_requirements(requirements)
        # A caller must not be able to mutate the cached requirements.
        requirements[0]["job_quote"] = "Modified"

        reused, status = second.extract_requirements_with_recovery(source)
        self.assertTrue(second.extraction_reused)
        self.assertEqual(status, "standard")
        self.assertEqual(reused[0]["job_quote"], source)
        self.assertEqual(second.select_assessment_requirements(reused), baseline)
        another_model.generate_json.assert_not_called()

        changed = "The candidate must know SQL."
        updated, _ = second.extract_requirements_with_recovery(changed)
        self.assertFalse(second.extraction_reused)
        self.assertEqual(updated[0]["job_quote"], changed)
        another_model.generate_json.assert_called_once()

    def test_extraction_cache_does_not_reuse_explicit_only_fallback(self):

        client = RAGJobClient(
            ollama_client=self.ollama_client,
            retriever=self.retriever,
            use_extraction_cache=True
        )

        with client._extraction_cache_lock:
            client._extraction_cache.clear()
        self.addCleanup(client._extraction_cache.clear)

        description = (
            "We are a growing company.\n"
            "Required skills: Python, SQL, Git, Linux, Docker, HTML, CSS, JavaScript."
        )

        invalid = {
            "decisions": [{
                "source_id": "S99",
                "kind": "skill",
                "priority": "required"
            }]
        }

        self.ollama_client.generate_json.side_effect = [
            invalid,
            invalid,
            {"decisions": [{
                "source_id": "S1",
                "kind": "ignore",
                "priority": "unspecified"
            }]}
        ]

        _, status = client.extract_requirements_with_recovery(description)
        self.assertEqual(status, "explicit_only_fallback")

        result, status = client.extract_requirements_with_recovery(description)
        self.assertEqual(status, "standard")
        self.assertFalse(client.extraction_reused)
        self.assertEqual(len(result), 8)
        self.assertEqual(self.ollama_client.generate_json.call_count, 3)

    def test_partial_conjunctive_assessment(self):
        import json

        requirement = self.make_requirement(
            "Support attendance and leave management.",
            [
                {"id": "E1", "section": "experience",
                 "text": "Updated employee records and attendance data in Excel."}
            ]
        )

        def mock_generate(**kwargs):
            supplied = json.loads(kwargs["user_prompt"])[0]
            self.assertEqual(
                [item["text"] for item in supplied["assessment_components"]],
                ["Support attendance", "leave management."]
            )
            return {"assessments": [{
                "requirement_id": "R1",
                "components": [
                    {"component_id": "R1C1", "status": "matched", "evidence_ids": ["E1"]},
                    {"component_id": "R1C2", "status": "unconfirmed", "evidence_ids": []}
                ],
                "explanation": "All supported (contradictory model prose).",
                "preparation_topic": "Practice explaining leave management honestly."
            }]}

        self.ollama_client.generate_json.side_effect = mock_generate
        result = self.client.assess_batch([requirement])[0]

        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["evidence_ids"], ["E1"])
        self.assertIn("leave management: not confirmed", result["explanation"])
        self.assertNotIn("All supported", result["explanation"])

    @staticmethod
    def make_requirement(text, evidence, kind="responsibility"):

        return {
            "requirement_id": "R1",
            "requirement": text,
            "job_quote": text,
            "priority": "required",
            "kind": kind,
            "source_type": "classified_source_unit",
            "retrieved_evidence": evidence
        }

    def test_conjunctive_full_support_and_citation_deduplication(self):

        requirement = self.make_requirement(
            "Assist with employee onboarding and induction.",
            [{"id": "E1", "section": "experience",
              "text": "Coordinated employee onboarding and induction sessions."}]
        )

        self.ollama_client.generate_json.return_value = {"assessments": [{
            "requirement_id": "R1",
            "components": [
                {"component_id": "R1C2", "status": "matched", "evidence_ids": ["E1"]},
                {"component_id": "R1C1", "status": "matched", "evidence_ids": ["E1"]}
            ],
            "explanation": "Both supported.",
            "preparation_topic": "Practice onboarding and induction."
        }]}

        result = self.client.assess_batch([requirement])[0]

        self.assertEqual(result["status"], "matched")
        self.assertEqual(result["evidence_ids"], ["E1"])

    def test_conjunctive_rejects_missing_duplicate_and_foreign_components(self):

        requirement = self.make_requirement(
            "Support attendance and leave management.",
            [{"id": "E1", "section": "experience", "text": "Tracked attendance."}]
        )

        valid = {"component_id": "R1C1", "status": "matched", "evidence_ids": ["E1"]}

        for components in (
            [valid],
            [valid, valid],
            [valid, {**valid, "component_id": "R2C2"}],
            [valid, {"component_id": "R1C2", "status": "matched", "evidence_ids": ["E99"]}],
            [valid, {"component_id": "R1C2", "status": "matched", "evidence_ids": []}],
            [valid, {"component_id": "R1C2", "status": "unconfirmed", "evidence_ids": ["E1"]}]
        ):
            with self.subTest(components=components):
                self.ollama_client.generate_json.return_value = {"assessments": [{
                    "requirement_id": "R1",
                    "components": components,
                    "explanation": "Assessment.",
                    "preparation_topic": "Practice."
                }]}

                with self.assertRaises(OllamaError):
                    self.client.assess_batch([requirement])

    def test_alternatives_qualifications_and_duration_stay_intact(self):

        cases = [
            ("Python or Java", "skill"),
            ("Bachelor of Nursing or GNM, with valid registration", "qualification"),
            ("At least 2 years of recruitment and onboarding experience", "experience"),
            ("Provide care including assessment and evaluation", "responsibility"),
            ("Work between the manager and the customer", "responsibility")
        ]

        for text, kind in cases:
            with self.subTest(text=text):
                requirement = self.make_requirement(text, [], kind=kind)
                components = self.client.build_assessment_components(requirement)
                self.assertEqual(
                    components,
                    [{"component_id": "R1C1", "text": text}]
                )

        text = "Administer medications, perform procedures, and maintain patient records."
        components = self.client.build_assessment_components(self.make_requirement(text, []))
        self.assertEqual(
            [item["text"] for item in components],
            ["Administer medications", "perform procedures", "maintain patient records."]
        )

    def test_skills_and_degree_do_not_establish_teaching_experience(self):

        requirement = self.make_requirement(
            "Teaching English to school students",
            [
                {"id": "E1", "section": "skills", "text": "English language and grammar"},
                {"id": "E2", "section": "education", "text": "M.A. English Literature"}
            ],
            kind="experience"
        )

        self.ollama_client.generate_json.return_value = {"assessments": [
            component_response("R1", "matched", ["E1", "E2"], "Full experience.", "Practice.")
        ]}

        result = self.client.assess_batch([requirement])[0]
        self.assertEqual(result["status"], "unconfirmed")
        self.assertEqual(result["evidence_ids"], [])
        self.assertIn("does not establish performance", result["explanation"])

    def test_duty_with_knowledge_only_is_not_fully_matched(self):

        requirement = self.make_requirement(
            "Coordinate interviews.",
            [{"id": "E1", "section": "skills", "text": "Interview coordination"}]
        )

        self.ollama_client.generate_json.return_value = {"assessments": [
            component_response("R1", "matched", ["E1"], "Direct experience.", "Practice.")
        ]}

        result = self.client.assess_batch([requirement])[0]
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["evidence_ids"], ["E1"])

    def test_education_with_explicit_internship_can_support_experience(self):

        requirement = self.make_requirement(
            "Clinical internship experience.",
            [{"id": "E1", "section": "education",
              "text": "B.Sc. Nursing, including compulsory clinical internship."}],
            kind="experience"
        )

        self.ollama_client.generate_json.return_value = {"assessments": [
            component_response("R1", "matched", ["E1"], "Clinical internship.", "Practice.")
        ]}

        self.assertEqual(
            self.client.assess_batch([requirement])[0]["status"], "matched"
        )

    def test_generic_skills_suffix_can_match_explicit_listing(self):

        requirement = self.make_requirement(
            "Communication skills",
            [{"id": "E1", "section": "skills", "text": "communication"}],
            kind="skill"
        )
        requirement["source_type"] = "explicit_skill_list"

        self.ollama_client.generate_json.return_value = {"assessments": [
            component_response("R1", "unconfirmed", [], "Not confirmed.", "Practice.")
        ]}

        result = self.client.assess_batch([requirement])[0]
        self.assertEqual(result["status"], "matched")
        self.assertEqual(result["evidence_ids"], ["E1"])

    def test_cross_domain_unconfirmed_remains_uncited(self):

        requirement = self.make_requirement(
            "Maintain employee records and HR documentation.",
            [{"id": "E1", "section": "experience",
              "text": "Maintained nursing records and gave shift handovers."}]
        )

        self.ollama_client.generate_json.return_value = {"assessments": [{
            "requirement_id": "R1",
            "components": [
                {"component_id": "R1C1", "status": "unconfirmed", "evidence_ids": []},
                {"component_id": "R1C2", "status": "unconfirmed", "evidence_ids": []}
            ],
            "explanation": "Patient records are not employee records.",
            "preparation_topic": "Review HR documentation."
        }]}

        result = self.client.assess_batch([requirement])[0]
        self.assertEqual(result["status"], "unconfirmed")
        self.assertEqual(result["evidence_ids"], [])


    def test_nurse_documentation_does_not_establish_excel(self):
        requirement = self.make_requirement(
            "MS Excel knowledge.",
            [
                {"id": "E11", "section": "summary",
                 "text": "medication administration and accurate documentation, with a calm, patient-centred approach."},
                {"id": "E7", "section": "skills", "text": "medical records"},
                {"id": "E3", "section": "skills", "text": "medication administration"}
            ],
            kind="skill"
        )
        self.ollama_client.generate_json.return_value = {"assessments": [
            component_response("R1", "matched", ["E11", "E7", "E3"],
                               "Documentation implies Excel.", "Practice Excel.")
        ]}
        result = self.client.assess_batch([requirement])[0]
        self.assertEqual(result["status"], "unconfirmed")
        self.assertEqual(result["evidence_ids"], [])
        self.assertIn("not proof", result["explanation"])

    def test_excel_spelling_variants_support_basic_skill(self):
        for name in ("MS Excel", "Microsoft Excel", "Excel"):
            with self.subTest(name=name):
                requirement = self.make_requirement(
                    "MS Excel knowledge.",
                    [{"id": "E1", "section": "skills", "text": name}],
                    kind="skill"
                )
                self.ollama_client.generate_json.return_value = {"assessments": [
                    component_response("R1", "unconfirmed", [], "Not confirmed.", "Practice.")
                ]}
                result = self.client.assess_batch([requirement])[0]
                self.assertEqual(result["status"], "matched")
                self.assertEqual(result["evidence_ids"], ["E1"])

    def test_excel_verb_does_not_establish_tool(self):
        for evidence in ("I excel at documentation.", "Excel in communication.",
                         "No experience with Microsoft Excel."):
            with self.subTest(evidence=evidence):
                requirement = self.make_requirement(
                    "MS Excel knowledge.",
                    [{"id": "E1", "section": "summary", "text": evidence}],
                    kind="skill"
                )
                self.ollama_client.generate_json.return_value = {"assessments": [
                    component_response("R1", "matched", ["E1"], "Excel.", "Practice.")
                ]}
                result = self.client.assess_batch([requirement])[0]
                self.assertEqual(result["status"], "unconfirmed")
                self.assertEqual(result["evidence_ids"], [])

    def test_advanced_excel_not_auto_credited(self):
        requirement = self.make_requirement(
            "Advanced Excel proficiency.",
            [{"id": "E1", "section": "skills", "text": "MS Excel"}],
            kind="skill"
        )
        self.ollama_client.generate_json.return_value = {"assessments": [
            component_response("R1", "matched", ["E1"], "Basic listing only.", "Practice advanced tasks.")
        ]}
        self.assertEqual(self.client.assess_batch([requirement])[0]["status"], "partial")

    def test_named_activity_uses_anchor_without_erasing_activity(self):
        requirement = self.make_requirement(
            "REST API development",
            [{"id": "E1", "section": "projects", "text": "Built REST APIs with FastAPI."}],
            kind="skill"
        )
        self.ollama_client.generate_json.return_value = {"assessments": [
            component_response("R1", "matched", ["E1"], "Built REST APIs.", "Practice.")
        ]}
        self.assertEqual(self.client.assess_batch([requirement])[0]["status"], "matched")
        requirement["retrieved_evidence"] = [
            {"id": "E1", "section": "skills", "text": "REST API"}
        ]
        self.assertEqual(self.client.assess_batch([requirement])[0]["status"], "partial")
        requirement["retrieved_evidence"] = [
            {"id": "E1", "section": "experience", "text": "Built command-line tools."}
        ]
        self.assertEqual(self.client.assess_batch([requirement])[0]["status"], "unconfirmed")

    def test_direct_named_mention_stays_inside_retrieval_budget(self):
        requirement = self.make_requirement("MS Excel knowledge.", [], kind="skill")
        semantic = [
            {"id": "E2", "section": "summary", "text": "Documentation", "similarity": 0.9},
            {"id": "E3", "section": "skills", "text": "Communication", "similarity": 0.8},
            {"id": "E4", "section": "experience", "text": "Maintained records.", "similarity": 0.7}
        ]
        direct = {"id": "E1", "section": "skills", "text": "Microsoft Excel"}
        selected = self.client.prioritize_direct_evidence(requirement, semantic, [direct, *semantic])
        self.assertEqual([item["id"] for item in selected], ["E1", "E2", "E3"])
        self.assertIsNone(selected[0]["similarity"])
        self.assertEqual(selected[0]["selected_by"], "direct_skill_mention")
        self.assertEqual(self.client.prioritize_direct_evidence(requirement, semantic, semantic), semantic)

    def test_eligibility_allowance_not_scored_or_sent_to_model(self):
        description = "Required skills: MS Excel.\nFreshers are welcome."
        self.retriever.retrieve.return_value = [{"matches": []}]
        self.ollama_client.generate_json.return_value = {"assessments": [
            component_response("R1", "unconfirmed", [], "Not confirmed.", "Practice.")
        ]}
        result = self.client.match_job({"skills": ["MS Excel"], "sections": {}}, description)
        scope = result["requirement_scope"]
        self.assertEqual(scope["identified_count"], 1)
        self.assertEqual(scope["assessed_count"], 1)
        self.assertEqual(scope["eligibility_count"], 1)
        self.assertEqual(scope["eligibility_information"], ["Freshers are welcome."])
        self.assertEqual(result["match_score"], 100)
        self.assertEqual(result["retrieval"]["requirements"][0]["matches"][0]["selected_by"],
                         "direct_skill_mention")
        self.assertIsNone(result["retrieval"]["requirements"][0]["matches"][0]["similarity"])
        self.assertEqual(self.ollama_client.generate_json.call_count, 1)
        self.assertIn("informational, not scored", result["analysis_scope"])

    def test_eligibility_allowance_is_narrow(self):
        for text in ("Freshers are welcome.", "Fresh graduates can apply.",
                     "No prior work experience required.", "Experience: Freshers welcome."):
            with self.subTest(text=text):
                self.assertTrue(self.client.is_eligibility_allowance(text))
        for text in ("Freshers welcome with B.Ed.", "0–1 years of experience.",
                     "At least one year of experience.", "MBA in HR.",
                     "Freshers are welcome, but must have a nursing degree."):
            with self.subTest(text=text):
                self.assertFalse(self.client.is_eligibility_allowance(text))

    def test_eligibility_only_is_not_a_score(self):
        with self.assertRaises(ValueError):
            self.client.extract_requirements("Freshers are welcome.")
        self.ollama_client.generate_json.assert_not_called()

    def test_eligibility_cannot_satisfy_explicit_fallback_threshold(self):
        description = ("Required skills: Python, Django, Flask, Git, SQL, PostgreSQL, Docker.\n"
                       "Preferred experience: Freshers welcome.\n"
                       "Work with other teams.")
        with self.assertRaises(OllamaError):
            self.ollama_client.generate_json.side_effect = OllamaError("Unavailable.")
            self.client.extract_requirements_with_recovery(description)

    def test_screening_equivalent_practical_evidence_review(self):
        requirement = self.make_requirement(
            "Screen resumes and identify suitable candidates.",
            [{"id": "E1", "section": "experience",
              "text": "Screened resumes and shortlisted candidates against job requirements."},
             {"id": "E2", "section": "skills", "text": "resume screening"}]
        )
        initial = {"assessments": [{
            "requirement_id": "R1",
            "components": [
                {"component_id": "R1C1", "status": "matched", "evidence_ids": ["E1"]},
                {"component_id": "R1C2", "status": "partial", "evidence_ids": ["E2"]}
            ],
            "explanation": "Second part partly supported.",
            "preparation_topic": "Practice screening."
        }]}
        verified = {"decisions": [{
            "component_id": "R1C2", "supports_full": True, "evidence_id": "E1",
            "evidence_quote": "shortlisted candidates against job requirements"
        }]}
        self.ollama_client.generate_json.side_effect = [initial, verified, initial]
        budget = {"remaining": 1, "attempted": False, "failed": False, "promoted": 0}
        result = self.client.assess_batch([requirement], review_budget=budget)[0]
        self.assertEqual(result["status"], "matched")
        self.assertEqual(result["evidence_ids"], ["E1"])
        self.assertEqual(budget["promoted"], 1)
        self.assertEqual(budget["remaining"], 0)
        # No more than one optional review for the entire match.
        result = self.client.assess_batch([requirement], review_budget=budget)[0]
        self.assertEqual(result["status"], "partial")
        self.assertEqual(self.ollama_client.generate_json.call_count, 3)

    def test_partial_review_rejects_fabricated_quote_and_preserves_result(self):
        requirement = self.make_requirement(
            "Support attendance and leave management.",
            [{"id": "E1", "section": "experience", "text": "Updated attendance data in Excel."}]
        )
        initial = {"assessments": [{
            "requirement_id": "R1",
            "components": [
                {"component_id": "R1C1", "status": "matched", "evidence_ids": ["E1"]},
                {"component_id": "R1C2", "status": "partial", "evidence_ids": ["E1"]}
            ],
            "explanation": "Partial.", "preparation_topic": "Practice."
        }]}
        for review in (
            {"decisions": [{"component_id": "R1C2", "supports_full": True,
                            "evidence_id": "E1", "evidence_quote": "Managed leave requests."}]},
            {"decisions": [{"component_id": "R1C2", "supports_full": True,
                            "evidence_id": "E99", "evidence_quote": "Updated attendance data"}]},
            OllamaError("Optional review unavailable.")
        ):
            with self.subTest(review=review):
                self.ollama_client.generate_json.side_effect = [initial, review]
                budget = {"remaining": 1, "attempted": False, "failed": False, "promoted": 0}
                result = self.client.assess_batch([requirement], review_budget=budget)[0]
                self.assertEqual(result["status"], "partial")
                self.assertTrue(budget["failed"])
                self.assertEqual(budget["promoted"], 0)

    def test_partial_review_does_not_promote_unsupported_distinct_duty(self):
        requirement = self.make_requirement(
            "Support attendance and leave management.",
            [{"id": "E1", "section": "experience", "text": "Updated attendance data in Excel."}]
        )
        self.ollama_client.generate_json.side_effect = [
            {"assessments": [{
                "requirement_id": "R1",
                "components": [
                    {"component_id": "R1C1", "status": "matched", "evidence_ids": ["E1"]},
                    {"component_id": "R1C2", "status": "partial", "evidence_ids": ["E1"]}
                ], "explanation": "Partial.", "preparation_topic": "Practice."
            }]},
            {"decisions": [{"component_id": "R1C2", "supports_full": False,
                            "evidence_id": "", "evidence_quote": ""}]}
        ]
        budget = {"remaining": 1, "attempted": False, "failed": False, "promoted": 0}
        result = self.client.assess_batch([requirement], review_budget=budget)[0]
        self.assertEqual(result["status"], "partial")
        self.assertFalse(budget["failed"])
        self.assertEqual(budget["promoted"], 0)


    def test_basic_skills_in_positive_combined_list(self):
        cases = [
            ("Lesson planning", "Lesson planning and student assessment"),
            ("Classroom management", "Effective communication and classroom management skills"),
            ("Communication skills", "Clear communication and patience"),
            ("Inventory management", "Stock control, inventory management and record keeping"),
        ]
        for requirement_text, listing in cases:
            with self.subTest(requirement=requirement_text):
                requirement = self.make_requirement(requirement_text, [
                    {"id": "E1", "section": "skills", "text": listing}
                ], kind="skill")
                requirement["source_type"] = "explicit_skill_list"
                for status, ids in (("partial", ["E1"]), ("unconfirmed", [])):
                    self.ollama_client.generate_json.return_value = {"assessments": [
                        component_response("R1", status, ids, "Partial or unconfirmed.", "Practice.")
                    ]}
                    result = self.client.assess_batch([requirement])[0]
                    self.assertEqual(result["status"], "matched")
                    self.assertEqual(result["evidence_ids"], ["E1"])

    def test_negative_or_aspirational_skill_list_not_auto_matched(self):
        for text in ("Lesson planning and not classroom management",
                     "Learning Docker and Kubernetes", "No Docker experience and Python"):
            with self.subTest(text=text):
                target = "Classroom management" if "classroom" in text else "Docker"
                requirement = self.make_requirement(target, [
                    {"id": "E1", "section": "skills", "text": text}
                ], kind="skill")
                requirement["source_type"] = "explicit_skill_list"
                self.ollama_client.generate_json.return_value = {"assessments": [
                    component_response("R1", "unconfirmed", [], "Not confirmed.", "Practice.")
                ]}
                self.assertEqual(self.client.assess_batch([requirement])[0]["status"], "unconfirmed")

    def test_advanced_skill_not_promoted_from_combined_basic_list(self):
        requirement = self.make_requirement("Advanced Excel proficiency", [
            {"id": "E1", "section": "skills", "text": "MS Excel and communication"}
        ], kind="skill")
        self.ollama_client.generate_json.return_value = {"assessments": [
            component_response("R1", "partial", ["E1"], "Basic only.", "Practice.")
        ]}
        self.assertEqual(self.client.assess_batch([requirement])[0]["status"], "partial")

    def test_specific_bed_not_substituted_by_english_degrees(self):
        requirement = self.make_requirement("Bachelor of Education (B.Ed.)", [
            {"id": "E12", "section": "education", "text": "• M A IN ENGLISH LANGUAGE AND LITERATURE"},
            {"id": "E16", "section": "education", "text": "• BA IN ENGLISH LANGUAGE AND LITERATURE"}
        ], kind="qualification")
        self.ollama_client.generate_json.return_value = {"assessments": [
            component_response("R1", "matched", ["E12", "E16"], "Related degrees.", "Practice.")
        ]}
        result = self.client.assess_batch([requirement])[0]
        self.assertEqual(result["status"], "unconfirmed")
        self.assertEqual(result["evidence_ids"], [])

    def test_master_abbreviation_recognized_without_citing_bachelor(self):
        requirement = self.make_requirement("Master's degree in English Language and Literature", [
            {"id": "E12", "section": "education", "text": "• M A IN ENGLISH LANGUAGE AND LITERATURE"},
            {"id": "E16", "section": "education", "text": "• BA IN ENGLISH LANGUAGE AND LITERATURE"},
            {"id": "E8", "section": "skills", "text": "English Literature"}
        ], kind="qualification")
        self.ollama_client.generate_json.return_value = {"assessments": [
            component_response("R1", "unconfirmed", [], "Not confirmed.", "Practice.")
        ]}
        result = self.client.assess_batch([requirement])[0]
        self.assertEqual(result["status"], "matched")
        self.assertEqual(result["evidence_ids"], ["E12"])

    def test_equivalent_degree_identity_and_field_in_multiple_domains(self):
        cases = [
            ("B.Sc. Nursing", "B.Sc. Nursing, College of Nursing"),
            ("MBA in Human Resource Management (HR).", "MBA, Human Resource Management, Institute"),
            ("Bachelor's degree in Mathematics or a related subject.", "Bachelor of Science (B.Sc.), Mathematics | 2019 - 2022"),
            ("Master of Computer Applications", "M C A, University"),
            ("Bachelor of Commerce", "B.Com, College"),
            ("Master's degree in Chemistry", "M.Sc. Chemistry, University"),
        ]
        for text, evidence in cases:
            with self.subTest(requirement=text):
                requirement = self.make_requirement(text, [
                    {"id": "E1", "section": "education", "text": evidence}
                ], kind="qualification")
                self.ollama_client.generate_json.return_value = {"assessments": [
                    component_response("R1", "unconfirmed", [], "No proof.", "Practice.")
                ]}
                self.assertEqual(self.client.assess_batch([requirement])[0]["status"], "matched")

    def test_specific_degree_not_equivalent_to_other_degree_or_wrong_field(self):
        cases = [
            ("Master's degree in Chemistry", "B.Sc. Chemistry"),
            ("Master's degree in Chemistry", "M.Sc. Physics"),
            ("Master's degree in Chemistry", "M.Sc. Physics at the Chemistry College"),
            ("MBA", "MCA"),
            ("Bachelor of Education", "Bachelor of Arts in Education"),
        ]
        for text, evidence in cases:
            with self.subTest(requirement=text):
                requirement = self.make_requirement(text, [
                    {"id": "E1", "section": "education", "text": evidence}
                ], kind="qualification")
                self.ollama_client.generate_json.return_value = {"assessments": [
                    component_response("R1", "matched", ["E1"], "Similar degree.", "Practice.")
                ]}
                self.assertEqual(self.client.assess_batch([requirement])[0]["status"], "unconfirmed")

    def test_in_progress_degree_not_auto_credited(self):
        for text in ("MBA in HR", "Master's degree in Chemistry or a related subject."):
            with self.subTest(text=text):
                evidence = "MBA in HR (ongoing)" if text.startswith("MBA") else "M.Sc. Chemistry expected 2027"
                requirement = self.make_requirement(text, [
                    {"id": "E1", "section": "education", "text": evidence}
                ], kind="qualification")
                self.ollama_client.generate_json.return_value = {"assessments": [
                    component_response("R1", "matched", ["E1"], "Similar degree.", "Practice.")
                ]}
                self.assertNotEqual(self.client.assess_batch([requirement])[0]["status"], "matched")

    def test_compound_degree_conditions_not_erased(self):
        for text in ("B.Sc. Nursing with valid registration",
                     "Bachelor of Education or a teaching certificate",
                     "MBA with at least 2 years of experience",
                     "B.Sc. Nursing, with strong academic record and clinical experience"):
            with self.subTest(text=text):
                req = self.make_requirement(text, [], kind="qualification")
                self.assertIsNone(self.client.degree_target(req))

    def test_degree_retrieval_inserts_missing_anchor_without_fake_similarity(self):
        requirement = self.make_requirement("Master's degree in Chemistry", [], kind="qualification")
        direct = {"id": "E4", "section": "education", "text": "M.Sc. Chemistry"}
        related = [
            {"id": "E1", "section": "education", "text": "B.Sc. Chemistry", "similarity": 0.8},
            {"id": "E2", "section": "skills", "text": "Chemistry", "similarity": 0.7},
            {"id": "E3", "section": "experience", "text": "Worked in a laboratory", "similarity": 0.6}
        ]
        result = self.client.prioritize_direct_evidence(requirement, related, [*related, direct])
        self.assertEqual([item["id"] for item in result], ["E4", "E1", "E2"])
        self.assertIsNone(result[0]["similarity"])
        self.assertEqual(result[0]["selected_by"], "direct_degree_mention")

    def test_practical_subject_is_not_transferable_teaching_experience(self):
        for evidence in ("Taught Mathematics to Grades 5-10",
                         "Taught mathematics in English",
                         "Taught mathematics and studied English",
                         "English literature graduate and mathematics teacher"):
            with self.subTest(evidence=evidence):
                requirement = self.make_requirement("Teaching English to school students", [
                    {"id": "E1", "section": "experience", "text": evidence},
                    {"id": "E2", "section": "skills", "text": "English fluency"}
                ], kind="experience")
                self.ollama_client.generate_json.return_value = {"assessments": [
                    component_response("R1", "matched", ["E1", "E2"], "Related teaching.", "Practice.")
                ]}
                result = self.client.assess_batch([requirement])[0]
                self.assertEqual(result["status"], "unconfirmed")
                self.assertEqual(result["evidence_ids"], [])

    def test_practical_same_subject_with_actions_preserved(self):
        for evidence in ("Taught English to Grades 5-10",
                         "Delivered English lessons to school students",
                         "English language teacher, secondary school",
                         "Taught Mathematics and English to school students"):
            with self.subTest(evidence=evidence):
                requirement = self.make_requirement("Teaching English to school students", [
                    {"id": "E1", "section": "experience", "text": evidence}
                ], kind="experience")
                self.ollama_client.generate_json.return_value = {"assessments": [
                    component_response("R1", "matched", ["E1"], "Teaching.", "Practice.")
                ]}
                self.assertEqual(self.client.assess_batch([requirement])[0]["status"], "matched")

    def test_unrelated_evaluation_and_nursing_not_practical_credit(self):
        cases = [
            ("Preparing examinations and evaluating student performance.", "experience",
             ["Performed model evaluation on real-world datasets.",
              "Built interview-practice backend handling question flow and evaluation workflows."]),
            ("Screen resumes and identify suitable candidates.", "responsibility",
             ["Registered nurse with one year of experience in a medical-surgical ward.",
              "Medication administration and accurate documentation."]),
            ("Reconcile bank statements.", "responsibility",
             ["Reconciled inventory records and maintained stock reports."]),
            ("Inspect electrical panels.", "responsibility",
             ["Inspected food packaging and maintained quality records."]),
        ]
        for text, kind, sources in cases:
            with self.subTest(text=text):
                requirement = self.make_requirement(text, [
                    {"id": f"E{i}", "section": "experience", "text": value}
                    for i, value in enumerate(sources, 1)
                ], kind=kind)
                for status in ("matched", "partial"):
                    self.ollama_client.generate_json.return_value = {"assessments": [{
                        "requirement_id": "R1",
                        "components": [
                            {"component_id": component["component_id"], "status": status,
                             "evidence_ids": [s["id"] for s in requirement["retrieved_evidence"]]}
                            for component in self.client.build_assessment_components(requirement)
                        ],
                        "explanation": "Related activities.", "preparation_topic": "Practice."
                    }]}
                    result = self.client.assess_batch([requirement])[0]
                    self.assertEqual(result["status"], "unconfirmed")
                    self.assertEqual(result["evidence_ids"], [])

    def test_practical_equivalent_nouns_and_inflections_not_rejected(self):
        cases = [
            ("Screen resumes and identify suitable candidates.", "Reviewed CVs and shortlisted applicants."),
            ("Preparing examinations and evaluating student performance.", "Prepared exam papers and evaluated learners' progress."),
            ("Reconcile bank statements.", "Reconciled bank statements against ledger entries."),
            ("Inspect electrical panels.", "Inspected electrical panels during maintenance rounds."),
        ]
        for text, evidence in cases:
            with self.subTest(text=text):
                requirement = self.make_requirement(text, [
                    {"id": "E1", "section": "experience", "text": evidence}
                ])
                self.ollama_client.generate_json.return_value = {"assessments": [{
                    "requirement_id": "R1",
                    "components": [
                        {"component_id": component["component_id"], "status": "matched",
                         "evidence_ids": ["E1"]}
                        for component in self.client.build_assessment_components(requirement)
                    ],
                    "explanation": "Actual task.", "preparation_topic": "Practice."
                }]}
                self.assertEqual(self.client.assess_batch([requirement])[0]["status"], "matched")

    def test_wrong_subject_evidence_cannot_be_combined_with_qualification(self):
        requirement = self.make_requirement("Teaching English to school students", [
            {"id": "E1", "section": "experience", "text": "Taught Mathematics to school students"},
            {"id": "E2", "section": "education", "text": "MA in English Literature"}
        ], kind="experience")
        self.ollama_client.generate_json.return_value = {"assessments": [
            component_response("R1", "matched", ["E1", "E2"], "Equivalent.", "Practice.")
        ]}
        self.assertEqual(self.client.assess_batch([requirement])[0]["status"], "unconfirmed")


    def assess_mock(self, text, sources, statuses, kind="responsibility", review=None):
        requirement = self.make_requirement(text, [
            {"id": f"E{i}", "section": section, "text": value}
            for i, (section, value) in enumerate(sources, 1)
        ], kind=kind)
        components = self.client.build_assessment_components(requirement)
        self.assertEqual(len(components), len(statuses))
        initial = {"assessments": [{
            "requirement_id": "R1",
            "components": [
                {"component_id": component["component_id"], "status": status, "evidence_ids": ids}
                for component, (status, ids) in zip(components, statuses)
            ],
            "explanation": "Initial assessment.", "preparation_topic": "Practice."
        }]}
        self.ollama_client.generate_json.reset_mock(side_effect=True, return_value=True)
        budget = None
        if review is not None:
            budget = {"remaining": 1, "attempted": False, "failed": False, "promoted": 0}
            self.ollama_client.generate_json.side_effect = [initial, review]
        else:
            self.ollama_client.generate_json.return_value = initial
        result = self.client.assess_batch([requirement], review_budget=budget)[0]
        return result, budget

    def test_third_party_payment_not_candidate_experience(self):
        result, _ = self.assess_mock(
            "Maintain supplier ledgers and process vendor payments.",
            [("experience", "Maintained supplier ledgers and entered vendor invoices; the supervisor independently authorized and released all payments.")],
            [("matched", ["E1"]), ("matched", ["E1"])]
        )
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["evidence_ids"], ["E1"])
        self.assertIn("process vendor payments: not confirmed", result["explanation"])

    def test_attribution_not_specific_to_payment_or_accounting(self):
        cases = [
            ("Maintain shipment records and manage warehouse inventory.",
             "Maintained shipment records; warehouse inventory was managed by a separate team."),
            ("Monitor patient conditions and administer medications.",
             "Monitored patient conditions; the senior nurse administered medications."),
            ("Maintain application logs and deploy production services.",
             "Maintained application logs; the manager deployed production services."),
        ]
        # The first two use existing object verbs. The third verifies the
        # clause helper itself rather than asserting unrelated actions.
        for text, evidence in cases[:2]:
            with self.subTest(text=text):
                result, _ = self.assess_mock(text, [("experience", evidence)],
                                            [("matched", ["E1"]), ("matched", ["E1"])])
                self.assertEqual(result["status"], "partial")
        self.assertEqual(self.client.candidate_clauses(cases[2][1]), ["Maintained application logs"])

    def test_candidate_activity_survives_separate_manager_clause(self):
        result, _ = self.assess_mock(
            "Process vendor payments.",
            [("experience", "Processed vendor payments every week; the supervisor audited reports.")],
            [("matched", ["E1"])]
        )
        self.assertEqual(result["status"], "matched")

    def test_category_gap_exact_quote_review(self):
        for status, ids in (("matched", ["E1"]), ("unconfirmed", [])):
            with self.subTest(status=status):
                result, budget = self.assess_mock(
                    "Inspect concrete structures.",
                    [("experience", "Inspected reinforced concrete columns and checked rebar against structural drawings.")],
                    [(status, ids)], review={"decisions": [{
                        "component_id": "R1C1", "supports_full": True, "evidence_id": "E1",
                        "evidence_quote": "Inspected reinforced concrete columns"
                    }]}
                )
                self.assertEqual(result["status"], "matched")
                self.assertEqual(result["evidence_ids"], ["E1"])
                self.assertEqual(budget["promoted"], 1)

    def test_category_review_is_not_a_substring_only_promotion(self):
        result, budget = self.assess_mock(
            "Inspect concrete structures.",
            [("experience", "Inspected concrete test samples.")],
            [("matched", ["E1"])], review={"decisions": [{
                "component_id": "R1C1", "supports_full": False,
                "evidence_id": "", "evidence_quote": ""
            }]}
        )
        self.assertEqual(result["status"], "unconfirmed")
        self.assertEqual(budget["promoted"], 0)

    def test_category_review_rejects_missing_action_or_invented_quote(self):
        for quote in ("reinforced concrete columns", "Inspected concrete beams"):
            with self.subTest(quote=quote):
                result, budget = self.assess_mock(
                    "Inspect concrete structures.",
                    [("experience", "Inspected reinforced concrete columns.")],
                    [("matched", ["E1"])], review={"decisions": [{
                        "component_id": "R1C1", "supports_full": True,
                        "evidence_id": "E1", "evidence_quote": quote
                    }]}
                )
                self.assertEqual(result["status"], "unconfirmed")
                self.assertTrue(budget["failed"])

    def test_category_review_preserves_subject_and_action(self):
        cases = [
            ("Teach English to students", "Taught mathematics to school students."),
            ("Inspect electrical panels.", "Inspected food packaging."),
            ("Inspect concrete structures.", "Inspected food packaging using concrete samples."),
            ("Inspect concrete structures.", "The supervisor inspected concrete columns."),
        ]
        for text, evidence in cases:
            with self.subTest(text=text, evidence=evidence):
                source = {"id": "E1", "section": "experience", "text": evidence}
                self.assertFalse(self.client.reviewable_category_gap(text, source))

    def test_explicit_short_duration_has_partial_support(self):
        for status, ids in (("unconfirmed", []), ("matched", ["E1"])):
            with self.subTest(status=status):
                result, _ = self.assess_mock(
                    "At least 3 years of customer support experience",
                    [("summary", "Customer support associate with 18 months of support experience.")],
                    [(status, ids)], kind="experience"
                )
                self.assertEqual(result["status"], "partial")
                self.assertEqual(result["evidence_ids"], ["E1"])
                self.assertIn("not satisfaction of the minimum", result["explanation"])

    def test_short_duration_generalizes_to_another_field(self):
        result, _ = self.assess_mock(
            "Minimum 2 years of warehouse operations experience",
            [("summary", "10 months of warehouse operations experience.")],
            [("unconfirmed", [])], kind="experience"
        )
        self.assertEqual(result["status"], "partial")

    def test_duration_does_not_recover_other_fields_or_aspirations(self):
        for evidence in (
            "Customer support associate with 18 months of sales experience.",
            "Seeking 18 months of customer support experience.",
            "No customer support experience; 18 months of sales experience.",
            "18 months of support experience.",
            "0 months of customer support experience.",
        ):
            with self.subTest(evidence=evidence):
                result, _ = self.assess_mock(
                    "At least 3 years of customer support experience",
                    [("summary", evidence)], [("unconfirmed", [])], kind="experience"
                )
                self.assertEqual(result["status"], "unconfirmed")

    def test_duration_meeting_minimum_not_downgraded(self):
        result, _ = self.assess_mock(
            "At least 3 years of customer support experience",
            [("summary", "4 years of customer support experience.")],
            [("matched", ["E1"])], kind="experience"
        )
        self.assertEqual(result["status"], "matched")

    def test_assisted_calibration_partial_not_independent(self):
        for status, ids in (("unconfirmed", []), ("matched", ["E1"])):
            with self.subTest(status=status):
                result, _ = self.assess_mock(
                    "Independently calibrate measuring instruments.",
                    [("experience", "Assisted a senior technician during calibration of measuring instruments; the senior technician performed the independent calibration.")],
                    [(status, ids)]
                )
                self.assertEqual(result["status"], "partial")
                self.assertEqual(result["evidence_ids"], ["E1"])

    def test_assisted_activity_other_domain(self):
        result, _ = self.assess_mock(
            "Independently prepare financial reports.",
            [("experience", "Assisted the accountant during preparation of financial reports.")],
            [("unconfirmed", [])]
        )
        self.assertEqual(result["status"], "partial")

    def test_assisted_activity_does_not_credit_observation_or_wrong_object(self):
        for text in ("Observed calibration of measuring instruments.",
                     "Assisted during calibration of laboratory scales.",
                     "The senior technician calibrated measuring instruments.",
                     "Assisted with inventory and watched calibration of measuring instruments."):
            with self.subTest(text=text):
                result, _ = self.assess_mock(
                    "Independently calibrate measuring instruments.",
                    [("experience", text)], [("unconfirmed", [])]
                )
                self.assertEqual(result["status"], "unconfirmed")

    def test_full_independent_activity_not_downgraded_if_separately_established(self):
        result, _ = self.assess_mock(
            "Independently calibrate measuring instruments.",
            [("experience", "Assisted during calibration of measuring instruments."),
             ("experience", "Independently calibrated measuring instruments.")],
            [("matched", ["E1", "E2"])]
        )
        self.assertEqual(result["status"], "matched")

    def test_basic_named_skill_recovers_partial_from_unconfirmed(self):
        for skill, evidence in (("Advanced Excel proficiency", "MS Excel"),
                                ("Advanced AutoCAD proficiency", "AutoCAD and estimating"),
                                ("Expert Docker proficiency", "Docker")):
            with self.subTest(skill=skill):
                result, _ = self.assess_mock(
                    skill, [("skills", evidence)], [("unconfirmed", [])], kind="skill"
                )
                self.assertEqual(result["status"], "partial")
                self.assertEqual(result["evidence_ids"], ["E1"])

    def test_proficiency_does_not_credit_wrong_tool_or_negative_listing(self):
        for evidence in ("Google Sheets", "Learning Excel", "No Excel experience", "Medical records"):
            with self.subTest(evidence=evidence):
                result, _ = self.assess_mock(
                    "Advanced Excel proficiency", [("skills", evidence)],
                    [("unconfirmed", [])], kind="skill"
                )
                self.assertEqual(result["status"], "unconfirmed")



    def test_unconfirmed_empty_string_sentinel_is_no_citation(self):
        requirement = self.make_requirement(
            "Bachelor of Education (B.Ed.)", [
                {"id": "E16", "section": "education", "text": "BA in English Literature"}
            ], kind="qualification")
        self.ollama_client.generate_json.return_value = {"assessments": [
            component_response("R1", "unconfirmed", [""], "Not stated.", "Confirm qualification.")
        ]}
        result = self.client.assess_batch_with_recovery([requirement])[0]
        self.assertEqual(result["status"], "unconfirmed")
        self.assertEqual(result["evidence_ids"], [])
        self.assertEqual(self.ollama_client.generate_json.call_count, 1)
        self.assertEqual(self.client.assessment_recovery_metrics["blank_sentinels_normalized"], 1)
        self.assertEqual(self.client.assessment_recovery_metrics["failed_batches"], 0)

    def test_empty_sentinel_does_not_repair_supported_or_mixed_citations(self):
        requirement = self.make_requirement(
            "Python", [{"id": "E1", "section": "skills", "text": "Python"}], kind="skill")
        for status, evidence_ids in (
            ("matched", [""]), ("partial", [""]),
            ("unconfirmed", ["", "E1"]), ("unconfirmed", [" "]),
            ("unconfirmed", ["E99"]), ("unconfirmed", ["", ""])
        ):
            with self.subTest(status=status, ids=evidence_ids):
                self.ollama_client.generate_json.return_value = {"assessments": [
                    component_response("R1", status, evidence_ids, "Mock response.", "Practice.")
                ]}
                with self.assertRaises(OllamaError):
                    self.client.assess_batch([requirement])
        self.assertEqual(self.client.assessment_recovery_metrics["blank_sentinels_normalized"], 0)

    def test_final_constrained_retry_recovers_foreign_and_wrong_component_ids(self):
        requirement = self.make_requirement(
            "Python", [{"id": "E12", "section": "skills", "text": "Python"}], kind="skill")
        foreign = component_response("R1", "matched", ["E99"], "Wrong reference.", "Practice.")
        wrong_component = component_response("R1", "matched", ["E12"], "Wrong component.", "Practice.")
        wrong_component["components"][0]["component_id"] = "R2C1"
        good = component_response("R1", "matched", ["E12"], "Listed skill.", "Practice.")
        self.ollama_client.generate_json.side_effect = [
            {"assessments": [foreign]}, {"assessments": [wrong_component]}, {"assessments": [good]}
        ]
        result = self.client.assess_batch_with_recovery([requirement])[0]
        self.assertEqual(result["status"], "matched")
        self.assertEqual(result["evidence_ids"], ["E12"])
        calls = self.ollama_client.generate_json.call_args_list
        self.assertEqual(len(calls), 3)
        default_schema = calls[0].kwargs["schema"]
        self.assertEqual(default_schema, calls[1].kwargs["schema"])
        final_schema = calls[2].kwargs["schema"]
        self.assertEqual(final_schema["properties"]["assessments"]["maxItems"], 1)
        defs = final_schema["$defs"]
        assessment = defs["RetrievedEvidenceAssessment"]["properties"]
        component = defs["RetrievedComponentAssessment"]["properties"]
        self.assertEqual(assessment["requirement_id"]["enum"], ["R1"])
        self.assertEqual(component["component_id"]["enum"], ["R1C1"])
        self.assertEqual(component["evidence_ids"]["items"]["enum"], ["E12"])
        self.assertEqual(self.client.assessment_recovery_metrics, {
            "blank_sentinels_normalized": 0, "failed_batches": 1,
            "isolated_attempts": 1, "constrained_attempts": 1,
            "unrecovered_context_errors": 0
        })

    def test_final_schema_has_exact_count_and_no_foreign_ids_for_compound(self):
        requirement = self.make_requirement("Screen resumes and identify suitable candidates.", [
            {"id": "E3", "section": "experience", "text": "Screened resumes."},
            {"id": "E9", "section": "experience", "text": "Shortlisted candidates."}
        ])
        requirement["assessment_components"] = self.client.build_assessment_components(requirement)
        schema = self.client.isolated_response_schema(requirement)
        fields = schema["$defs"]["RetrievedEvidenceAssessment"]["properties"]
        self.assertEqual(fields["components"]["minItems"], 2)
        self.assertEqual(fields["components"]["maxItems"], 2)
        component = schema["$defs"]["RetrievedComponentAssessment"]["properties"]
        self.assertEqual(component["component_id"]["enum"], ["R1C1", "R1C2"])
        self.assertEqual(component["evidence_ids"]["items"]["enum"], ["E3", "E9"])

    def test_final_schema_supports_no_retrieved_evidence(self):
        requirement = self.make_requirement("Docker", [], kind="skill")
        requirement["assessment_components"] = self.client.build_assessment_components(requirement)
        schema = self.client.isolated_response_schema(requirement)
        component = schema["$defs"]["RetrievedComponentAssessment"]["properties"]
        self.assertEqual(component["evidence_ids"]["maxItems"], 0)
        self.assertNotIn("enum", component["evidence_ids"]["items"])

    def test_final_retry_cannot_bypass_duplicate_component_validation(self):
        requirement = self.make_requirement("Screen resumes and identify suitable candidates.", [
            {"id": "E1", "section": "experience", "text": "Screened resumes and shortlisted candidates."}
        ])
        bad = {"assessments": [{
            "requirement_id": "R1",
            "components": [
                {"component_id": "R1C1", "status": "matched", "evidence_ids": ["E1"]},
                {"component_id": "R1C1", "status": "matched", "evidence_ids": ["E1"]}
            ], "explanation": "Duplicate.", "preparation_topic": "Practice."
        }]}
        self.ollama_client.generate_json.return_value = bad
        with self.assertRaises(OllamaError):
            self.client.assess_batch_with_recovery([requirement])
        self.assertEqual(self.ollama_client.generate_json.call_count, 3)
        self.assertEqual(self.client.assessment_recovery_metrics["unrecovered_context_errors"], 1)

    def test_no_final_retry_for_transport_failure_during_isolation(self):
        requirement = self.make_requirement(
            "Python", [{"id": "E1", "section": "skills", "text": "Python"}], kind="skill")
        self.ollama_client.generate_json.side_effect = [
            {"assessments": [component_response("R1", "matched", ["E99"], "Invalid.", "Practice.")]},
            OllamaError("Ollama unavailable.")
        ]
        with self.assertRaises(OllamaError):
            self.client.assess_batch_with_recovery([requirement])
        self.assertEqual(self.ollama_client.generate_json.call_count, 2)
        self.assertEqual(self.client.assessment_recovery_metrics["constrained_attempts"], 0)




    def assess_with_mocked_verdicts(self, requirement, verdicts):
        components = self.client.build_assessment_components(requirement)
        self.assertEqual(len(components), len(verdicts))
        self.ollama_client.generate_json.return_value = {"assessments": [{
            "requirement_id": "R1",
            "components": [
                {"component_id": component["component_id"], "status": status,
                 "evidence_ids": evidence_ids}
                for component, (status, evidence_ids) in zip(components, verdicts)
            ],
            "explanation": "All requirements supported.",
            "preparation_topic": "Practice."
        }]}
        return self.client.assess_batch([requirement])[0]

    def test_long_named_tool_conjunction_cannot_bypass_guard(self):
        requirement = self.make_requirement(
            "The role requires strong proficiency in Microsoft Excel, Power BI, and SQL, "
            "along with the ability to translate business requirements into meaningful analytical "
            "insights and communicate findings effectively to stakeholders and leadership teams.",
            [
                {"id": "E1", "section": "summary", "text": "Hands-on experience with SQL."},
                {"id": "E2", "section": "experience", "text": "Created visualizations and extracted insights."}
            ], kind="skill"
        )
        result = self.assess_with_mocked_verdicts(requirement, [("matched", ["E1", "E2"])])
        self.assertEqual(result["status"], "partial")
        self.assertIn("Microsoft Excel", result["explanation"])
        self.assertIn("Power BI", result["explanation"])
        self.assertNotIn("All requirements supported", result["explanation"])

    def test_named_tool_conjunction_keeps_supported_components(self):
        requirement = self.make_requirement(
            "Strong proficiency in Python, SQL, and Docker.",
            [{"id": "E1", "section": "experience", "text": "Built projects using Python and SQL."}],
            kind="skill"
        )
        result = self.assess_with_mocked_verdicts(requirement, [("matched", ["E1"])] * 3)
        self.assertEqual(result["status"], "partial")
        self.assertIn("Docker: not confirmed", result["explanation"])

    def test_named_tool_conjunction_full_support_preserved(self):
        requirement = self.make_requirement(
            "Strong proficiency in Python, SQL, and Docker.",
            [{"id": "E1", "section": "experience", "text": "Built projects using Python, SQL and Docker."}],
            kind="skill"
        )
        result = self.assess_with_mocked_verdicts(requirement, [("matched", ["E1"])] * 3)
        self.assertEqual(result["status"], "matched")

    def test_named_tool_with_purpose_is_not_proven_by_related_work(self):
        requirement = self.make_requirement(
            "Working knowledge of Power BI for dashboard development, data visualization, and reporting.",
            [{"id": "E1", "section": "projects", "text": "Built a dashboard using Python and Flask."},
             {"id": "E2", "section": "experience", "text": "Created data visualizations."}],
            kind="skill"
        )
        result = self.assess_with_mocked_verdicts(
            requirement, [("matched", ["E1"]), ("matched", ["E2"]), ("unconfirmed", [])]
        )
        self.assertEqual(result["status"], "partial")
        self.assertIn("Working knowledge of Power BI for dashboard development: not confirmed", result["explanation"])
        self.assertEqual(result["evidence_ids"], ["E2"])

    def test_named_tool_with_purpose_positive_evidence(self):
        requirement = self.make_requirement(
            "Working knowledge of Power BI for dashboard development.",
            [{"id": "E1", "section": "experience", "text": "Built Power BI dashboards."}],
            kind="skill"
        )
        result = self.assess_with_mocked_verdicts(requirement, [("matched", ["E1"])])
        self.assertEqual(result["status"], "matched")

    def test_named_examples_and_alternatives_not_mandatory_lists(self):
        for text in (
            "Knowledge of Python or Java.",
            "Familiarity with software such as Excel and Power BI.",
            "Basic knowledge of recruitment and HR operations."
        ):
            with self.subTest(text=text):
                requirement = self.make_requirement(text, [], kind="skill")
                self.assertEqual(self.client.explicit_named_constraints(requirement), [])

    def test_nominal_automation_requires_requested_activity(self):
        requirement = self.make_requirement(
            "Experience in data modeling, reporting automation, and data quality management.",
            [{"id": "E1", "section": "experience", "text": "Performed predictive modeling and preprocessing."},
             {"id": "E2", "section": "experience", "text": "Created visualizations and reports manually."}],
            kind="experience"
        )
        result = self.assess_with_mocked_verdicts(requirement, [("matched", ["E1", "E2"])] * 3)
        self.assertEqual(result["status"], "partial")
        self.assertIn("reporting automation: not confirmed", result["explanation"])

    def test_automation_object_and_action_must_be_linked(self):
        examples = [
            ("Automated monthly reports.", True),
            ("Implemented reporting automation for management.", True),
            ("Automated backup jobs; created reports manually.", False),
            ("Automated database backups for monthly reports.", False),
            ("Implemented automation of recurring reports.", True),
            ("Created reports and automated database backups.", False),
            ("The supervisor automated reports.", False),
            ("Planned reporting automation for the next quarter.", False),
        ]
        for text, expected in examples:
            with self.subTest(text=text):
                requirement = self.make_requirement(
                    "Experience in reporting automation.",
                    [{"id": "E1", "section": "experience", "text": text}],
                    kind="experience"
                )
                result = self.assess_with_mocked_verdicts(requirement, [("matched", ["E1"])])
                self.assertEqual(result["status"], "matched" if expected else "unconfirmed")

    def test_automation_guard_generalizes_to_other_objects(self):
        for text, expected in [
            ("Automated invoice processing.", "matched"),
            ("Processed invoices manually.", "unconfirmed"),
            ("Automated shipment tracking.", "unconfirmed")
        ]:
            with self.subTest(text=text):
                requirement = self.make_requirement(
                    "Experience in invoice processing automation.",
                    [{"id": "E1", "section": "experience", "text": text}], kind="experience"
                )
                result = self.assess_with_mocked_verdicts(requirement, [("matched", ["E1"])])
                self.assertEqual(result["status"], expected)

    def test_unconfirmed_related_degree_recommends_eligibility_check(self):
        requirement = self.make_requirement(
            "Bachelor's degree in Supply Chain Management, Information Systems, "
            "Business Administration, or a related discipline.",
            [{"id": "E1", "section": "education", "text": "B.Sc. Mathematics"}],
            kind="qualification"
        )
        result = self.assess_with_mocked_verdicts(requirement, [("unconfirmed", [])])
        self.assertEqual(result["status"], "unconfirmed")
        self.assertEqual(result["evidence_ids"], [])
        self.assertIn("Confirm whether your stated qualification", result["preparation_topic"])
        self.assertIn("employer", result["explanation"])


    def test_scoped_extraction_cache_requires_identity_and_owner(self):
        self.client._extraction_cache.clear()
        self.addCleanup(self.client._extraction_cache.clear)
        source = "The candidate must know Python."
        self.ollama_client.num_ctx = 4096
        self.ollama_client.generate_json.return_value = {
            "decisions": [{"source_id": "S1", "kind": "skill", "priority": "required"}]
        }

        def client_for(scope, identity):
            client = RAGJobClient(
                ollama_client=self.ollama_client, retriever=self.retriever,
                use_extraction_cache=True, cache_scope=scope
            )
            client._scoped_extraction_identity = identity
            return client

        identity = ("version", "a" * 64)
        first = client_for((1, 10, 20), identity)
        expected, _ = first.extract_requirements_with_recovery(source)
        same_job = client_for((1, 11, 20), identity)
        actual, _ = same_job.extract_requirements_with_recovery(source)
        self.assertEqual(expected, actual)
        self.assertTrue(same_job.extraction_reused)
        self.assertEqual(self.ollama_client.generate_json.call_count, 1)

        for scope, model_identity in (
            ((2, 10, 20), identity),
            ((1, 10, 21), identity),
            ((1, 10, 20), ("version", "b" * 64)),
            ((1, 10, 20), None)
        ):
            changed = client_for(scope, model_identity)
            changed.extract_requirements_with_recovery(source)
            self.assertFalse(changed.extraction_reused)
        self.assertEqual(self.ollama_client.generate_json.call_count, 5)

    def test_match_reports_numeric_stage_timings_without_changing_score(self):
        # Explicit lists and a mocked context keep the scoring and
        # observability test independent of an installed local model.
        self.retriever.retrieve.return_value = [{
            "query": "Python. Python",
            "matches": [{"id": "E1", "section": "skills", "text": "Python",
                         "similarity": 0.9}]
        }]
        self.ollama_client.generate_json.return_value = {"assessments": [
            component_response("R1", "matched", ["E1"], "Supported.", "Practice.")
        ]}
        result = self.client.match_job(
            {"skills": ["Python"], "sections": {}}, "Required skills: Python."
        )
        self.assertEqual(result["match_score"], 100)
        self.assertEqual(result["requirement_assessments"][0]["evidence_ids"], ["E1"])
        metrics = result["performance"]
        for stage in ("setup", "extraction", "retrieval", "assessment", "format", "total"):
            self.assertGreaterEqual(metrics[stage + "_seconds"], 0)
        self.assertFalse(metrics["extraction_reused"])


    def test_scoped_repeated_match_reuses_only_inputs_not_assessment(self):
        import json
        from backend.app.services.analysis.embedding_client import EmbeddingClient
        from backend.app.services.analysis.evidence_retriever import EvidenceRetriever
        EmbeddingClient._cache.clear()
        self.client._extraction_cache.clear()
        self.addCleanup(EmbeddingClient._cache.clear)
        self.addCleanup(self.client._extraction_cache.clear)
        self.ollama_client.num_ctx = 4096
        embed_calls = []
        assessment_prompts = []
        extraction_calls = []

        def open_request(request, **kwargs):
            if request.full_url.endswith("/api/version"):
                result = {"version": "0.14.0"}
            elif request.full_url.endswith("/api/tags"):
                result = {"models": [
                    {"name": "nomic-embed-text:v1.5", "digest": "a" * 64},
                    {"name": "qwen3:4b", "digest": "b" * 64}
                ]}
            else:
                payload = json.loads(request.data.decode())
                embed_calls.append(payload)
                result = {"embeddings": [[1.0, 2.0, 3.0] for _ in payload["input"]]}
            response = Mock()
            response.read.return_value = json.dumps(result).encode()
            response.__enter__ = lambda _: response
            response.__exit__ = lambda *_: False
            return response

        def generate(**kwargs):
            payload = json.loads(kwargs["user_prompt"])
            if "source_id" in payload[0]:
                extraction_calls.append(payload)
                return {"decisions": [
                    {"source_id": item["source_id"], "kind": "skill", "priority": "required"}
                    for item in payload
                ]}
            assessment_prompts.append(kwargs["user_prompt"])
            return {"assessments": [
                component_response("R1", "matched", ["E1"], "Supported.", "Practice.")
            ]}

        self.ollama_client.generate_json.side_effect = generate
        results = []
        for _ in range(2):
            embedding = EmbeddingClient(expected_dimensions=3)
            embedding._opener = Mock()
            embedding._opener.open.side_effect = open_request
            client = RAGJobClient(
                ollama_client=self.ollama_client,
                retriever=EvidenceRetriever(embedding_client=embedding),
                use_extraction_cache=True, cache_scope=(1, 10, 20)
            )
            results.append(client.match_job({"skills": ["Python"], "sections": {}},
                                            "The candidate must know Python."))
        first, second = results
        self.assertEqual(first["match_score"], second["match_score"])
        self.assertEqual(first["retrieval"], second["retrieval"])
        self.assertEqual(first["requirement_assessments"], second["requirement_assessments"])
        self.assertEqual(len(embed_calls), 2)
        self.assertEqual(len(extraction_calls), 1)
        self.assertEqual(len(assessment_prompts), 2)
        self.assertEqual(assessment_prompts[0], assessment_prompts[1])
        self.assertTrue(second["performance"]["extraction_reused"])
        self.assertEqual(second["performance"]["embedding_cache"]["document_hits"], 1)
        self.assertEqual(second["performance"]["embedding_cache"]["query_hits"], 1)


if __name__ == "__main__":

    unittest.main()
