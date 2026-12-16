import tempfile
import unittest

from pathlib import Path
from zipfile import ZipFile
from pypdf import PdfWriter

from backend.app.services.resume_parser import extract_resume_text


class TestResumeParser(unittest.TestCase):

    def create_docx(self, file_path, content):

        document_xml = f"""
        <w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
            <w:body>
                {content}
            </w:body>
        </w:document>
        """

        with ZipFile(file_path, "w") as archive:

            archive.writestr(
                "word/document.xml",
                document_xml
            )

    def test_docx_paragraph_extraction(self):

        with tempfile.TemporaryDirectory() as directory:

            file_path = Path(directory) / "resume.docx"

            self.create_docx(
                file_path,
                """
                <w:p><w:r><w:t>Accounting Professional</w:t></w:r></w:p>
                <w:p><w:r><w:t>SKILLS</w:t></w:r></w:p>
                <w:p><w:r><w:t>Tally, GST, Excel</w:t></w:r></w:p>
                """
            )

            text = extract_resume_text(str(file_path))

            self.assertIn("Accounting Professional", text)
            self.assertIn("Tally", text)
            self.assertIn("GST", text)

    def test_docx_table_extraction(self):

        with tempfile.TemporaryDirectory() as directory:

            file_path = Path(directory) / "resume.docx"

            self.create_docx(
                file_path,
                """
                <w:p>
                    <w:r><w:t>PROFESSIONAL SKILLS</w:t></w:r>
                </w:p>

                <w:tbl>
                    <w:tr>
                        <w:tc>
                            <w:p>
                                <w:r><w:t>Python</w:t></w:r>
                            </w:p>
                        </w:tc>
                        <w:tc>
                            <w:p>
                                <w:r><w:t>FastAPI</w:t></w:r>
                            </w:p>
                        </w:tc>
                    </w:tr>
                </w:tbl>

                <w:p>
                    <w:r><w:t>EDUCATION</w:t></w:r>
                </w:p>
                """
            )

            text = extract_resume_text(str(file_path))

            self.assertIn("Python", text)
            self.assertIn("FastAPI", text)

            self.assertLess(
                text.index("PROFESSIONAL SKILLS"),
                text.index("Python")
            )

            self.assertLess(
                text.index("FastAPI"),
                text.index("EDUCATION")
            )

    def test_empty_pdf(self):

        with tempfile.TemporaryDirectory() as directory:

            file_path = Path(directory) / "empty.pdf"

            writer = PdfWriter()

            writer.add_blank_page(width=595, height=842)

            with open(file_path, "wb") as file:
                writer.write(file)

            text = extract_resume_text(str(file_path))

            self.assertEqual(text, "")

    def test_unsupported_file_format(self):

        with self.assertRaises(ValueError):

            extract_resume_text("resume.txt")

    def test_invalid_docx(self):

        with tempfile.TemporaryDirectory() as directory:

            file_path = Path(directory) / "invalid.docx"

            file_path.write_text("This is not a DOCX document.")

            with self.assertRaises(ValueError):

                extract_resume_text(str(file_path))


if __name__ == "__main__":
    unittest.main()