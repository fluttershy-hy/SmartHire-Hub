"""ASGI endpoints for the resume Agent contract owned by the Java backend."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .llm_intent_classifier import classify_intent
from .resume_screening import ResumeContractError, build_explanation, validate_parse_response
from .tools import _extract_resume_entries, _extract_skills, query_policy_tool


def _error(message: str, status_code: int) -> JSONResponse:
    return JSONResponse({"message": message}, status_code=status_code)


async def _json_object(request: Request) -> dict[str, Any] | JSONResponse:
    try:
        payload = await request.json()
    except Exception:
        return _error("Request body must be valid JSON.", 400)
    if not isinstance(payload, dict):
        return _error("Request body must be a JSON object.", 422)
    return payload


def _required_text(payload: Mapping[str, Any], field: str) -> str:
    value = payload.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} is required.")
    return value.strip()


def _parse_candidate_name(text: str) -> str | None:
    match = re.search(r"(?:姓名|名字|name)\s*[:：]\s*([^\r\n,，;；]{1,60})", text, re.IGNORECASE)
    return match.group(1).strip() if match else None


def _parse_contact(text: str) -> dict[str, str | None]:
    phone = re.search(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)", text)
    email = re.search(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", text, re.IGNORECASE)
    return {
        "phone": phone.group(0) if phone else None,
        "email": email.group(0) if email else None,
    }


def _education_items(text: str) -> list[dict[str, str]]:
    degree_match = re.search(r"(?:博士|硕士|研究生|本科|学士|大专|专科|PhD|Master|Bachelor)", text, re.IGNORECASE)
    major_match = re.search(r"(?:专业|major)\s*[:：]\s*([^\r\n,，;；]{1,80})", text, re.IGNORECASE)
    school_match = re.search(r"(?:学校|院校|school)\s*[:：]\s*([^\r\n,，;；]{1,80})", text, re.IGNORECASE)
    if not any((degree_match, major_match, school_match)):
        return []
    return [
        {
            "school": school_match.group(1).strip() if school_match else "",
            "major": major_match.group(1).strip() if major_match else "",
            "degree": degree_match.group(0) if degree_match else "",
        }
    ]


def _experience_items(text: str, labels: tuple[str, ...], kind: str) -> list[dict[str, Any]]:
    entries = _extract_resume_entries(text, labels)
    items: list[dict[str, Any]] = []
    for entry in entries:
        if kind == "project":
            items.append(
                {
                    "name": entry.split("：", 1)[0].split(":", 1)[0].strip(),
                    "description": entry,
                    "technologies": _extract_skills(entry),
                    "responsibilities": [],
                    "evidence": entry,
                }
            )
        else:
            items.append({"company": "", "position": "", "description": entry})
    return items


def _text_items(text: str, labels: tuple[str, ...]) -> list[str]:
    return _extract_resume_entries(text, labels)


def build_parse_response(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Extract only contract-approved, resume-grounded facts."""

    job_id = payload.get("jobId")
    candidate_id = payload.get("candidateId")
    if job_id is None or isinstance(job_id, bool):
        raise ValueError("jobId is required.")
    if candidate_id is None or isinstance(candidate_id, bool):
        raise ValueError("candidateId is required.")
    _required_text(payload, "jobTitle")
    _required_text(payload, "jobDescription")
    resume_text = _required_text(payload, "resumeText")

    skills = _extract_skills(resume_text)
    parsed = {
        "candidateId": candidate_id,
        "candidateName": _parse_candidate_name(resume_text),
        "contact": _parse_contact(resume_text),
        "education": _education_items(resume_text),
        "skills": [
            {"name": skill, "type": "", "evidence": f"Resume text explicitly mentions {skill}."}
            for skill in skills
        ],
        "projects": _experience_items(
            resume_text,
            ("项目经历", "项目经验", "项目实践", "项目", "Project Experience"),
            "project",
        ),
        "internships": _experience_items(
            resume_text,
            ("实习经历", "实习经验", "工作经历", "工作经验", "实践经历", "Internship", "Work Experience"),
            "internship",
        ),
        "certificates": _text_items(resume_text, ("证书", "Certification", "Certificate")),
        "awards": _text_items(resume_text, ("奖项", "获奖", "Award")),
        "jdRelatedEvidence": [
            f"Resume text explicitly mentions {skill}, which also appears in the job description."
            for skill in skills
            if skill.casefold() in str(payload["jobDescription"]).casefold()
        ],
    }
    return validate_parse_response(payload, parsed)


async def parse_resume(request: Request) -> JSONResponse:
    payload = await _json_object(request)
    if isinstance(payload, JSONResponse):
        return payload
    try:
        return JSONResponse(build_parse_response(payload))
    except (ValueError, ResumeContractError) as exc:
        return _error(str(exc), 422)


async def explain_resume(request: Request) -> JSONResponse:
    payload = await _json_object(request)
    if isinstance(payload, JSONResponse):
        return payload
    try:
        candidate_id = payload.get("candidateId")
        score_result = payload.get("scoreResult")
        if candidate_id is None or isinstance(candidate_id, bool):
            raise ValueError("candidateId is required.")
        if not isinstance(score_result, Mapping):
            raise ValueError("scoreResult is required.")
        return JSONResponse(build_explanation(candidate_id, score_result))
    except (ValueError, ResumeContractError) as exc:
        return _error(str(exc), 422)


async def classify_recruitment_intent(request: Request) -> JSONResponse:
    """Return an allowlisted intent; the Java backend still validates every tool call."""
    payload = await _json_object(request)
    if isinstance(payload, JSONResponse):
        return payload
    try:
        message = _required_text(payload, "message")
    except ValueError as exc:
        return _error(str(exc), 422)

    classified = classify_intent(message)
    java_intents = {
        "leave_apply": "leave_apply",
        "interview_schedule": "interview_schedule",
        "candidate_review_schedule": "interview_schedule",
        "report_generate": "recruitment_report",
        "resume_match": "candidate_ranking",
        "candidate_compare": "candidate_ranking",
        "jd_parse": "jd_lookup",
    }
    response = JSONResponse({
        "intent": java_intents.get(classified.intent, "unknown"),
        "confidence": classified.confidence,
        "source": classified.source,
        "reason": classified.reason,
    })
    # Windows PowerShell decodes application/json without an explicit charset
    # using the local code page, which garbles Chinese diagnostic text.
    response.headers["Content-Type"] = "application/json; charset=utf-8"
    return response


def build_policy_response(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Answer a general enterprise-document question through the existing RAG tool."""
    question = _required_text(payload, "question")
    result = query_policy_tool(question)
    sources = [
        {
            "fileName": source.get("file_name", "unknown"),
            "sectionTitle": source.get("section_title", ""),
            "sectionTitles": source.get("section_titles", []),
            "chunkIndex": source.get("chunk_index"),
            "score": source.get("score"),
        }
        for source in result.get("sources", [])
        if isinstance(source, Mapping)
    ]
    return {
        "answer": result.get("answer", "知识库中暂未检索到相关内容。"),
        "source": result.get("source", "RAG知识库"),
        "sources": sources,
        "retrievalMode": result.get("retrieval_mode", "rag"),
    }


async def query_policy(request: Request) -> JSONResponse:
    payload = await _json_object(request)
    if isinstance(payload, JSONResponse):
        return payload
    try:
        return JSONResponse(build_policy_response(payload))
    except ValueError as exc:
        return _error(str(exc), 422)


async def health(_: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})


app = FastAPI(
    title="Resume Agent API",
    version="1.0.0",
    description=(
        "Internal contract for the Java HR backend. The Agent extracts resume facts "
        "and explains backend-owned scoring results; it never returns a final score "
        "or screening decision."
    ),
)

app.add_api_route("/agent/resume/parse", parse_resume, methods=["POST"])
app.add_api_route("/agent/resume/explain", explain_resume, methods=["POST"])
app.add_api_route("/agent/intent/classify", classify_recruitment_intent, methods=["POST"])
app.add_api_route("/agent/policy/query", query_policy, methods=["POST"])
app.add_api_route("/health", health, methods=["GET"])
