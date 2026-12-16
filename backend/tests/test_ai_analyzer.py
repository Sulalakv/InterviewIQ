import unittest

from backend.app.services.analysis.ai_analyzer import AIResumeAnalyzer


class TestAIAnalyzer(unittest.TestCase):

    def setUp(self):
        self.analyzer = AIResumeAnalyzer()

    def test_empty_resume(self):

        result = self.analyzer.analyze({})

        self.assertEqual(result["overall_score"], 0)
        self.assertEqual(result["ats_score"], 0)
        self.assertEqual(result["missing_skills"], [])
        self.assertEqual(result["strengths"], [])

    def test_analysis_depends_on_candidate_data(self):

        empty_result = self.analyzer.analyze({})

        resume_data = {
            "skills": [
                "Tally",
                "GST",
                "Microsoft Excel"
            ],
            "sections": {
                "summary": ["Accounting professional"],
                "education": ["Bachelor of Commerce"],
                "experience": ["Accounts Assistant"]
            }
        }

        result = self.analyzer.analyze(resume_data)

        self.assertGreater(
            result["overall_score"],
            empty_result["overall_score"]
        )

        self.assertIn(
            "Tally",
            " ".join(result["skill_analysis"])
        )

        self.assertEqual(result["missing_skills"], [])


if __name__ == "__main__":
    unittest.main()