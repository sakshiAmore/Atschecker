from __future__ import annotations

from io import BytesIO
import re

from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from pypdf import PdfReader


ACCENT = HexColor("#236B4C")
INK = HexColor("#17211D")
MUTED = HexColor("#5A665F")
RULE = HexColor("#DCE2DC")
FONT_DIR = __import__("pathlib").Path(__file__).resolve().parent.parent / "static" / "fonts"
FONT_REGULAR = FONT_DIR / "Lato-Regular.ttf"
FONT_BOLD = FONT_DIR / "Lato-Bold.ttf"

if FONT_REGULAR.exists() and FONT_BOLD.exists():
    pdfmetrics.registerFont(TTFont("Lato", str(FONT_REGULAR)))
    pdfmetrics.registerFont(TTFont("Lato-Bold", str(FONT_BOLD)))
    PDF_FONT = "Lato"
    PDF_FONT_BOLD = "Lato-Bold"
else:
    PDF_FONT = "Helvetica"
    PDF_FONT_BOLD = "Helvetica-Bold"

SECTION_PATTERN = re.compile(
    r"(?i)^(summary|professional summary|profile|objective|experience|"
    r"professional experience|work experience|employment|education|"
    r"skills|technical skills|projects|professional projects|"
    r"academic projects|technical projects|certifications|achievements|"
    r"hobbies|interests|languages|"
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
ENTRY_TITLE_PATTERN = re.compile(
    r"(?:\||\b(?:intern|engineer|developer|analyst|associate|manager|"
    r"lead|consultant|specialist|project)\b)",
    re.I,
)


def _section_key(title: str) -> str:
    return re.sub(r"[\s:_-]+", " ", title.lower()).strip()


def _escape_pdf(text: str) -> str:
    text = (
        text.replace("\u2022", "-")
        .replace("\u25a0", "-")
        .replace("\u25aa", "-")
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
    )
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _bold_pdf_numbers(text: str) -> str:
    escaped = _escape_pdf(text)
    return re.sub(
        r"(?<![A-Za-z])(?:\d+(?:[.,]\d+)*(?:[KkMmBb]\+?|%|\+)?)?(?![A-Za-z])",
        lambda match: f"<b>{match.group(0)}</b>",
        escaped,
        flags=re.I,
    )


def _split_entry_parts(line: str) -> tuple[str, str]:
    parts = [part.strip() for part in line.split("|") if part.strip()]
    if len(parts) < 2:
        return line.strip(), ""
    title = parts[0]
    subtitle = " | ".join(parts[1:])
    return title, subtitle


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

    for font_size, leading in ((10.2, 12.2), (10.0, 12.0), (9.6, 11.5), (9.2, 11.0), (8.8, 10.6)):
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
            fontName=PDF_FONT_BOLD,
            fontSize=16,
            leading=18,
            alignment=TA_CENTER,
            textColor=INK,
            spaceAfter=3,
        )
        contact_style = ParagraphStyle(
            "ResumeContact",
            fontName=PDF_FONT,
            fontSize=8.5,
            leading=10,
            alignment=TA_CENTER,
            textColor=MUTED,
            spaceAfter=7,
        )
        section_style = ParagraphStyle(
            "ResumeSection",
            fontName=PDF_FONT_BOLD,
            fontSize=14,
            leading=16,
            textColor=ACCENT,
            spaceBefore=5,
            spaceAfter=3,
        )
        body_style = ParagraphStyle(
            "ResumeBody",
            fontName=PDF_FONT,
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
            spaceAfter=2,
        )
        entry_style = ParagraphStyle(
            "ResumeEntry",
            parent=body_style,
            fontName=PDF_FONT_BOLD,
            textColor=INK,
            spaceBefore=5,
            spaceAfter=2,
        )
        project_style = ParagraphStyle(
            "ResumeProject",
            parent=body_style,
            fontName=PDF_FONT_BOLD,
            textColor=INK,
            spaceBefore=6,
            spaceAfter=2,
        )
        subtitle_style = ParagraphStyle(
            "ResumeSubtitle",
            parent=body_style,
            fontName=PDF_FONT,
            textColor=INK,
            spaceBefore=0,
            spaceAfter=2,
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
            section_key = _section_key(section_title)
            is_experience = section_key in {
                "experience", "professional experience", "work experience", "employment"
            }
            is_projects = section_key in {
                "projects", "professional projects", "academic projects", "technical projects"
            }
            previous_was_entry = False
            for line_index, line in enumerate(body_lines):
                escaped = _escape_pdf(line)
                if line.startswith(("•", "-", "*")):
                    escaped = escaped.lstrip("•-* ").strip()
                    story.append(Paragraph(f"- {_bold_pdf_numbers(escaped)}", bullet_style))
                    previous_was_entry = False
                elif is_experience and DATE_RANGE_PATTERN.search(line):
                    if previous_was_entry:
                        story.append(Spacer(1, 2))
                    title, subtitle = _split_entry_parts(line)
                    story.append(
                        Paragraph(f"<b>{_escape_pdf(title)}</b>", entry_style)
                    )
                    if subtitle:
                        story.append(
                            Paragraph(_bold_pdf_numbers(subtitle), subtitle_style)
                        )
                    previous_was_entry = True
                elif is_projects and (
                    "|" in line
                    or re.search(r"\b(?:github|deployed|live|dashboard|model)\b", line, re.I)
                    or (
                        len(line) <= 180
                        and line_index + 1 < len(body_lines)
                        and body_lines[line_index + 1].startswith(("•", "-", "*"))
                    )
                ):
                    title, subtitle = _split_entry_parts(line)
                    story.append(
                        Paragraph(f"<b>{_escape_pdf(title)}</b>", project_style)
                    )
                    if subtitle:
                        story.append(
                            Paragraph(_bold_pdf_numbers(subtitle), subtitle_style)
                        )
                    previous_was_entry = True
                elif (is_experience or is_projects) and len(line) <= 180 and re.match(
                    r"^(built|developed|designed|implemented|created|managed|led|"
                    r"automated|reduced|increased|improved|delivered|launched|"
                    r"collaborated|analyzed|maintained|optimized|trained)",
                    line,
                    re.I,
                ):
                    story.append(Paragraph(f"- {_bold_pdf_numbers(escaped)}", bullet_style))
                    previous_was_entry = False
                elif (
                    is_experience
                    and ENTRY_TITLE_PATTERN.search(line)
                    and len(line) <= 180
                ):
                    title, subtitle = _split_entry_parts(line)
                    story.append(
                        Paragraph(f"<b>{_escape_pdf(title)}</b>", entry_style)
                    )
                    if subtitle:
                        story.append(
                            Paragraph(_bold_pdf_numbers(subtitle), subtitle_style)
                        )
                    previous_was_entry = True
                else:
                    story.append(Paragraph(escaped, body_style))
                    previous_was_entry = False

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


def latex_bold_numbers(text: str) -> str:
    escaped = latex_escape(text)
    return re.sub(
        r"(?<![A-Za-z])(?:\d+(?:[.,]\d+)*(?:[KkMmBb]\+?|%|\+)?)?(?![A-Za-z])",
        lambda match: r"\textbf{" + match.group(0) + "}",
        escaped,
        flags=re.I,
    )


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
        section_key = _section_key(section_title)
        explicit_bullets = [line for line in body_lines if line.startswith(("•", "-", "*"))]
        plain = [line for line in body_lines if not line.startswith(("•", "-", "*"))]
        is_experience = section_key in {
            "experience", "professional experience", "work experience", "employment"
        }
        is_projects = section_key in {
            "projects", "professional projects", "academic projects", "technical projects"
        }
        if is_experience or is_projects:
            for line_index, line in enumerate(plain):
                if DATE_RANGE_PATTERN.search(line):
                    title, subtitle = _split_entry_parts(line)
                    lines.append(r"\vspace{4pt}{\bfseries " + latex_escape(title) + "}")
                    if subtitle:
                        lines.append(r"\vspace{1pt}\n" + latex_bold_numbers(subtitle))
                elif is_experience and "|" in line:
                    title, subtitle = _split_entry_parts(line)
                    lines.append(r"\vspace{4pt}{\bfseries " + latex_escape(title) + "}")
                    if subtitle:
                        lines.append(r"\vspace{1pt}\n" + latex_bold_numbers(subtitle))
                elif is_projects and (
                    "|" in line
                    or re.search(r"\b(?:github|deployed|live|dashboard|model)\b", line, re.I)
                ):
                    title, subtitle = _split_entry_parts(line)
                    lines.append(r"\vspace{5pt}{\bfseries " + latex_escape(title) + "}")
                    if subtitle:
                        lines.append(r"\vspace{1pt}\n" + latex_bold_numbers(subtitle))
                elif len(line) <= 180 and re.match(
                    r"^(built|developed|designed|implemented|created|managed|led|"
                    r"automated|reduced|increased|improved|delivered|launched|"
                    r"collaborated|analyzed|maintained|optimized|trained)",
                    line,
                    re.I,
                ):
                    lines.append(r"\begin{itemize}\item " + latex_bold_numbers(line) + r"\end{itemize}")
                else:
                    lines.append(latex_escape(line))
                lines.append(r"\vspace{2pt}")
        else:
            for line in plain:
                lines.append(latex_escape(line))
                lines.append(r"\vspace{1pt}")
        if explicit_bullets:
            lines.append(r"\begin{itemize}")
            for line in explicit_bullets:
                cleaned = re.sub(r"^[•*-]\s*", "", line).strip()
                lines.append(r"\item " + latex_bold_numbers(cleaned))
            lines.append(r"\end{itemize}")

    lines.append(r"\end{document}")
    return "\n".join(lines) + "\n"
