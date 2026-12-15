from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.ats_engine import analyze_resume
from app.parsers import extract_document_text
from app.schemas import AnalysisResult


BASE_DIR = Path(__file__).resolve().parent.parent
app = FastAPI(
    title="ATS-Friendly",
    description="Rule-based resume scoring and truthful tailoring assistance.",
    version="0.1.0",
)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(request, "index.html")


@app.post("/api/analyze", response_model=AnalysisResult)
async def analyze(
    job_description: str = Form(..., min_length=20),
    resume: UploadFile = File(...),
) -> AnalysisResult:
    data = await resume.read()
    try:
        resume_text = extract_document_text(
            resume.filename or "",
            resume.content_type or "",
            data,
        )
        return analyze_resume(resume_text, job_description, resume.filename or "Uploaded resume")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

