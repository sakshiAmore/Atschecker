from __future__ import annotations

from io import BytesIO

from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from pypdf import PdfReader


def create_tailored_pdf(text: str) -> bytes:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    lines = lines[:45]
    styles = getSampleStyleSheet()

    for font_size, leading in ((9.2, 11.2), (8.6, 10.4), (8.0, 9.6), (7.5, 9.0)):
        buffer = BytesIO()
        document = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=0.42 * inch,
            leftMargin=0.42 * inch,
            topMargin=0.35 * inch,
            bottomMargin=0.35 * inch,
            title="Tailored Resume",
        )
        body = ParagraphStyle(
            "ResumeBody",
            parent=styles["BodyText"],
            alignment=TA_LEFT,
            fontName="Helvetica",
            fontSize=font_size,
            leading=leading,
            spaceAfter=2,
        )
        heading = ParagraphStyle(
            "ResumeHeading",
            parent=styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=font_size + 1,
            leading=leading + 1,
            textColor="#173f2d",
            spaceBefore=5,
            spaceAfter=2,
        )

        story = []
        for line in lines:
            escaped = (
                line.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
            )
            if line.isupper():
                story.append(Paragraph(escaped, heading))
            else:
                story.append(Paragraph(escaped, body))

        document.build(story)
        pdf = buffer.getvalue()
        if len(PdfReader(BytesIO(pdf)).pages) == 1:
            return pdf

    return pdf
