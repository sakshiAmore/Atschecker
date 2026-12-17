# ATS-Friendly

A local-first ATS resume scorer and rule-based tailoring assistant. It compares a PDF or DOCX resume to a job description, explains the score, identifies keyword gaps, and creates a draft that preserves the candidate's original claims.

## Features

- PDF and DOCX resume parsing
- Explainable scoring across keywords, skills, experience, and formatting
- Missing keyword and ATS-quality recommendations
- A tailored draft that only promotes keywords already in the resume
- Updates the existing resume without removing its sections or content
- A downloadable, locally generated tailored PDF
- A matching downloadable LaTeX source file for the tailored resume
- A structured resume design with matching PDF and LaTeX section styling
- One-page PDF output with compact, role-relevant content
- A relocation statement for Mumbai/Navi Mumbai roles when the resume location is elsewhere
- Explicit "verify before adding" guidance for missing terms
- No external AI service, API key, or resume upload to a third party

## Run locally

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
python -m uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000`.

After analysis, use **Download PDF** to create a role-focused resume. The PDF
preserves the original resume structure and content, with existing skills reordered
for the target role.
It does not add unverified keywords or a "verify before adding" section.
It adds `Ready to relocate for this role/location.` only when the job description
targets Mumbai or Navi Mumbai and the resume does not indicate a local location.

## Test

```powershell
python -m pytest
```

## Scoring model

The overall score is weighted as follows:

- 45% keyword match
- 25% skills match
- 15% experience match
- 15% resume format quality

The result screen also summarizes resume quality, strengths, likely section gaps,
spelling and grammar issues, repetition, and recommended word count. Keyword
selection is limited to relevant technical and professional skills rather than
all words in the job description.

The engine uses deterministic text normalization and term extraction. It does not claim to reproduce any employer's proprietary ATS algorithm. Its recommendations are designed to help a candidate improve clarity and relevance, not fabricate qualifications.
