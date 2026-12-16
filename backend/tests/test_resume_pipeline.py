
import unittest

from backend.app.services.resume_sections import extract_sections
from backend.app.services.skill_extractor import extract_skills
from backend.app.services.analysis.rule_based_client import RuleBasedClient


class TestResumePipeline(unittest.TestCase):

    def setUp(self):
        self.client = RuleBasedClient()

    def process_resume(self, text):

        sections = extract_sections(text)

        skills = extract_skills(
            sections.get("technical_skills", [])
        )

        resume_data = {
            "sections": sections,
            "skills": skills
        }

        analysis = self.client.analyze_resume(resume_data)

        return sections, skills, analysis

    def validate_analysis(self, analysis):

        self.assertGreaterEqual(
            analysis["overall_score"], 0
        )

        self.assertLessEqual(
            analysis["overall_score"], 100
        )

        self.assertGreaterEqual(
            analysis["ats_score"], 0
        )

        self.assertLessEqual(
            analysis["ats_score"], 100
        )

        self.assertEqual(
            analysis["missing_skills"], []
        )

    def test_software_developer(self):

        text = """
        PROFESSIONAL SUMMARY
        Python Backend Developer

        CORE SKILLS
        Python, FastAPI, Django, PostgreSQL

        EDUCATION
        Master of Computer Applications

        PROJECTS
        InterviewIQ
        SyncNote
        """

        sections, skills, analysis = self.process_resume(text)

        self.assertEqual(len(skills), 4)
        self.assertIn("Python", skills)
        self.assertIn("FastAPI", skills)
        self.assertIn("projects", sections)

        self.validate_analysis(analysis)

    def test_accountant(self):

        text = """
        CAREER SUMMARY
        Accounting professional

        ACCOUNTING SKILLS
        Tally, GST, Microsoft Excel

        PROFESSIONAL QUALIFICATIONS
        Bachelor of Commerce

        WORK HISTORY
        Accounts Assistant
        Managed records for 50 clients

        PROFESSIONAL CERTIFICATIONS
        Tally Certification
        """

        sections, skills, analysis = self.process_resume(text)

        self.assertEqual(len(skills), 3)
        self.assertIn("Tally", skills)
        self.assertIn("GST", skills)
        self.assertIn("experience", sections)

        self.validate_analysis(analysis)

    def test_teacher(self):

        text = """
        PROFESSIONAL PROFILE
        Mathematics Teacher

        TEACHING SKILLS
        Lesson Planning, Classroom Management

        SOFT SKILLS
        Communication, Patience

        TEACHING EXPERIENCE
        Mathematics Teacher at ABC School
        Taught 120 students

        EDUCATIONAL QUALIFICATIONS
        Bachelor of Education
        """

        sections, skills, analysis = self.process_resume(text)

        self.assertEqual(len(skills), 4)
        self.assertIn("Lesson Planning", skills)
        self.assertIn("Communication", skills)
        self.assertIn("experience", sections)

        self.validate_analysis(analysis)

    def test_nurse(self):

        text = """
        PROFILE
        Registered Nurse

        CLINICAL SKILLS
        Patient Care, First Aid, Documentation

        CLINICAL EXPERIENCE
        Staff Nurse at ABC Hospital

        EDUCATION
        Bachelor of Science in Nursing

        LICENSES & CERTIFICATIONS
        Registered Nursing License
        """

        sections, skills, analysis = self.process_resume(text)

        self.assertEqual(len(skills), 3)
        self.assertIn("Patient Care", skills)
        self.assertIn("First Aid", skills)
        self.assertIn("certifications", sections)

        self.validate_analysis(analysis)

    def test_fresher(self):

        text = """
        CAREER OBJECTIVE
        Seeking an entry-level opportunity

        KEY COMPETENCIES
        Communication, Teamwork, Excel

        ACADEMIC QUALIFICATIONS
        Bachelor of Commerce

        VOLUNTEER EXPERIENCE
        College Event Coordinator

        ACADEMIC ACHIEVEMENTS
        Best Student Award
        """

        sections, skills, analysis = self.process_resume(text)

        self.assertEqual(len(skills), 3)
        self.assertIn("Teamwork", skills)
        self.assertIn("experience", sections)
        self.assertIn("achievements", sections)

        self.validate_analysis(analysis)

    def test_empty_resume(self):

        sections, skills, analysis = self.process_resume("")

        self.assertEqual(sections, {})
        self.assertEqual(skills, [])
        self.assertEqual(analysis["overall_score"], 0)
        self.assertEqual(analysis["ats_score"], 0)

        self.validate_analysis(analysis)

    def test_duplicate_skills(self):

        text = """
        CORE SKILLS
        Python, SQL, Django

        TECHNICAL SKILLS
        python, SQL, FastAPI
        """

        sections, skills, analysis = self.process_resume(text)

        self.assertEqual(len(skills), 4)

        self.validate_analysis(analysis)


if __name__ == "__main__":
    unittest.main(verbosity=2)
