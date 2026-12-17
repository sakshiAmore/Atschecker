from __future__ import annotations

from io import BytesIO
import re

from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate
from pypdf import PdfReader


ACCENT = HexColor("#236B4C")
INK = HexColor("#17211D")
MUTED = HexColor("#5A665F")
RULE = HexColor("#DCE2DC")

SECTION_PATTERN = re.compile(
    r"(?i)^(summary|professional summary|profile|objective|experience|"
    r"work experience|employment|education|skills|technical skills|"
    r"projects|certifications|achievements|hobbies|interests|languages|"
    r"awards|volunteer experience|publications|references)\s*:?\s*$"
)
CONTACT_PATTERN = re.compile(
    r"@|(?:\+?\d[\d\s().-]{7,}\d)|(?:linkedin\.com|github\.com|www\.)",
    re.I,
)
DATE_RANGE_PATTERN = re.compile(
    r"(?:19|20)\d{2}\s*(?:-|–|—|to)\s*(?:(?:19|20)\d{2}|present)",
    re.I,
)


def _escape_pdf(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _split_resume(text: str) -> tuple[str, str, list[tuple[str, list[str]]]]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return "", "", []

    first_section = next(
        (index for index, line in enumerate(lines) if SECTION_PATTERN.fullmatch(line)),
        len(lines),
    )
    header_lines = lines[:first_section]
    name = header_lines[0] if header_lines else ""
    contact_lines = [line for line in header_lines[1:] if CONTACT_PATTERN.search(line)]
    if not contact_lines:
        contact_lines = header_lines[1:4]
    contact = " | ".join(contact_lines[:4])

    sections: list[tuple[str, list[str]]] = []
    current_title = ""
    current_body: list[str] = []
    for line in lines[first_section:]:
        if SECTION_PATTERN.fullmatch(line):
            if current_title:
                sections.append((current_title, current_body))
            current_title = line.rstrip(":").strip()
            current_body = []
        elif current_title:
            current_body.append(line)
        else:
            sections.append(("Details", [line]))
    if current_title:
        sections.append((current_title, current_body))

    return name, contact, sections


def create_tailored_pdf(text: str) -> bytes:
    name, contact, sections = _split_resume(text)
    final_pdf = b""

    for font_size, leading in ((9.2, 11.4), (8.8, 10.8), (8.3, 10.2), (7.8, 9.5), (7.2, 8.8)):
        buffer = BytesIO()
        document = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=12 * mm,
            leftMargin=12 * mm,
            topMargin=10 * mm,
            bottomMargin=10 * mm,
            title=name or "Tailored Resume",
        )
        name_style = ParagraphStyle(
            "ResumeName",
            fontName="Helvetica-Bold",
            fontSize=21,
            leading=23,
            alignment=TA_CENTER,
            textColor=INK,
            spaceAfter=3,
        )
        contact_style = ParagraphStyle(
            "ResumeContact",
            fontName="Helvetica",
            fontSize=8.5,
            leading=10,
            alignment=TA_CENTER,
            textColor=MUTED,
            spaceAfter=7,
        )
        section_style = ParagraphStyle(
            "ResumeSection",
            fontName="Helvetica-Bold",
            fontSize=font_size,
            leading=leading,
            textColor=ACCENT,
            spaceBefore=5,
            spaceAfter=3,
        )
        body_style = ParagraphStyle(
            "ResumeBody",
            fontName="Helvetica",
            fontSize=font_size,
            leading=leading,
            textColor=INK,
            alignment=TA_LEFT,
            leftIndent=0,
            firstLineIndent=0,
            spaceAfter=1.5,
        )
        bullet_style = ParagraphStyle(
            "ResumeBullet",
            parent=body_style,
            leftIndent=9,
            firstLineIndent=-7,
            bulletIndent=0,
        )
        entry_style = ParagraphStyle(
            "ResumeEntry",
            parent=body_style,
            fontName="Helvetica-Bold",
            textColor=INK,
            spaceBefore=3,
            spaceAfter=1,
        )

        story = []
        if name:
            story.append(Paragraph(_escape_pdf(name), name_style))
        if contact:
            story.append(Paragraph(_escape_pdf(contact), contact_style))
        story.append(HRFlowable(width="100%", thickness=0.8, color=ACCENT, spaceAfter=4))

        for section_title, body_lines in sections:
            story.append(Paragraph(_escape_pdf(section_title.upper()), section_style))
            story.append(HRFlowable(width="100%", thickness=0.35, color=RULE, spaceAfter=2))
            for line in body_lines:
                escaped = _escape_pdf(line)
                if line.startswith(("•", "-", "*")):
                    escaped = escaped.lstrip("•-* ").strip()
                    story.append(Paragraph(f"• {escaped}", bullet_style))
                elif section_title.lower() in {
                    "experience",
                    "work experience",
                    "employment",
                } and DATE_RANGE_PATTERN.search(line):
                    story.append(Paragraph(f"<b>{escaped}</b>", entry_style))
                elif section_title.lower() in {
                    "experience",
                    "work experience",
                    "employment",
                    "projects",
                } and len(line) <= 180 and re.match(
                    r"^(built|developed|designed|implemented|created|managed|led|"
                    r"automated|reduced|increased|improved|delivered|launched|"
                    r"collaborated|analyzed|maintained|optimized|trained)",
                    line,
                    re.I,
                ):
                    story.append(Paragraph(f"• {escaped}", bullet_style))
                else:
                    story.append(Paragraph(escaped, body_style))

        document.build(story)
        final_pdf = buffer.getvalue()
        if len(PdfReader(BytesIO(final_pdf)).pages) == 1:
            return final_pdf

    return final_pdf


def latex_escape(text: str) -> str:
    replacements = (
        ("\\", r"\textbackslash{}"),
        ("&", r"\&"),
        ("%", r"\%"),
        ("$", r"\$"),
        ("#", r"\#"),
        ("_", r"\_"),
        ("{", r"\{"),
        ("}", r"\}"),
        ("~", r"\textasciitilde{}"),
        ("^", r"\textasciicircum{}"),
    )
    escaped = text
    for old, new in replacements:
        escaped = escaped.replace(old, new)
    return escaped


def create_tailored_latex(text: str) -> str:
    name, contact, sections = _split_resume(text)
    lines = [
        r"\documentclass[10pt,a4paper]{article}",
        r"\usepackage[a4paper,margin=10mm]{geometry}",
        r"\usepackage{enumitem}",
        r"\usepackage{xcolor}",
        r"\usepackage[hidelinks]{hyperref}",
        r"\definecolor{resumeaccent}{HTML}{236B4C}",
        r"\definecolor{resumeink}{HTML}{17211D}",
        r"\definecolor{resumemuted}{HTML}{5A665F}",
        r"\definecolor{resumeline}{HTML}{DCE2DC}",
        r"\pagestyle{empty}",
        r"\setlength{\parindent}{0pt}",
        r"\setlength{\parskip}{2pt}",
        r"\setlist[itemize]{leftmargin=4mm,itemsep=1pt,topsep=2pt,parsep=0pt}",
        r"\begin{document}",
        r"\color{resumeink}",
        r"\begin{center}",
    ]
    if name:
        lines.append(r"{\fontsize{21}{23}\selectfont\bfseries " + latex_escape(name) + "}")
        lines.append(r"\vspace{2pt}")
    if contact:
        lines.append(r"{\fontsize{8.5}{10}\selectfont\color{resumemuted} " + latex_escape(contact) + "}")
    lines.extend([
        r"\end{center}",
        r"\vspace{2pt}",
        r"{\color{resumeaccent}\rule{\textwidth}{0.8pt}}",
        r"\vspace{2pt}",
    ])

    for section_title, body_lines in sections:
        lines.append(r"\section*{\color{resumeaccent}" + latex_escape(section_title.upper()) + "}")
        lines.append(r"\vspace{-4pt}{\color{resumeline}\rule{\textwidth}{0.35pt}}\vspace{1pt}")
        section_key = section_title.lower()
        explicit_bullets = [line for line in body_lines if line.startswith(("•", "-", "*"))]
        plain = [line for line in body_lines if not line.startswith(("•", "-", "*"))]
        if section_key in {"experience", "work experience", "employment", "projects"}:
            for line in plain:
                if DATE_RANGE_PATTERN.search(line):
                    lines.append(r"\vspace{2pt}{\bfseries " + latex_escape(line) + "}")
                elif len(line) <= 180 and re.match(
                    r"^(built|developed|designed|implemented|created|managed|led|"
                    r"automated|reduced|increased|improved|delivered|launched|"
                    r"collaborated|analyzed|maintained|optimized|trained)",
                    line,
                    re.I,
                ):
                    lines.append(r"\begin{itemize}\item " + latex_escape(line) + r"\end{itemize}")
                else:
                    lines.append(latex_escape(line))
                lines.append(r"\vspace{1pt}")
        else:
            for line in plain:
                lines.append(latex_escape(line))
                lines.append(r"\vspace{1pt}")
        if explicit_bullets:
            lines.append(r"\begin{itemize}")
            for line in explicit_bullets:
                cleaned = re.sub(r"^[•*-]\s*", "", line).strip()
                lines.append(r"\item " + latex_escape(cleaned))
            lines.append(r"\end{itemize}")

    lines.append(r"\end{document}")
    return "\n".join(lines) + "\n"
