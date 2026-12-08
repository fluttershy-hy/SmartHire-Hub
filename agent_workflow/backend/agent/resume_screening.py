"""Contract-safe resume screening primitives.

The Agent may extract a structured resume and explain a decision.  This
module is deliberately deterministic: it is the backend boundary that
validates Agent payloads and calculates the final score and screening status.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class ResumeContractError(ValueError):
    """Raised when an Agent response violates the resume-service contract."""


class ScreeningStatus(StrEnum):
    RECOMMENDED = "RECOMMENDED"
    PENDING_REVIEW = "PENDING_REVIEW"
    NOT_RECOMMENDED = "NOT_RECOMMENDED"


FORBIDDEN_AGENT_FIELDS = frozenset({"finalScore", "final_score", "rank", "passed", "screeningStatus", "screening_status"})
PROTECTED_PROFILE_FIELDS = frozenset(
    {
        "age",
        "birthday",
        "birthplace",
        "ethnicity",
        "gender",
        "maritalStatus",
        "marital_status",
        "nationality",
        "photo",
        "politicalStatus",
        "political_status",
        "religion",
    }
)
PROTECTED_LANGUAGE = ("性别", "年龄", "民族", "籍贯", "婚育", "外貌", "政治面貌", "家庭背景", "男生", "女生")


@dataclass(frozen=True)
class ScoreResult:
    skillScore: int
    projectScore: int
    experienceScore: int
    educationScore: int
    bonusScore: int
    deductionScore: int
    finalScore: int
    screeningStatus: ScreeningStatus
    matchedSkills: list[str]
    missingRequiredSkills: list[str]
    reasons: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "skillScore": self.skillScore,
            "projectScore": self.projectScore,
            "experienceScore": self.experienceScore,
            "educationScore": self.educationScore,
            "bonusScore": self.bonusScore,
            "deductionScore": self.deductionScore,
            "finalScore": self.finalScore,
            "screeningStatus": self.screeningStatus.value,
            "matchedSkills": self.matchedSkills,
            "missingRequiredSkills": self.missingRequiredSkills,
            "reasons": self.reasons,
        }


def validate_parse_response(request: Mapping[str, Any], payload: Mapping[str, Any]) -> dict[str, Any]:
    """Validate and normalize ``POST /agent/resume/parse`` output.

    The candidate id is bound to the backend request.  Empty arrays/nulls are
    normalized so that a failed extraction cannot be mistaken for evidence.
    """

    _ensure_mapping(payload, "parse response")
    _reject_forbidden_fields(payload)
    candidate_id = request.get("candidateId", request.get("candidate_id"))
    if candidate_id is None:
        raise ResumeContractError("parse request must contain candidateId")
    if payload.get("candidateId", payload.get("candidate_id")) != candidate_id:
        raise ResumeContractError("Agent must return the unchanged candidateId")

    contact = payload.get("contact") or {}
    _ensure_mapping(contact, "contact")
    result = {
        "candidateId": candidate_id,
        "candidateName": _nullable_text(payload.get("candidateName", payload.get("candidate_name"))),
        "contact": {
            "phone": _nullable_text(contact.get("phone")),
            "email": _nullable_text(contact.get("email")),
        },
        "education": _list_of_mappings(payload.get("education"), "education"),
        "skills": _list_of_mappings(payload.get("skills"), "skills"),
        "projects": _list_of_mappings(payload.get("projects"), "projects"),
        "internships": _list_of_mappings(payload.get("internships"), "internships"),
        "certificates": _list_of_text(payload.get("certificates"), "certificates"),
        "awards": _list_of_text(payload.get("awards"), "awards"),
        "jdRelatedEvidence": _list_of_text(
            payload.get("jdRelatedEvidence", payload.get("jd_related_evidence")), "jdRelatedEvidence"
        ),
    }
    return _drop_protected_fields(result)


def validate_explain_response(request: Mapping[str, Any], payload: Mapping[str, Any]) -> dict[str, Any]:
    """Validate ``POST /agent/resume/explain`` output without trusting it."""

    _ensure_mapping(payload, "explain response")
    _reject_forbidden_fields(payload)
    candidate_id = request.get("candidateId", request.get("candidate_id"))
    if candidate_id is None:
        raise ResumeContractError("explain request must contain candidateId")
    if payload.get("candidateId", payload.get("candidate_id")) != candidate_id:
        raise ResumeContractError("Agent must return the unchanged candidateId")

    result = {
        "candidateId": candidate_id,
        "recommendationReason": _required_text(payload.get("recommendationReason"), "recommendationReason"),
        "riskNotes": _list_of_text(payload.get("riskNotes"), "riskNotes"),
        "interviewSuggestions": _list_of_text(payload.get("interviewSuggestions"), "interviewSuggestions"),
    }
    if _contains_protected_language(_iter_text(result.values())):
        raise ResumeContractError("recommendation must only discuss job-related evidence")
    return result


def calculate_resume_score(job: Mapping[str, Any], structured_resume: Mapping[str, Any]) -> ScoreResult:
    """Calculate a transparent, job-related score in the backend.

    Only skills, project/internship evidence, education relevance and explicit
    bonus evidence participate in scoring.  Personal/protected attributes are
    ignored even when present in an untrusted parser payload.
    """
    _ensure_mapping(job, "job")
    _ensure_mapping(structured_resume, "structured resume")
    resume = _drop_protected_fields(dict(structured_resume))
    required = _unique_casefold(_text_list(job.get("requiredSkills", job.get("required_skills"))))
    preferred = _unique_casefold(_text_list(job.get("preferredSkills", job.get("preferred_skills"))))
    resume_skills = _skills_from_resume(resume.get("skills"))
    matched = [skill for skill in required if skill.casefold() in {item.casefold() for item in resume_skills}]
    missing = [skill for skill in required if skill not in matched]

    information_units = len(resume_skills) + len(_text_list(resume.get("projects"))) + len(_text_list(resume.get("internships")))
    if information_units == 0:
        return ScoreResult(0, 0, 0, 0, 0, 0, 0, ScreeningStatus.PENDING_REVIEW, [], required, ["简历岗位相关信息不足，建议人工复核。"])

    skill_score = _ratio_score(len(matched), len(required), empty_value=0)
    project_score = _project_score(resume.get("projects"), job.get("keywords"), required)
    experience_score = _experience_score(resume.get("internships"), job.get("minExperienceYears", job.get("min_experience_years", 0)))
    education_score = _education_score(resume.get("education"), job.get("educationRequirement", job.get("education_requirement")))
    preferred_matches = [skill for skill in preferred if skill.casefold() in {item.casefold() for item in resume_skills}]
    bonus_score = min(5, len(preferred_matches) * 2 + min(1, len(_text_list(resume.get("certificates")))))
    deduction_score = 0
    final_score = round(skill_score * 0.40 + project_score * 0.25 + experience_score * 0.20 + education_score * 0.15 + bonus_score - deduction_score)
    status = _screening_status(final_score, skill_score, project_score)
    reasons = _score_reasons(matched, missing, status, resume)
    return ScoreResult(
        skill_score,
        project_score,
        experience_score,
        education_score,
        bonus_score,
        deduction_score,
        max(0, min(100, final_score)),
        status,
        matched,
        missing,
        reasons,
    )


def build_explanation(candidate_id: Any, score_result: Mapping[str, Any]) -> dict[str, Any]:
    """Create a deterministic fallback explanation from an immutable score result."""

    final_score = score_result.get("finalScore", score_result.get("final_score"))
    status = score_result.get("screeningStatus", score_result.get("screening_status"))
    if final_score is None or status is None:
        raise ResumeContractError("score result must be created by the backend before explanation")
    matched = _text_list(score_result.get("matchedSkills", score_result.get("matched_skills")))
    missing = _text_list(score_result.get("missingRequiredSkills", score_result.get("missing_required_skills")))
    reason = "候选人的岗位相关证据已由后端评分模块汇总。"
    if matched:
        reason = f"候选人具备与岗位相关的技能：{'、'.join(matched)}；推荐结论仅解释后端已生成的评分结果。"
    risk_notes = [f"待在面试中核实：{skill}" for skill in missing] or ["建议在面试中核实项目职责和成果。"]
    suggestions = ["请结合项目背景、个人职责和技术取舍进行追问。"]
    return validate_explain_response(
        {"candidateId": candidate_id},
        {
            "candidateId": candidate_id,
            "recommendationReason": reason,
            "riskNotes": risk_notes,
            "interviewSuggestions": suggestions,
        },
    )


def _screening_status(final_score: int, skill_score: int, project_score: int) -> ScreeningStatus:
    if final_score >= 75 and skill_score >= 60 and project_score >= 50:
        return ScreeningStatus.RECOMMENDED
    if final_score >= 45:
        return ScreeningStatus.PENDING_REVIEW
    return ScreeningStatus.NOT_RECOMMENDED


def _project_score(projects: Any, keywords: Any, required_skills: list[str]) -> int:
    project_text = " ".join(_text_list(projects)).casefold()
    terms = _unique_casefold(_text_list(keywords) + required_skills)
    if not project_text:
        return 0
    matched = sum(term.casefold() in project_text for term in terms)
    return _ratio_score(matched, len(terms), empty_value=50)


def _experience_score(internships: Any, required_years: Any) -> int:
    entries = _text_list(internships)
    if entries:
        return 85
    try:
        return 60 if float(required_years or 0) <= 0 else 0
    except (TypeError, ValueError):
        return 0


def _education_score(education: Any, requirement: Any) -> int:
    target = str(requirement or "").strip()
    entries = " ".join(_text_list(education))
    if not target:
        return 60 if entries else 0
    levels = {"博士": 4, "硕士": 3, "本科": 2, "大专": 1}
    required_level = next((value for key, value in levels.items() if key in target), 0)
    current_level = max((value for key, value in levels.items() if key in entries), default=0)
    if current_level >= required_level > 0:
        return 100
    return 40 if entries else 0


def _score_reasons(matched: list[str], missing: list[str], status: ScreeningStatus, resume: Mapping[str, Any]) -> list[str]:
    reasons = []
    if matched:
        reasons.append(f"命中岗位必备技能：{'、'.join(matched)}。")
    if _text_list(resume.get("projects")):
        reasons.append("简历中提供了可供核实的项目经历。")
    if missing:
        reasons.append(f"仍需核实或补充：{'、'.join(missing)}。")
    if status is ScreeningStatus.PENDING_REVIEW:
        reasons.append("现有证据不足以自动推荐，建议人工复核。")
    return reasons or ["未提取到足够的岗位相关证据。"]


def _skills_from_resume(skills: Any) -> list[str]:
    if not isinstance(skills, list):
        return []
    names = []
    for item in skills:
        if isinstance(item, Mapping):
            value = item.get("name")
        else:
            value = item
        if isinstance(value, str) and value.strip():
            names.append(value.strip())
    return _unique_casefold(names)


def _drop_protected_fields(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {key: _drop_protected_fields(item) for key, item in value.items() if key not in PROTECTED_PROFILE_FIELDS}
    if isinstance(value, list):
        return [_drop_protected_fields(item) for item in value]
    return value


def _reject_forbidden_fields(payload: Mapping[str, Any]) -> None:
    forbidden = _find_forbidden_fields(payload)
    if forbidden:
        raise ResumeContractError(f"Agent response contains forbidden fields: {', '.join(sorted(forbidden))}")


def _find_forbidden_fields(value: Any) -> set[str]:
    if isinstance(value, Mapping):
        found = {str(key) for key in value if str(key) in FORBIDDEN_AGENT_FIELDS}
        for item in value.values():
            found.update(_find_forbidden_fields(item))
        return found
    if isinstance(value, list):
        return set().union(*(_find_forbidden_fields(item) for item in value)) if value else set()
    return set()


def _ensure_mapping(value: Any, label: str) -> None:
    if not isinstance(value, Mapping):
        raise ResumeContractError(f"{label} must be a JSON object")


def _nullable_text(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ResumeContractError("text fields must be strings or null")
    return value.strip() or None


def _required_text(value: Any, field: str) -> str:
    text = _nullable_text(value)
    if text is None:
        raise ResumeContractError(f"{field} must be a non-empty string")
    return text


def _list_of_text(value: Any, field: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ResumeContractError(f"{field} must be an array of strings")
    return [item.strip() for item in value if item.strip()]


def _list_of_mappings(value: Any, field: str) -> list[dict[str, Any]]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(item, Mapping) for item in value):
        raise ResumeContractError(f"{field} must be an array of objects")
    return [_drop_protected_fields(dict(item)) for item in value]


def _text_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if not isinstance(value, list):
        return []
    texts = []
    for item in value:
        if isinstance(item, str):
            texts.append(item)
        elif isinstance(item, Mapping):
            texts.append(" ".join(_flatten_text(part) for part in item.values()))
    return [item.strip() for item in texts if item and item.strip()]


def _flatten_text(value: Any) -> str:
    if isinstance(value, (str, int, float)):
        return str(value)
    if isinstance(value, Mapping):
        return " ".join(_flatten_text(item) for item in value.values())
    if isinstance(value, list):
        return " ".join(_flatten_text(item) for item in value)
    return ""


def _unique_casefold(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    values = []
    for item in items:
        normalized = item.casefold()
        if normalized not in seen:
            values.append(item)
            seen.add(normalized)
    return values


def _ratio_score(numerator: int, denominator: int, *, empty_value: int) -> int:
    if denominator <= 0:
        return empty_value
    return round(100 * numerator / denominator)


def _iter_text(values: Iterable[Any]) -> Iterable[str]:
    for value in values:
        if isinstance(value, str):
            yield value
        elif isinstance(value, list):
            yield from (item for item in value if isinstance(item, str))


def _contains_protected_language(texts: Iterable[str]) -> bool:
    return any(term in text for text in texts for term in PROTECTED_LANGUAGE)
