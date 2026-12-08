from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any

try:
    from src.api_client import _sanitize_sensitive
except ModuleNotFoundError:
    from frontend.src.api_client import _sanitize_sensitive


def normalize_text_list(value: Any) -> list[str]:
    if isinstance(value, list):
        raw_items = value
    else:
        try:
            parsed = json.loads(value) if isinstance(value, str) else value
        except (TypeError, ValueError, json.JSONDecodeError):
            parsed = None
        raw_items = parsed if isinstance(parsed, list) else re.split(r"[,，、\n;；]+", str(value or ""))
    return [str(item).strip() for item in raw_items if str(item).strip()]


def optional_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    return float(value)


def display_score(value: Any) -> float | str:
    score = optional_float(value)
    return round(score, 1) if score is not None else "-"


def match_level_from_score(score: float) -> str:
    if score >= 85:
        return "高匹配"
    if score >= 70:
        return "中匹配"
    return "低匹配"


def screening_status_label(status: Any) -> str:
    mapping = {
        "RECOMMENDED": "建议面试",
        "PASS": "建议面试",
        "PENDING": "待复核",
        "PENDING_REVIEW": "待人工复核",
        "REJECTED": "暂不推荐",
        "FAIL": "暂不推荐",
        "NOT_RECOMMENDED": "暂不推荐",
        "未评分": "未评分",
    }
    return mapping.get(str(status or "").upper(), str(status or "未评分"))


def normalize_candidate_evaluation_row(item: dict[str, Any]) -> dict:
    if not isinstance(item, dict) or item.get("candidateId") is None or not item.get("candidateName"):
        raise ValueError("candidate evaluation row is incomplete")
    score = optional_float(item.get("finalScore"))
    return {
        "候选人ID": item["candidateId"],
        "岗位ID": item.get("jobId", "-"),
        "候选人": str(item["candidateName"]),
        "目标岗位": item.get("jobTitle", "-"),
        "综合评分": round(score, 1) if score is not None else None,
        "匹配等级": match_level_from_score(score) if score is not None else "未评分",
        "推荐结论": screening_status_label(item.get("screeningStatus")),
        "技能分": item.get("skillScore", "-"),
        "项目分": item.get("projectScore", "-"),
        "实践分": item.get("experienceScore", "-"),
        "教育分": item.get("educationScore", "-"),
        "推荐摘要": item.get("recommendationSummary", "-"),
        "当前状态": item.get("screeningStatus", "-"),
    }


def structured_text_items(value: Any) -> list[str]:
    if value in (None, ""):
        return []

    parsed = value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except (TypeError, ValueError):
            return normalize_text_list(value)

    raw_items = parsed if isinstance(parsed, list) else [parsed]
    items: list[str] = []
    for item in raw_items:
        text = flatten_structured_text(item)
        if text and text not in items:
            items.append(text)
    return items


def flatten_structured_text(value: Any) -> str:
    if isinstance(value, dict):
        parts = [flatten_structured_text(item) for item in value.values()]
        return " / ".join(part for part in parts if part)
    if isinstance(value, list):
        parts = [flatten_structured_text(item) for item in value]
        return " / ".join(part for part in parts if part)
    return str(value or "").strip()


def normalize_candidate_evaluation_detail(data: Any) -> dict:
    if not isinstance(data, dict):
        raise ValueError("candidate evaluation detail must be an object")

    candidate = data.get("candidate")
    if not isinstance(candidate, dict) or candidate.get("id") is None or not candidate.get("name"):
        raise ValueError("candidate evaluation detail is incomplete")

    job = data.get("job") if isinstance(data.get("job"), dict) else {}
    profile = data.get("resumeProfile") if isinstance(data.get("resumeProfile"), dict) else {}
    score = data.get("resumeScore") if isinstance(data.get("resumeScore"), dict) else {}
    recommendation = data.get("recommendation") if isinstance(data.get("recommendation"), dict) else {}
    final_score = optional_float(score.get("finalScore"))

    return {
        "candidateId": candidate["id"],
        "candidateName": str(candidate["name"]),
        "phone": str(candidate.get("phone") or "-"),
        "email": str(candidate.get("email") or "-"),
        "jobTitle": str(job.get("jobTitle") or "-"),
        "finalScore": round(final_score, 1) if final_score is not None else None,
        "matchLevel": match_level_from_score(final_score) if final_score is not None else "未评分",
        "screeningStatus": screening_status_label(score.get("screeningStatus")),
        "scoreItems": [
            {"评分项": "技能匹配", "得分": display_score(score.get("skillScore"))},
            {"评分项": "项目相关度", "得分": display_score(score.get("projectScore"))},
            {"评分项": "实践经历", "得分": display_score(score.get("experienceScore"))},
            {"评分项": "教育背景", "得分": display_score(score.get("educationScore"))},
        ],
        "recommendationSummary": str(recommendation.get("recommendationReason") or "暂无推荐理由"),
        "risks": structured_text_items(recommendation.get("riskNotesJson")),
        "jobRequiredSkills": normalize_text_list(job.get("requiredSkills")),
        "jobPreferredSkills": normalize_text_list(job.get("preferredSkills")),
        "skills": structured_text_items(profile.get("skillsJson")),
        "education": structured_text_items(profile.get("educationJson")),
        "projects": structured_text_items(profile.get("projectsJson")),
        "internships": structured_text_items(profile.get("internshipsJson")),
    }


def normalize_job_jd(payload: dict) -> dict:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    job_name = str(payload.get("job_name") or payload.get("岗位名称") or "").strip()
    return {
        "id": str(payload.get("id") or f"JD-{datetime.now().strftime('%Y%m%d%H%M%S')}"),
        "job_name": job_name or "未命名岗位",
        "responsibilities": str(payload.get("responsibilities") or "").strip(),
        "required_skills": normalize_text_list(payload.get("required_skills")),
        "bonus_items": normalize_text_list(payload.get("bonus_items")),
        "education_requirement": str(payload.get("education_requirement") or "本科").strip(),
        "experience_requirement": str(payload.get("experience_requirement") or "不限").strip(),
        "headcount": max(1, int(payload.get("headcount") or 1)),
        "location": str(payload.get("location") or "待定").strip(),
        "salary_range": str(payload.get("salary_range") or "面议").strip(),
        "status": str(payload.get("status") or "招聘中").strip(),
        "created_at": str(payload.get("created_at") or now),
        "updated_at": str(payload.get("updated_at") or now),
    }


def normalize_backend_user(user: dict) -> dict:
    safe_user = _sanitize_sensitive(user or {})
    role = safe_user.get("role") or "employee"
    backend_id = safe_user.get("id")
    return {
        **safe_user,
        "backend_id": backend_id,
        "employee_id": str(backend_id or safe_user.get("username", "")),
        "name": safe_user.get("name") or safe_user.get("username") or "未命名用户",
        "department": safe_user.get("department") or "-",
        "role": role,
    }


def status_text(status: Any) -> str:
    status_value = str(status or "").upper()
    mapping = {
        "PENDING": "待审批",
        "APPROVING": "待审批",
        "APPROVED": "已通过",
        "FINISHED": "已通过",
        "REJECTED": "已驳回",
        "PASS": "已通过",
        "REJECT": "已驳回",
    }
    return mapping.get(status_value, str(status or "待审批"))


def date_range_text(start_time: Any, end_time: Any) -> str:
    start_text = str(start_time or "")
    end_text = str(end_time or "")
    if start_text and end_text and start_text != end_text:
        return f"{start_text} 至 {end_text}"
    return start_text or end_text or "-"


def normalize_leave(item: dict) -> dict:
    if not isinstance(item, dict):
        return {}
    start_time = item.get("startTime") or item.get("start")
    end_time = item.get("endTime") or item.get("end") or start_time
    status = item.get("status") or item.get("leaveStatus")
    leave_id = item.get("leaveId") or item.get("id")
    applicant = item.get("applicant") or item.get("applicantName") or item.get("userName") or f"用户 {item.get('userId', '-')}"
    return {
        "id": leave_id,
        "leaveId": leave_id,
        "userId": item.get("userId"),
        "applicant": applicant,
        "leaveType": item.get("leaveType") or item.get("type") or "请假",
        "startTime": start_time,
        "endTime": end_time,
        "dateRange": date_range_text(start_time, end_time),
        "days": item.get("days"),
        "reason": item.get("reason"),
        "status": status,
        "statusText": status_text(status),
        "createTime": item.get("createTime"),
    }


def normalize_pending_leave_workflow(item: dict) -> dict:
    if not isinstance(item, dict):
        return {}
    normalized_leave = normalize_leave(
        {
            "id": item.get("leaveId") or item.get("businessId"),
            "userId": item.get("applicantUserId"),
            "startTime": item.get("startTime"),
            "endTime": item.get("endTime"),
            "days": item.get("days"),
            "reason": item.get("reason"),
            "status": item.get("leaveStatus") or item.get("state"),
        }
    )
    workflow_id = item.get("workflowId") or item.get("id")
    state = item.get("state") or normalized_leave.get("status")
    return {
        **normalized_leave,
        "workflowId": workflow_id,
        "businessType": item.get("businessType", "LEAVE"),
        "businessId": item.get("businessId") or normalized_leave.get("leaveId"),
        "state": state,
        "stateText": status_text(state),
        "currentApproverId": item.get("currentApproverId"),
        "createTime": item.get("createTime"),
    }


def normalize_workflow_status(item: dict, approved: bool | None = None) -> dict:
    if not isinstance(item, dict):
        item = {}
    state = item.get("state")
    if not state and approved is not None:
        state = "FINISHED" if approved else "REJECTED"
    workflow_id = item.get("workflowId") or item.get("id")
    return {
        **_sanitize_sensitive(item),
        "workflowId": workflow_id,
        "state": state,
        "stateText": status_text(state),
    }
