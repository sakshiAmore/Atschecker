from io import BytesIO

from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.main import app
from app.pdf_generator import _bold_pdf_numbers, _split_entry_parts, latex_bold_numbers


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
    assert len(PdfReader(BytesIO(response.content)).pages) == 1


def test_long_tailored_pdf_stays_on_one_page():
    document = Document()
    document.add_paragraph("Jane Doe")
    document.add_paragraph("Skills")
    document.add_paragraph("Python, SQL")
    document.add_paragraph("Experience")
    for index in range(40):
        document.add_paragraph(
            f"Built Python and SQL data pipeline {index + 1}, "
            "improved processing speed and delivered measurable results."
        )
    buffer = BytesIO()
    document.save(buffer)

    response = client.post(
        "/api/tailored-pdf",
        data={"job_description": "Python developer with SQL experience."},
        files={
            "resume": (
                "long-resume.docx",
                buffer.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )

    assert response.status_code == 200
    assert len(PdfReader(BytesIO(response.content)).pages) == 1


def test_pdf_keeps_existing_resume_content():
    document = Document()
    document.add_paragraph("Jane Doe")
    document.add_paragraph("Professional Summary")
    document.add_paragraph("Python developer")
    document.add_paragraph("Hobbies")
    document.add_paragraph("Photography and hiking")
    buffer = BytesIO()
    document.save(buffer)

    response = client.post(
        "/api/tailored-pdf",
        data={"job_description": "Python developer with production experience."},
        files={
            "resume": (
                "resume.docx",
                buffer.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )

    assert response.status_code == 200
    extracted = "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(response.content)).pages)
    assert "Photography and hiking" in extracted


def test_tailored_latex_download_matches_resume_structure():
    document = Document()
    document.add_paragraph("Jane Doe")
    document.add_paragraph("jane@example.com")
    document.add_paragraph("Skills")
    document.add_paragraph("Python, SQL")
    document.add_paragraph("Experience")
    document.add_paragraph("Built Python APIs")
    buffer = BytesIO()
    document.save(buffer)

    response = client.post(
        "/api/tailored-latex",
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
    latex = response.text
    assert r"\documentclass" in latex
    assert r"\begin{document}" in latex
    assert "Jane Doe" in latex
    assert "SKILLS" in latex
    assert "EXPERIENCE" in latex


def test_tailored_pdf_formats_experience_entries():
    document = Document()
    document.add_paragraph("Jane Doe")
    document.add_paragraph("jane@example.com")
    document.add_paragraph("Experience")
    document.add_paragraph("Software Engineer | Acme | 2023-Present")
    document.add_paragraph("Built production APIs used by 10,000 customers.")
    buffer = BytesIO()
    document.save(buffer)

    response = client.post(
        "/api/tailored-pdf",
        data={"job_description": "Python developer with API experience."},
        files={
            "resume": (
                "resume.docx",
                buffer.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )

    assert response.status_code == 200
    assert len(PdfReader(BytesIO(response.content)).pages) == 1
    text = "\n".join(
        page.extract_text() or ""
        for page in PdfReader(BytesIO(response.content)).pages
    )
    assert "Software Engineer" in text
    assert "Built production APIs" in text


def test_professional_experience_and_projects_are_separated():
    document = Document()
    document.add_paragraph("Jane Doe")
    document.add_paragraph("jane@example.com")
    document.add_paragraph("PROFESSIONAL EXPERIENCE")
    document.add_paragraph("Data Scientist Intern | Unilied Mentor | 2024 - Jul 2024")
    document.add_paragraph("Analyzed 100K+ records using Python and SQL.")
    document.add_paragraph("PROJECTS")
    document.add_paragraph("Customer Churn Analysis | Python, Pandas, Scikit-learn")
    document.add_paragraph("Built a churn model and deployed a dashboard.")
    buffer = BytesIO()
    document.save(buffer)

    response = client.post(
        "/api/tailored-pdf",
        data={"job_description": "Python data scientist with SQL experience."},
        files={
            "resume": (
                "resume.docx",
                buffer.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )

    assert response.status_code == 200
    text = "\n".join(
        page.extract_text() or ""
        for page in PdfReader(BytesIO(response.content)).pages
    )
    assert "PROFESSIONAL EXPERIENCE" in text
    assert "Data Scientist Intern" in text
    assert "PROJECTS" in text
    assert "Customer Churn Analysis" in text


def test_resume_entry_formatting_helpers():
    title, subtitle = _split_entry_parts(
        "Data Analyst Intern | Unilied Mentor | May 2024 - Jul 2024"
    )
    assert title == "Data Analyst Intern"
    assert subtitle == "Unilied Mentor | May 2024 - Jul 2024"
    assert "<b>100K+</b>" in _bold_pdf_numbers("Analyzed 100K+ records")
    assert r"\textbf{2024}" in latex_bold_numbers("Data Analyst 2024")

