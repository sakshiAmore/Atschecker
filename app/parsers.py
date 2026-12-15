from __future__ import annotations

import io

from docx import Document
from pypdf import PdfReader


MAX_FILE_SIZE = 5 * 1024 * 1024
ALLOWED_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def extract_document_text(filename: str, content_type: str, data: bytes) -> str:
    if len(data) > MAX_FILE_SIZE:
        raise ValueError("File exceeds the 5 MB limit.")
    if content_type not in ALLOWED_TYPES:
        raise ValueError("Upload a PDF or DOCX file.")

    if content_type == "application/pdf":
        reader = PdfReader(io.BytesIO(data))
        return "\n".join(page.extract_text() or "" for page in reader.pages)

    document = Document(io.BytesIO(data))
    paragraphs = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            paragraphs.append(" | ".join(cell.text for cell in row.cells))
    return "\n".join(paragraphs)

