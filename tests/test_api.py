from io import BytesIO

from docx import Document
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_analyze_docx():
    document = Document()
    document.add_paragraph("Skills")
    document.add_paragraph("Python, SQL")
    buffer = BytesIO()
    document.save(buffer)

    response = client.post(
        "/api/analyze",
        data={"job_description": "Python developer with SQL experience."},
        files={
            "resume": (
                "resume.docx",
                buffer.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )

    assert response.status_code == 200
    assert response.json()["overall_score"] >= 0


def test_rejects_unsupported_file():
    response = client.post(
        "/api/analyze",
        data={"job_description": "Python developer with production experience."},
        files={"resume": ("resume.txt", b"Python", "text/plain")},
    )

    assert response.status_code == 400
    assert "PDF or DOCX" in response.json()["detail"]


def test_tailored_pdf_download():
    document = Document()
    document.add_paragraph("Jane Doe")
    document.add_paragraph("Pune")
    document.add_paragraph("Skills")
    document.add_paragraph("Python")
    buffer = BytesIO()
    document.save(buffer)

    response = client.post(
        "/api/tailored-pdf",
        data={"job_description": "Python developer. Location: Mumbai."},
        files={
            "resume": (
                "resume.docx",
                buffer.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")

