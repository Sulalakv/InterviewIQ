from pathlib import Path
from zipfile import ZipFile, BadZipFile
from xml.etree.ElementTree import ParseError

from pypdf import PdfReader
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException


WORD_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

MAX_DOCUMENT_XML_SIZE = 10 * 1024 * 1024


def extract_text_from_pdf(file_path: str) -> str:

    reader = PdfReader(file_path)

    text = []

    for page in reader.pages:

        page_text = page.extract_text()

        if page_text and page_text.strip():
            text.append(page_text.strip())

    return "\n".join(text)


def extract_text_from_docx(file_path: str) -> str:

    try:

        with ZipFile(file_path) as archive:

            document_info = archive.getinfo(
                "word/document.xml"
            )

            if document_info.file_size > MAX_DOCUMENT_XML_SIZE:
                raise ValueError("DOCX document is too large.")

            document_xml = archive.read(document_info)

        root = ElementTree.fromstring(
            document_xml,
            forbid_dtd=True
        )

    except (
        BadZipFile,
        KeyError,
        ParseError,
        DefusedXmlException,
        RuntimeError
    ) as error:

        raise ValueError(
            "Invalid or unsupported DOCX document."
        ) from error

    body = root.find(f"{WORD_NS}body")

    if body is None:
        raise ValueError("Invalid DOCX document structure.")

    paragraphs = []

    for paragraph in body.iter(f"{WORD_NS}p"):

        parts = []

        for element in paragraph.iter():

            if element.tag == f"{WORD_NS}t":
                parts.append(element.text or "")

            elif element.tag == f"{WORD_NS}tab":
                parts.append("\t")

            elif element.tag == f"{WORD_NS}br":
                parts.append("\n")

        paragraph_text = "".join(parts).strip()

        if paragraph_text:
            paragraphs.append(paragraph_text)

    return "\n".join(paragraphs)


def extract_resume_text(file_path: str) -> str:

    extension = Path(file_path).suffix.lower()

    if extension == ".pdf":
        return extract_text_from_pdf(file_path)

    if extension == ".docx":
        return extract_text_from_docx(file_path)

    raise ValueError(
        "Unsupported resume file format. "
        "Only PDF and DOCX files are supported."
    )