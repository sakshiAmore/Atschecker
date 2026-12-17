from app.ats_engine import analyze_resume


RESUME = """
Jane Doe
jane@example.com | +1 555 123 4567

Professional Summary
Backend engineer with 6 years of Python and SQL experience.

Experience
Built APIs and automated data pipelines, reducing processing time by 40%.

Skills
Python, SQL, AWS, REST APIs, Docker

Education
BSc Computer Science
"""

JD = """
We need a backend engineer with 5+ years of Python, SQL, and AWS experience.
Build REST APIs and data pipelines. Experience with Docker is preferred.
"""


def test_analysis_returns_explainable_scores():
    result = analyze_resume(RESUME, JD)

    assert 0 <= result.overall_score <= 100
    assert result.breakdown.keyword_match > 70
    assert result.breakdown.experience_match == 100
    assert any(item.term == "python" for item in result.matched_keywords)


def test_missing_terms_are_flagged_without_being_added_as_facts():
    result = analyze_resume(RESUME, "Senior Kubernetes platform engineer with Terraform")

    assert result.missing_keywords
    assert "Kubernetes" not in result.tailored_resume


def test_tailored_resume_updates_existing_resume_without_removing_content():
    resume = RESUME + "\nHobbies\nPhotography and hiking"
    result = analyze_resume(resume, JD)

    assert "Photography and hiking" in result.tailored_resume
    assert "Hobbies" in result.tailored_resume
    assert "Professional Summary" in result.tailored_resume
    assert "Built APIs" in result.tailored_resume
    assert "VERIFY BEFORE ADDING" not in result.tailored_resume


def test_existing_skills_are_reordered_for_the_job_description():
    result = analyze_resume(RESUME, JD)

    skills_line = next(
        line
        for line in result.tailored_resume.splitlines()
        if "AWS" in line and "Python" in line and "SQL" in line
    )
    assert skills_line.index("AWS") < skills_line.index("Python")


def test_relocation_note_is_added_for_non_mumbai_candidate():
    resume = "Jane Doe\nPune, India\njane@example.com\n\nSkills\nPython"
    result = analyze_resume(
        resume,
        "Python developer. Location: Mumbai.",
    )

    assert "Ready to relocate for this role/location." in result.tailored_resume


def test_relocation_note_is_not_added_for_mumbai_candidate():
    resume = "Jane Doe\nNavi Mumbai, India\njane@example.com\n\nSkills\nPython"
    result = analyze_resume(
        resume,
        "Python developer. Location: Mumbai.",
    )

    assert "Ready to relocate" not in result.tailored_resume


def test_keyword_extraction_ignores_generic_jd_words():
    result = analyze_resume(
        RESUME,
        "We are looking for a collaborative team member with Python, SQL, and AWS experience.",
    )

    terms = [item.term for item in result.matched_keywords + result.missing_keywords]
    assert terms == ["python", "sql", "aws"] or set(terms) == {"python", "sql", "aws"}
    assert "team" not in terms
    assert "experience" not in terms


def test_quality_dashboard_data_is_returned():
    result = analyze_resume(RESUME, JD, "candidate.pdf")

    assert result.quality.analyzed_file == "candidate.pdf"
    assert result.quality.strengths
    assert result.quality.words_per_page > 0
    assert 0 <= result.tailored_score <= 100


def test_quality_check_reports_detectable_spelling_and_repetition():
    resume = RESUME + "\nI recieve recieve feedback and collaborate with the the team."
    result = analyze_resume(resume, JD)

    grammar = next(
        insight
        for insight in result.quality.improvements
        if insight.title == "Fix spelling & grammar mistakes"
    )
    assert "recieve" in grammar.items
    assert "the the" in grammar.items


def test_empty_inputs_are_rejected():
    try:
        analyze_resume("", JD)
        assert False, "Expected ValueError"
    except ValueError as exc:
        assert "Resume text is empty" in str(exc)

