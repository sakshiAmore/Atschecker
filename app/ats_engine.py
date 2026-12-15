from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from app.schemas import (
    AnalysisResult,
    KeywordResult,
    Recommendation,
    ResumeQuality,
    ScoreBreakdown,
)


STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has",
    "have", "in", "is", "it", "of", "on", "or", "that", "the", "to", "with",
    "will", "you", "your", "we", "our", "this", "their", "they", "able",
    "about", "across", "all", "also", "any", "based", "best", "both", "can",
    "ensure", "including", "into", "job", "must", "need", "new", "other",
    "preferred", "required", "role", "should", "using", "work", "years",
    "ability", "benefits", "business", "company", "candidate", "career",
    "client", "clients", "environment", "excellent", "experience", "help",
    "highly", "looking", "opportunity", "position", "responsibilities",
    "responsible", "team", "teams", "technology", "technologies",
}

SKILL_TERMS = {
    "aws", "azure", "gcp", "sql", "nosql", "python", "java", "javascript",
    "typescript", "react", "angular", "vue", "node", "node.js", "django",
    "flask", "fastapi", "pandas", "numpy", "tensorflow", "pytorch",
    "scikit-learn", "spark", "hadoop", "kafka", "docker", "kubernetes",
    "terraform", "ansible", "jenkins", "github", "gitlab", "linux",
    "bash", "powershell", "excel", "tableau", "powerbi", "looker",
    "snowflake", "databricks", "airflow", "mongodb", "postgresql", "mysql",
    "redis", "graphql", "rest", "api", "apis", "microservices", "ci/cd",
    "machine learning", "deep learning", "data analysis", "data science",
    "data engineering", "natural language processing", "computer vision",
    "statistics", "a/b testing", "agile", "scrum", "jira", "communication",
    "leadership", "problem solving", "project management",
}

COMMON_TYPOS = {
    "recieve": "receive",
    "seperate": "separate",
    "occured": "occurred",
    "managment": "management",
    "developement": "development",
    "experiance": "experience",
    "teh": "the",
    "adress": "address",
    "analystic": "analytic",
}

SECTION_PATTERN = re.compile(
    r"(?im)^\s*(summary|professional summary|profile|objective|experience|"
    r"work experience|employment|education|skills|technical skills|"
    r"projects|certifications|achievements)\s*:?\s*$"
)
ALL_SECTION_PATTERN = re.compile(
    r"(?im)^\s*(summary|professional summary|profile|objective|experience|"
    r"work experience|employment|education|skills|technical skills|"
    r"projects|certifications|achievements|hobbies|interests|languages|"
    r"awards|volunteer experience|publications|references)\s*:?\s*$"
)
EMAIL_PATTERN = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
PHONE_PATTERN = re.compile(r"\b(?:\+?\d[\d\s().-]{7,}\d)\b")
URL_PATTERN = re.compile(r"https?://\S+|www\.\S+", re.I)
LOCATION_PATTERN = re.compile(
    r"\b(?:mumbai|navi mumbai|pune|bangalore|bengaluru|delhi|new delhi|"
    r"hyderabad|chennai|kolkata|ahmedabad|surat|thane|nagpur|indore|"
    r"noida|gurgaon|gurugram)\b",
    re.I,
)


@dataclass(frozen=True)
class CandidateTerm:
    term: str
    importance: int
    count: int


@dataclass(frozen=True)
class QualityInsight:
    title: str
    detail: str
    count: int
    items: tuple[str, ...]


def normalize_text(text: str) -> str:
    text = text.replace("\u00a0", " ")
    text = re.sub(r"[^\w#+./-]+", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()


def extract_terms(jd_text: str) -> list[CandidateTerm]:
    normalized = normalize_text(jd_text)
    raw_tokens = re.findall(r"[a-z0-9][a-z0-9#+./-]{1,}", normalized)
    counts = Counter(
        token.strip(".-/")
        for token in raw_tokens
        if token.strip(".-/") not in STOP_WORDS
    )

    phrase_counts = Counter(
        phrase
        for phrase in SKILL_TERMS
        if len(phrase.split()) > 1 and re.search(rf"\b{re.escape(phrase)}\b", normalized)
    )

    candidates: dict[str, CandidateTerm] = {}
    for term, count in counts.items():
        if len(term) < 3 or term not in SKILL_TERMS:
            continue
        importance = 5 if count >= 3 else 4 if count == 2 else 4
        candidates[term] = CandidateTerm(term, importance, count)
    for term, count in phrase_counts.items():
        candidates[term] = CandidateTerm(term, 5, 1)

    # Requirements and qualifications are stronger signals than general JD prose.
    requirement_lines = [
        line
        for line in jd_text.splitlines()
        if re.search(r"\b(required|must|proficient|experience with|knowledge of)\b", line, re.I)
    ]
    requirement_text = normalize_text(" ".join(requirement_lines))
    for term in list(candidates):
        if term in requirement_text:
            candidates[term] = CandidateTerm(
                term,
                5,
                candidates[term].count + 1,
            )

    ranked = sorted(candidates.values(), key=lambda item: (-item.importance, -item.count, item.term))
    return ranked[:35]


def find_locations(term: str, resume_text: str) -> list[str]:
    normalized = normalize_text(resume_text)
    if term not in normalized:
        return []

    locations = []
    for match in SECTION_PATTERN.finditer(resume_text):
        section = match.group(1).lower()
        start = match.end()
        next_match = SECTION_PATTERN.search(resume_text, start)
        end = next_match.start() if next_match else len(resume_text)
        if term in normalize_text(resume_text[start:end]):
            locations.append(section.title())
    return list(dict.fromkeys(locations)) or ["Resume"]


def _score_keywords(
    terms: list[CandidateTerm], resume_text: str
) -> tuple[list[KeywordResult], list[KeywordResult]]:
    matched, missing = [], []
    normalized = normalize_text(resume_text)
    for term in terms:
        locations = find_locations(term.term, resume_text)
        result = KeywordResult(
            term=term.term,
            importance=term.importance,
            found=term.term in normalized,
            locations=locations,
        )
        (matched if result.found else missing).append(result)
    return matched, missing


def _format_score(resume_text: str) -> tuple[int, list[str]]:
    issues = []
    score = 100
    if len(resume_text) < 300:
        score -= 25
        issues.append("The resume is unusually short; add substantiated impact and relevant experience.")
    if len(SECTION_PATTERN.findall(resume_text)) < 3:
        score -= 20
        issues.append("Use clear headings for Summary, Experience, Skills, and Education.")
    if not EMAIL_PATTERN.search(resume_text):
        score -= 15
        issues.append("Add a professional email address.")
    if not PHONE_PATTERN.search(resume_text):
        score -= 10
        issues.append("Add a phone number.")
    if URL_PATTERN.search(resume_text):
        score -= 5
        issues.append("Keep links concise and ensure they are current.")
    if re.search(r"\t|[|]{2,}", resume_text):
        score -= 15
        issues.append("Avoid text boxes, tables, and complex columns that ATS parsers may misread.")
    return max(0, score), issues


def _experience_score(resume_text: str, jd_text: str) -> tuple[int, list[str]]:
    year_pattern = r"\b(\d{1,2})\s*\+?\s*years?\b"
    resume_years = [int(value) for value in re.findall(year_pattern, resume_text.lower())]
    jd_years = [int(value) for value in re.findall(year_pattern, jd_text.lower())]
    if not jd_years:
        return 75, []
    required = max(jd_years)
    candidate = max(resume_years) if resume_years else 0
    if candidate >= required:
        return 100, []
    if candidate == 0:
        return 35, ["Quantify your relevant experience with an accurate years-of-experience statement."]
    return max(40, round(candidate / required * 100)), [
        "Review whether your resume clearly states all relevant experience years."
    ]


def _quality_insights(
    resume_text: str,
    matched: list[KeywordResult],
    format_score: int,
    analyzed_file: str,
) -> tuple[str, str, list[str], list[QualityInsight], int]:
    words = re.findall(r"\b[\w#+.-]+\b", resume_text)
    word_count = len(words)
    words_per_page = max(1, round(word_count / max(1, max(1, word_count // 450))))
    strengths = []
    if matched:
        strengths.append(f"Matches {len(matched)} relevant JD keywords")
    if re.search(r"\b(?:reduced|increased|improved|saved|grew|delivered|built|launched)\b.{0,80}\b\d+%?\b", resume_text, re.I):
        strengths.append("Uses measurable impact and action-oriented results")
    if EMAIL_PATTERN.search(resume_text) and PHONE_PATTERN.search(resume_text):
        strengths.append("Includes clear contact information")
    if len(SECTION_PATTERN.findall(resume_text)) >= 4:
        strengths.append("Uses well-defined resume sections")
    if not strengths:
        strengths.append("The resume is ready for targeted improvements")

    improvements = []
    missing_sections = [
        title
        for title in ("Summary", "Experience", "Skills", "Education")
        if not re.search(rf"(?im)^\\s*{title}\\s*:?\\s*$", resume_text)
    ]
    if missing_sections:
        improvements.append(QualityInsight(
            "Add key sections",
            "Add clear headings so ATS tools can identify your information.",
            len(missing_sections),
            tuple(missing_sections),
        ))

    typo_items = sorted({
        typo
        for typo in COMMON_TYPOS
        if re.search(rf"\b{re.escape(typo)}\b", resume_text, re.I)
    })
    repeated_words = sorted({
        f"{match.group(1)} {match.group(1)}"
        for match in re.finditer(r"\b([a-z]{2,})\s+\1\b", resume_text, re.I)
    }, key=str.lower)
    grammar_items = typo_items + repeated_words
    if grammar_items:
        improvements.append(QualityInsight(
            "Fix spelling & grammar mistakes",
            "Review these rule-based spelling and repetition issues before submitting.",
            len(grammar_items),
            tuple(grammar_items),
        ))

    normalized_words = [word.lower() for word in words]
    repeated = [
        term
        for term, count in Counter(normalized_words).items()
        if len(term) > 4 and count >= 5
    ]
    repeated.sort(key=lambda term: (-normalized_words.count(term), term))
    if repeated:
        improvements.append(QualityInsight(
            "Avoid repetition",
            "Replace repeated words with stronger, varied action language.",
            len(repeated[:5]),
            tuple(repeated[:5]),
        ))

    if word_count < 250:
        improvements.append(QualityInsight(
            "Add relevant detail",
            "Use 250-500 words per page to give recruiters enough evidence.",
            1,
            ("Resume is shorter than 250 words",),
        ))
    elif word_count > 500:
        improvements.append(QualityInsight(
            "Adjust resume length",
            "Keep the resume concise and focused at 250-500 words per page.",
            1,
            ("Resume exceeds 500 words",),
        ))

    if format_score >= 85:
        label, message = "Excellent", "Your resume quality is high. A few targeted tweaks can take it to the next level."
    elif format_score >= 70:
        label, message = "High", "Your resume quality is strong. Improve the highlighted areas for a stronger match."
    elif format_score >= 50:
        label, message = "Medium", "Your resume has a solid base. Focus on structure, evidence, and JD alignment."
    else:
        label, message = "Low", "Your resume needs focused improvements before applying to this role."

    return label, message, strengths, improvements, words_per_page


def _build_tailored_resume(
    resume_text: str,
    matched: list[KeywordResult],
    jd_text: str,
) -> str:
    normalized = normalize_text(resume_text)
    lines = [line.strip() for line in resume_text.splitlines() if line.strip()]
    if not lines:
        return ""

    section_matches = list(SECTION_PATTERN.finditer(resume_text))
    all_section_matches = list(ALL_SECTION_PATTERN.finditer(resume_text))
    sections: dict[str, list[str]] = {}
    for index, match in enumerate(all_section_matches):
        section_name = match.group(1).lower()
        start = match.end()
        end = (
            all_section_matches[index + 1].start()
            if index + 1 < len(all_section_matches)
            else len(resume_text)
        )
        sections[section_name] = [
            line.strip()
            for line in resume_text[start:end].splitlines()
            if line.strip()
        ]

    header_lines = lines[:3]
    if section_matches:
        header_lines = [
            line.strip()
            for line in resume_text[:section_matches[0].start()].splitlines()
            if line.strip()
        ][:5]

    matched_terms = [item.term for item in matched[:12]]
    relevant_content = []
    for section_name in ("experience", "work experience", "employment", "projects", "achievements"):
        for line in sections.get(section_name, []):
            line_normalized = normalize_text(line)
            if (
                any(term in line_normalized for term in matched_terms)
                or re.search(r"\b(?:reduced|increased|improved|saved|grew|delivered|built|launched)\b", line_normalized)
                or re.search(r"\b\d+(?:\.\d+)?%?\b", line)
            ):
                relevant_content.append(line)

    summary = next(
        (
            line
            for section_name in ("summary", "professional summary", "profile", "objective")
            for line in sections.get(section_name, [])
            if line
        ),
        "",
    )

    original_skills = [
        line
        for section_name in ("skills", "technical skills")
        for line in sections.get(section_name, [])
    ]
    matched_skills = [
        term
        for term in matched_terms
        if any(term in normalize_text(line) for line in original_skills)
    ]

    output = header_lines
    if summary:
        output += ["", "PROFESSIONAL SUMMARY", summary]
    if matched_skills:
        output += ["", "SKILLS", ", ".join(matched_skills)]
    if relevant_content:
        output += ["", "RELEVANT EXPERIENCE & PROJECTS"]
        output.extend(relevant_content[:8])

    education = [
        line
        for section_name in ("education", "certifications")
        for line in sections.get(section_name, [])
    ]
    if education:
        output += ["", "EDUCATION & CERTIFICATIONS"]
        output.extend(education[:4])

    jd_location = normalize_text(jd_text)
    resume_location = normalize_text("\n".join(header_lines))
    target_is_mumbai = "mumbai" in jd_location
    resume_is_mumbai = "mumbai" in resume_location or "navi mumbai" in resume_location
    if target_is_mumbai and not resume_is_mumbai:
        output += ["", "LOCATION", "Ready to relocate for this role/location."]

    return "\n".join(output)


def analyze_resume(
    resume_text: str,
    jd_text: str,
    analyzed_file: str = "Uploaded resume",
) -> AnalysisResult:
    if not resume_text.strip():
        raise ValueError("Resume text is empty.")
    if not jd_text.strip():
        raise ValueError("Job description text is empty.")

    terms = extract_terms(jd_text)
    matched, missing = _score_keywords(terms, resume_text)
    matched_weight = sum(item.importance for item in matched)
    total_weight = sum(item.importance for item in terms)
    keyword_score = round(matched_weight / total_weight * 100) if total_weight else 0

    skill_terms = [item for item in terms if item.term in SKILL_TERMS]
    skill_matches = sum(item.importance for item in skill_terms if item.term in normalize_text(resume_text))
    skill_weight = sum(item.importance for item in skill_terms)
    skills_score = round(skill_matches / skill_weight * 100) if skill_weight else keyword_score

    experience_score, experience_notes = _experience_score(resume_text, jd_text)
    format_score, format_notes = _format_score(resume_text)
    overall = round(
        keyword_score * 0.45
        + skills_score * 0.25
        + experience_score * 0.15
        + format_score * 0.15
    )
    quality_label, quality_message, strengths, improvements, words_per_page = _quality_insights(
        resume_text,
        matched,
        format_score,
        analyzed_file,
    )

    recommendations = []
    if missing:
        recommendations.append(
            Recommendation(
                category="Keywords",
                priority="High",
                message=(
                    "Add only the most relevant missing terms that are accurate for your experience: "
                    + ", ".join(item.term for item in missing[:8])
                    + "."
                ),
            )
        )
    if matched:
        recommendations.append(
            Recommendation(
                category="Evidence",
                priority="Medium",
                message="Use measurable outcomes for your existing matches, such as scale, savings, speed, or revenue.",
            )
        )
    for note in experience_notes + format_notes:
        recommendations.append(
            Recommendation(
                category="Resume quality",
                priority="Medium",
                message=note,
            )
        )
    if overall >= 80:
        verdict = "Strong match"
    elif overall >= 65:
        verdict = "Good match with targeted improvements"
    elif overall >= 50:
        verdict = "Moderate match"
    else:
        verdict = "Low match; revise substantially"

    return AnalysisResult(
        overall_score=overall,
        verdict=verdict,
        breakdown=ScoreBreakdown(
            keyword_match=keyword_score,
            skills_match=skills_score,
            experience_match=experience_score,
            format_quality=format_score,
        ),
        matched_keywords=matched,
        missing_keywords=missing,
        recommendations=recommendations,
        tailored_resume=_build_tailored_resume(resume_text, matched, jd_text),
        quality=ResumeQuality(
            label=quality_label,
            message=quality_message,
            strengths=strengths,
            improvements=[
                {
                    "title": insight.title,
                    "detail": insight.detail,
                    "count": insight.count,
                    "items": list(insight.items),
                }
                for insight in improvements
            ],
            words_per_page=words_per_page,
            analyzed_file=analyzed_file,
        ),
    )

