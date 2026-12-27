import unittest

from backend.app.services.skill_extractor import extract_skills
from backend.app.services.resume_sections import extract_sections


class TestSkillExtractor(unittest.TestCase):

    def test_accountant_resume(self):

        result = extract_skills([
            "Accounting Software: Tally (TallyPrime / Tally.ERP 9)",

            "Taxation & Compliance: GST (GSTR-1, GSTR-3B filing, input tax credit reconciliation)",

            "Spreadsheets & Tools: Microsoft Excel (VLOOKUP, Pivot Tables, financial formulas)",

            "Core Competencies: Financial Reporting, General Ledger Maintenance, Accounts Payable/Receivable, Bank Reconciliation"
        ])

        expected = [
            "Tally (TallyPrime / Tally.ERP 9)",

            "GST (GSTR-1, GSTR-3B filing, input tax credit reconciliation)",

            "Microsoft Excel (VLOOKUP, Pivot Tables, financial formulas)",

            "Financial Reporting",
            "General Ledger Maintenance",
            "Accounts Payable/Receivable",
            "Bank Reconciliation"
        ]

        self.assertEqual(result, expected)

    def test_technical_skills(self):

        result = extract_skills([
            "Languages: Python, C++, C#, Java",
            "Backend: FastAPI, Django",
            "Frameworks: .NET"
        ])

        self.assertEqual(result, [
            "Python",
            "C++",
            "C#",
            "Java",
            "FastAPI",
            "Django",
            ".NET"
        ])

    def test_duplicate_skills(self):

        result = extract_skills([
            "Python, SQL",
            "PYTHON, sql",
            "FastAPI"
        ])

        self.assertEqual(result, [
            "Python",
            "SQL",
            "FastAPI"
        ])

    def test_multiple_separators(self):

        result = extract_skills([
            "Python | SQL; FastAPI • Docker · Git"
        ])

        self.assertEqual(result, [
            "Python",
            "SQL",
            "FastAPI",
            "Docker",
            "Git"
        ])

    def test_nested_brackets(self):

        result = extract_skills([
            "Python [NumPy, Pandas (Data Cleaning, EDA)], SQL"
        ])

        self.assertEqual(result, [
            "Python [NumPy, Pandas (Data Cleaning, EDA)]",
            "SQL"
        ])

    def test_preserve_meaningful_colon(self):

        result = extract_skills([
            "ISO 27001:2022, Risk Management"
        ])

        self.assertEqual(result, [
            "ISO 27001:2022",
            "Risk Management"
        ])

    def test_empty_skills(self):

        result = extract_skills([
            "",
            " ",
            "•"
        ])

        self.assertEqual(result, [])

    def test_wrapped_pdf_skill_line(self):

        result = extract_skills([
            "• Core Competencies: Financial Reporting, General Ledger Maintenance, Accounts Payable/Receivable, Bank",
            "Reconciliation"
        ])

        self.assertEqual(result, [
            "Financial Reporting",
            "General Ledger Maintenance",
            "Accounts Payable/Receivable",
            "Bank Reconciliation"
        ])

    def test_independent_skills_remain_separate(self):

        result = extract_skills([
            "Python",
            "FastAPI",
            "PostgreSQL",
            "Docker"
        ])

        self.assertEqual(result, [
            "Python",
            "FastAPI",
            "PostgreSQL",
            "Docker"
        ])

    def test_new_category_not_merged(self):

        result = extract_skills([
            "• Core Competencies: Financial Reporting, Bank",
            "Reconciliation",
            "Teaching Skills: Lesson Planning, Communication"
        ])

        self.assertEqual(result, [
            "Financial Reporting",
            "Bank Reconciliation",
            "Lesson Planning",
            "Communication"
        ])

    def test_data_analytics_category_labels(self):
        self.assertEqual(extract_skills([
            "Programming: Python, SQL, JavaScript, C",
            "Data Analytics & SQL: Pandas, SQL, MySQL",
            "Visualization: Matplotlib, Seaborn",
            "Machine Learning: Scikit-learn, PyTorch",
            "Web & Tools: Flask, Git"
        ]), [
            "Python", "SQL", "JavaScript", "C", "Pandas", "MySQL",
            "Matplotlib", "Seaborn", "Scikit-learn", "PyTorch", "Flask", "Git"
        ])

    def test_other_category_labels(self):
        self.assertEqual(extract_skills([
            "Frontend (supporting): React.js, HTML5",
            "Tools & Practice: Git/GitHub, VS Code",
            "Specialization: Classical Literature",
            "ISO 27001:2022"
        ]), [
            "React.js", "HTML5", "Git/GitHub", "VS Code",
            "Specialization: Classical Literature", "ISO 27001:2022"
        ])

    def test_new_analytics_category_not_merged(self):
        self.assertEqual(extract_skills([
            "• Programming: Python, SQL, JavaScript,",
            "C",
            "Data Analytics & SQL: Pandas, NumPy"
        ]), ["Python", "SQL", "JavaScript", "C", "Pandas", "NumPy"])


class TestResumeSectionExtraction(unittest.TestCase):

    def test_combined_education_and_certifications(self):
        sections = extract_sections(
            "PROJECTS\n"
            "Business reporting dashboard\n"
            "EDUCATION & CERTIFICATIONS\n"
            "Master of Science | Example University\n"
            "Bachelor of Science | Example College\n"
            "Certifications: Data Analysis | Reporting Fundamentals |\n"
            "Certificate of Presentation | Example Conference\n"
            "LANGUAGES\nEnglish"
        )
        self.assertEqual(sections, {
            "projects": ["Business reporting dashboard"],
            "education": [
                "Master of Science | Example University",
                "Bachelor of Science | Example College"
            ],
            "certifications": [
                "Data Analysis | Reporting Fundamentals |",
                "Certificate of Presentation | Example Conference"
            ],
            "languages": ["English"]
        })

    def test_reversed_combined_heading(self):
        self.assertEqual(extract_sections(
            "Certifications and Education:\n"
            "Certificate in First Aid\n"
            "Example Training Centre\n"
            "B.Sc. Nursing\n"
            "Example College\n"
            "EXPERIENCE\nStaff Nurse"
        ), {
            "certifications": [
                "Certificate in First Aid", "Example Training Centre"
            ],
            "education": ["B.Sc. Nursing", "Example College"],
            "experience": ["Staff Nurse"]
        })

    def test_combined_heading_without_inline_label(self):
        self.assertEqual(extract_sections(
            "EDUCATION & TRAINING\n"
            "B.Com\n"
            "Example College\n"
            "Certified Bookkeeper\n"
            "Example Training Institute"
        ), {
            "education": ["B.Com", "Example College"],
            "certifications": [
                "Certified Bookkeeper", "Example Training Institute"
            ]
        })

    def test_inline_credential_label_inside_education(self):
        self.assertEqual(extract_sections(
            "EDUCATION\nBachelor of Nursing\n"
            "Certifications: First Aid\nSafety training\n"
            "EXPERIENCE\nStaff Nurse"
        ), {
            "education": ["Bachelor of Nursing"],
            "certifications": ["First Aid", "Safety training"],
            "experience": ["Staff Nurse"]
        })

    def test_additional_exact_section_aliases(self):
        sections = extract_sections(
            "SKILLS\nCommunication\n"
            "AREAS OF INTEREST\nLiterature\n"
            "EXPERIENCE\nHR Intern\n"
            "ACADEMIC PROJECT\nEmployee engagement survey\n"
            "EDUCATION\nB.Com\n"
            "REGISTRATION AND CERTIFICATIONS\nFirst Aid"
        )
        self.assertEqual(sections, {
            "technical_skills": ["Communication"],
            "interests": ["Literature"],
            "experience": ["HR Intern"],
            "projects": ["Employee engagement survey"],
            "education": ["B.Com"],
            "certifications": ["First Aid"]
        })
        self.assertEqual(extract_skills(sections["technical_skills"]),
                         ["Communication"])

    def test_mixed_heading_does_not_consume_unrelated_content(self):
        self.assertEqual(extract_sections(
            "PROJECTS\nEducation and training dashboard\n"
            "Certifications: application feature\n"
            "EDUCATION\nBachelor of Science\n"
            "SKILLS AND COMPETENCIES\nPython, SQL"
        ), {
            "projects": [
                "Education and training dashboard",
                "Certifications: application feature"
            ],
            "education": ["Bachelor of Science"],
            "technical_skills": ["Python, SQL"]
        })


if __name__ == "__main__":
    unittest.main()
