import unittest

from backend.app.services.skill_extractor import extract_skills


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

if __name__ == "__main__":
    unittest.main()