from pydantic import BaseModel, Field


class KeywordResult(BaseModel):
    term: str
    importance: int = Field(ge=1, le=5)
    found: bool
    locations: list[str]


class ScoreBreakdown(BaseModel):
    keyword_match: int
    skills_match: int
    experience_match: int
    format_quality: int


class Recommendation(BaseModel):
    category: str
    priority: str
    message: str


class ResumeInsight(BaseModel):
    title: str
    detail: str
    count: int = 0
    items: list[str] = []


class ResumeQuality(BaseModel):
    label: str
    message: str
    strengths: list[str]
    improvements: list[ResumeInsight]
    words_per_page: int
    analyzed_file: str


class AnalysisResult(BaseModel):
    overall_score: int
    tailored_score: int
    verdict: str
    breakdown: ScoreBreakdown
    matched_keywords: list[KeywordResult]
    missing_keywords: list[KeywordResult]
    recommendations: list[Recommendation]
    tailored_resume: str
    quality: ResumeQuality

