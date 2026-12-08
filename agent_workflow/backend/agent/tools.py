from __future__ import annotations

import re
import sys
import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from .data_repository import get_data_repository
from .resume_screening import ScreeningStatus, calculate_resume_score
from .state import AgentState


PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

_ENV_FILE_LOADED = False


DEMO_LOGIN_USERS = {
    "employee": {"name": "张同学", "department": "研发中心", "employee_id": "E202607", "role_label": "员工"},
    "hr": {"name": "黄 HR", "department": "人力资源部", "employee_id": "HR001", "role_label": "HR"},
    "manager": {"name": "刘主管", "department": "研发中心", "employee_id": "M001", "role_label": "主管"},
    "admin": {"name": "系统管理员", "department": "平台运维组", "employee_id": "A001", "role_label": "管理员"},
}

MOCK_CANDIDATE_RESUMES = {
    "候选人A": (
        "候选人A，本科，熟悉 Python、SQL、LangGraph、RAG，"
        "参与过企业知识库 Agent 项目，有 AI 应用实习经历，目标岗位 AI 应用实习生。"
    ),
    "候选人B": (
        "候选人B，本科，熟悉 Java、Spring Boot、MySQL、SQL，"
        "做过后端接口和数据管理项目，有软件开发实习经历，目标岗位 Java 后端实习生。"
    ),
}


def query_policy_tool(question: str) -> dict[str, Any]:
    try:
        from rag.retriever import answer_policy_question

        rag_result = answer_policy_question(question)
        return {
            **rag_result,
            "retrieval_mode": "rag",
        }
    except Exception as exc:
        return {
            "answer": "企业制度知识库暂时不可用，请稍后再试。",
            "source": "RAG知识库",
            "sources": [],
            "contexts": [],
            "retrieval_mode": "unavailable",
            "rag_error": str(exc),
        }


def query_leave_balance_tool(user_id: str) -> dict[str, Any]:
    balance = get_data_repository().get_leave_balance(user_id)
    return {"user_id": user_id, **balance}


def create_leave_request_tool(state: AgentState) -> dict[str, Any]:
    user_id = state.get("user_id", "u001")
    slots = state.get("slots", {})
    request = get_data_repository().create_leave_request(
        user_id=user_id,
        leave_type=slots.get("leave_type", "年假"),
        leave_days=slots.get("leave_days"),
        leave_start_date=slots.get("leave_start_date"),
        reason=slots.get("reason", ""),
    )
    return {**request, "message": "请假申请已生成，等待主管审批。"}


def query_salary_tool(
    user_id: str,
    user_role: str,
    target_user_id: str,
    month: str = "2026-07",
) -> dict[str, Any]:
    access = _check_salary_access(user_id, user_role, target_user_id)
    if not access["allowed"]:
        return {
            "allowed": False,
            "reason": access["reason"],
            "target_user_id": target_user_id,
            "month": month,
        }

    slip = get_data_repository().get_salary_slip(target_user_id, month)
    if not slip:
        return {
            "allowed": True,
            "found": False,
            "target_user_id": target_user_id,
            "month": month,
            "message": "未找到该月份工资条。",
        }

    deductions = {
        "social_security": slip["social_security"],
        "housing_fund": slip["housing_fund"],
        "tax": slip["tax"],
    }
    return {
        "allowed": True,
        "found": True,
        "user_id": user_id,
        "target_user_id": target_user_id,
        "month": month,
        "employee_name": slip["employee_name"],
        "department": slip["department"],
        "base_salary": slip["base_salary"],
        "performance_bonus": slip["performance_bonus"],
        "deductions": deductions,
        "total_deductions": sum(deductions.values()),
        "net_salary": slip["net_salary"],
    }


SKILL_CATALOG = (
    "Python",
    "Java",
    "Spring",
    "Spring Boot",
    "SQL",
    "MySQL",
    "Redis",
    "Vue",
    "React",
    "JavaScript",
    "TypeScript",
    "LangChain",
    "LangGraph",
    "RAG",
    "OpenAI",
    "大模型",
)

JD_PROFILES = {
    "Java 后端实习生": {
        "required_skills": ["Java", "Spring Boot", "MySQL", "SQL"],
        "education_requirement": "本科",
        "min_experience_years": 0,
        "keywords": ["后端", "接口", "数据库", "项目", "Spring"],
    },
    "前端开发实习生": {
        "required_skills": ["JavaScript", "TypeScript", "Vue", "React"],
        "education_requirement": "本科",
        "min_experience_years": 0,
        "keywords": ["前端", "组件", "页面", "交互", "项目"],
    },
    "AI 应用实习生": {
        "required_skills": ["Python", "SQL", "LangChain", "LangGraph", "RAG"],
        "education_requirement": "本科",
        "min_experience_years": 0,
        "keywords": ["大模型", "Agent", "知识库", "检索", "项目"],
    },
}

SCORE_WEIGHTS = {
    "skill_match": 0.35,
    "project_experience": 0.25,
    "education": 0.15,
    "internship_experience": 0.15,
    "keyword_coverage": 0.10,
}


def parse_jd_tool(text: str) -> dict[str, Any]:
    rule_result = _parse_jd_by_rules(text)
    llm_result, llm_error = _parse_with_glm("jd", text)
    if llm_result:
        parsed = _normalize_glm_jd(llm_result, rule_result)
        return {
            **parsed,
            "parse_mode": "glm",
            "llm_model": _glm_parse_model_name(),
        }

    result = {**rule_result, "parse_mode": "rule"}
    if llm_error:
        result["llm_error"] = llm_error
    return result


def _parse_jd_by_rules(text: str) -> dict[str, Any]:
    position = _detect_position(text)
    profile = JD_PROFILES[position]
    explicit_skills = _extract_skills(text)
    required_skills = explicit_skills or profile["required_skills"]
    keywords = sorted(set(profile["keywords"] + _extract_keywords(text)))
    return {
        "position": position,
        "required_skills": required_skills,
        "education_requirement": profile["education_requirement"],
        "min_experience_years": profile["min_experience_years"],
        "keywords": keywords,
    }


def parse_resume_tool(text: str) -> dict[str, Any]:
    rule_result = _parse_resume_by_rules(text)
    llm_result, llm_error = _parse_with_glm("resume", text)
    if llm_result:
        parsed = _normalize_glm_resume(llm_result, rule_result, text)
        return {
            **parsed,
            "parse_mode": "glm",
            "llm_model": _glm_parse_model_name(),
        }

    result = {**rule_result, "parse_mode": "rule"}
    if llm_error:
        result["llm_error"] = llm_error
    return result


def _parse_resume_by_rules(text: str) -> dict[str, Any]:
    skills = _extract_skills(text)
    education = _extract_education(text)
    experience_years = _extract_experience_years(text)
    project_keywords = _extract_project_keywords(text)
    projects = _extract_resume_entries(text, ("项目经历", "项目"))
    internships = _extract_resume_entries(text, ("实习经历", "工作经历", "实践经历"))
    has_internship = any(word in text for word in ("实习", "工作经历", "项目经历", "实践"))
    return {
        "skills": skills,
        "education": education,
        "experience_years": experience_years,
        "project_keywords": project_keywords,
        "projects": projects,
        "internships": internships,
        "has_internship": has_internship,
        "raw_text_length": len(text),
    }


def score_resume_tool(jd: dict[str, Any], resume: dict[str, Any]) -> dict[str, Any]:
    required_skills = jd.get("required_skills", [])
    resume_skills = resume.get("skills", [])
    project_evidence = resume.get("projects") or resume.get("project_keywords", [])
    backend_score = calculate_resume_score(
        {
            "requiredSkills": required_skills,
            "preferredSkills": jd.get("preferred_skills", []),
            "keywords": jd.get("keywords", []),
            "educationRequirement": jd.get("education_requirement", "本科"),
            "minExperienceYears": jd.get("min_experience_years", 0),
        },
        {
            "skills": [{"name": skill} for skill in resume_skills],
            "projects": project_evidence,
            "internships": ["relevant experience"] if resume.get("has_internship") else [],
            "education": [resume.get("education", "")],
            "certificates": resume.get("certificates", []),
        },
    )
    matched_skills = backend_score.matchedSkills
    missing_skills = backend_score.missingRequiredSkills
    matched_keywords = _ordered_intersection(jd.get("keywords", []), resume.get("project_keywords", []) + resume_skills)
    keyword_score = _ratio_score(len(matched_keywords), len(jd.get("keywords", [])))

    dimension_scores = {
        "skill_match": backend_score.skillScore,
        "project_experience": backend_score.projectScore,
        "education": backend_score.educationScore,
        "internship_experience": backend_score.experienceScore,
        "keyword_coverage": keyword_score,
    }
    weighted_score = backend_score.finalScore
    recommended = backend_score.screeningStatus is ScreeningStatus.RECOMMENDED
    gap_items = _build_gap_items(missing_skills, dimension_scores, jd)
    recommendation = "".join(backend_score.reasons)
    position_match = _build_position_match(jd, resume, dimension_scores, weighted_score, matched_skills, missing_skills)
    resume_analysis = _build_resume_analysis(jd, resume, dimension_scores, matched_skills, missing_skills)
    question_groups = _build_interview_question_groups(jd, resume, matched_skills, missing_skills, dimension_scores)
    interview_question_sets = _build_interview_question_sets(
        jd,
        resume,
        matched_skills,
        missing_skills,
        dimension_scores,
        resume_analysis,
    )
    interview_question_sets, question_generation_mode = _refine_interview_question_sets_with_llm(
        interview_question_sets, jd, resume, matched_skills, missing_skills, resume_analysis
    )
    interview_questions = [
        question
        for question_set in interview_question_sets.values()
        for question in question_set
    ]

    return {
        "score": weighted_score,
        "screening_status": backend_score.screeningStatus.value,
        "applied_position": jd.get("position"),
        "position_match": position_match,
        "dimension_scores": dimension_scores,
        "weights": SCORE_WEIGHTS,
        "matched_items": {
            "skills": matched_skills,
            "keywords": matched_keywords,
        },
        "gap_items": gap_items,
        "recommended_for_interview": recommended,
        "recommendation": recommendation,
        "resume_analysis": resume_analysis,
        "interview_focus": [group["focus"] for group in question_groups],
        "question_groups": question_groups,
        "interview_question_sets": interview_question_sets,
        "interview_questions": interview_questions,
        "question_generation_mode": question_generation_mode,
    }


def resume_match_tool(text: str) -> dict[str, Any]:
    jd = parse_jd_tool(text)
    resume = parse_resume_tool(text)
    score_result = score_resume_tool(jd, resume)
    return {
        **score_result,
        "jd": jd,
        "resume": resume,
        "matched_keywords": score_result["matched_items"]["skills"] + score_result["matched_items"]["keywords"],
        "summary": "已完成简历多维度加权评分。",
    }


def candidate_compare_tool(target_position: str = "", top_n: int = 3) -> dict[str, Any]:
    target_position = target_position or "AI 应用实习生"
    top_n = max(1, min(int(top_n or 3), 20))
    candidates = _load_candidate_pool(target_position)
    ranking = []

    for candidate in candidates:
        candidate_text = _candidate_to_scoring_text(candidate, target_position)
        result = resume_match_tool(candidate_text)
        ranking.append(
            {
                "candidate_id": candidate.get("id", ""),
                "name": candidate.get("name") or candidate.get("candidate_name") or "未命名候选人",
                "file_name": candidate.get("file_name", ""),
                "target_position": target_position,
                "score": result.get("score", 0),
                "match_level": result.get("position_match", {}).get("level", "待评估"),
                "recommended_for_interview": result.get("recommended_for_interview", False),
                "dimension_scores": result.get("dimension_scores", {}),
                "matched_skills": result.get("matched_items", {}).get("skills", []),
                "gap_items": result.get("gap_items", []),
                "strengths": result.get("resume_analysis", {}).get("strengths", []),
                "risks": result.get("resume_analysis", {}).get("risks", []),
                "interview_question_sets": result.get("interview_question_sets", {}),
                "raw_result": result,
            }
        )

    ranking.sort(
        key=lambda item: (
            float(item.get("score") or 0),
            bool(item.get("recommended_for_interview")),
            len(item.get("matched_skills", [])),
        ),
        reverse=True,
    )
    for index, item in enumerate(ranking, start=1):
        item["rank"] = index

    top_candidates = ranking[:top_n]
    return {
        "target_position": target_position,
        "top_n": top_n,
        "candidate_count": len(ranking),
        "ranking": ranking,
        "top_candidates": top_candidates,
        "summary": (
            f"已对 {len(ranking)} 位候选人按 {target_position} 批量评分，"
            f"返回 Top {min(top_n, len(top_candidates))}。"
        ),
    }


def schedule_interview_tool(
    candidate_slots: list[tuple[str, str]] | None = None,
    interviewer_slots: dict[str, list[tuple[str, str]]] | None = None,
    room_slots: dict[str, list[tuple[str, str]]] | None = None,
    duration_minutes: int = 60,
    candidate_name: str = "候选人A",
    position: str = "",
    interview_round: str = "一面",
    interview_time: str = "",
    interviewer: str = "",
    interview_method: str = "",
    location_or_link: str = "",
) -> dict[str, Any]:
    if interview_time and interviewer:
        method = interview_method or ("线上面试" if location_or_link.startswith("http") else "线下面试")
        location = location_or_link or ("会议链接待生成" if "线上" in method else "地点待确认")
        position = position or _default_candidate_position(candidate_name)
        interview = get_data_repository().create_interview(
            candidate_name=candidate_name,
            position=position,
            interview_round=interview_round or "一面",
            interview_time=interview_time,
            end_time="",
            interviewer=interviewer,
            interview_method=method,
            location_or_link=location,
            duration_minutes=duration_minutes,
        )
        return {
            "status": "scheduled",
            "mode": "direct_arrangement",
            "candidate_name": candidate_name,
            "position": position,
            "interview_round": interview_round or "一面",
            "interview_time": interview_time,
            "interviewer": interviewer,
            "interview_method": method,
            "location_or_link": location,
            "duration_minutes": duration_minutes,
            **interview,
            "message": "已根据 HR 提供的信息生成面试安排。",
        }

    repository = get_data_repository()
    candidate_slots = candidate_slots or repository.get_interview_availability("candidate").get(candidate_name, [])
    interviewer_slots = interviewer_slots or repository.get_interview_availability("interviewer")
    room_slots = room_slots or repository.get_interview_availability("room")

    if not candidate_slots:
        return {
            "status": "unavailable",
            "candidate_name": candidate_name,
            "duration_minutes": duration_minutes,
            "conflict_reason": "未找到候选人的可用时间。",
            "candidate_slots": [],
            "interviewer_slots": interviewer_slots,
            "room_slots": room_slots,
            "available_options": [],
        }

    options = _find_interview_options(candidate_slots, interviewer_slots, room_slots, duration_minutes)
    if not options:
        return {
            "status": "unavailable",
            "candidate_name": candidate_name,
            "duration_minutes": duration_minutes,
            "conflict_reason": "候选人、面试官和会议室没有满足时长要求的共同空闲时间。",
            "candidate_slots": candidate_slots,
            "interviewer_slots": interviewer_slots,
            "room_slots": room_slots,
            "available_options": [],
            "checked_combinations": len(candidate_slots) * sum(len(v) for v in interviewer_slots.values()) * sum(len(v) for v in room_slots.values()),
        }

    selected = options[0]
    position = position or _default_candidate_position(candidate_name)
    interview = repository.create_interview(
        candidate_name=candidate_name,
        position=position,
        interview_round=interview_round or "一面",
        interview_time=selected["start_time"],
        end_time=selected["end_time"],
        interviewer=selected["interviewer"],
        interview_method="线下面试",
        location_or_link=selected["room"],
        duration_minutes=duration_minutes,
    )
    return {
        "status": "scheduled",
        "candidate_name": candidate_name,
        "duration_minutes": duration_minutes,
        "start_time": selected["start_time"],
        "end_time": selected["end_time"],
        "interviewer": selected["interviewer"],
        "room": selected["room"],
        "conflict_reason": "",
        "candidate_slots": candidate_slots,
        "interviewer_slots": interviewer_slots,
        "room_slots": room_slots,
        "available_options": options,
        **interview,
        "message": "已基于候选人、面试官和会议室的可用时间选择最早可用排期。",
    }


def candidate_review_schedule_tool(
    candidate_name: str = "候选人A",
    duration_minutes: int = 60,
) -> dict[str, Any]:
    resume_text = MOCK_CANDIDATE_RESUMES.get(candidate_name)
    if not resume_text:
        return {
            "status": "unavailable",
            "candidate_name": candidate_name,
            "resume_found": False,
            "message": "未找到候选人简历，请先上传或录入候选人简历。",
        }

    resume_result = resume_match_tool(resume_text)
    schedule_result = schedule_interview_tool(
        candidate_name=candidate_name,
        duration_minutes=duration_minutes,
    )
    return {
        "status": schedule_result.get("status", "unavailable"),
        "candidate_name": candidate_name,
        "resume_found": True,
        "resume_text": resume_text,
        "resume_result": resume_result,
        "schedule_result": schedule_result,
        "message": "已完成候选人简历评估与面试排期。",
    }


def _default_candidate_position(candidate_name: str) -> str:
    if candidate_name == "候选人A":
        return "AI 应用实习生"
    if candidate_name == "候选人B":
        return "Java 后端实习生"
    return "待确认岗位"


def _parse_with_glm(task: str, text: str) -> tuple[dict[str, Any] | None, str]:
    if not _glm_parse_enabled():
        return None, ""

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    base_url = os.getenv("OPENAI_BASE_URL", "https://open.bigmodel.cn/api/paas/v4").rstrip("/")
    if not api_key:
        return None, ""

    system_prompt = (
        "你是企业 HR Agent 的结构化信息抽取器。"
        "只输出 JSON 对象，不要 Markdown，不要解释。"
        "缺失字段使用空字符串、空数组、0 或 false。"
    )
    if task == "jd":
        user_payload = {
            "task": "parse_job_jd",
            "schema": {
                "position": "岗位名称",
                "required_skills": ["必备技能"],
                "bonus_items": ["加分项"],
                "education_requirement": "学历要求",
                "min_experience_years": 0,
                "keywords": ["岗位关键词"],
                "responsibilities": ["岗位职责"],
            },
            "text": text[:6000],
        }
    else:
        user_payload = {
            "task": "parse_resume",
            "schema": {
                "name": "候选人姓名",
                "education": "学历",
                "major": "专业",
                "school": "学校",
                "skills": ["技能栈"],
                "project_keywords": ["项目关键词"],
                "projects": ["项目经历摘要"],
                "internships": ["实习/工作经历摘要"],
                "experience_years": 0,
                "has_internship": False,
                "certificates": ["证书或竞赛"],
                "target_position": "求职意向",
            },
            "text": text[:6000],
        }

    try:
        import requests

        response = requests.post(
            f"{base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": _glm_parse_model_name(),
                "temperature": 0,
                "max_tokens": int(os.getenv("HR_AGENT_PARSE_MAX_TOKENS", "900")),
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
                ],
            },
            timeout=float(os.getenv("HR_AGENT_PARSE_TIMEOUT", os.getenv("HR_AGENT_INTENT_TIMEOUT", "30"))),
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        payload = _parse_json_object(content)
        if isinstance(payload, dict):
            return payload, ""
        return None, "GLM 返回内容不是可解析的 JSON 对象"
    except Exception as exc:
        return None, f"GLM 解析暂不可用：{type(exc).__name__}"


def _glm_parse_enabled() -> bool:
    _load_env_file_once()
    enabled = os.getenv("HR_AGENT_PARSE_LLM_ENABLED")
    if enabled is not None and enabled.lower() in {"0", "false", "no", "off"}:
        return False
    return bool(os.getenv("OPENAI_API_KEY", "").strip())


def _glm_parse_model_name() -> str:
    _load_env_file_once()
    return (
        os.getenv("HR_AGENT_PARSE_MODEL")
        or os.getenv("HR_AGENT_INTENT_MODEL")
        or os.getenv("OPENAI_MODEL")
        or "glm-4.7-flash"
    )


def _load_env_file_once() -> None:
    global _ENV_FILE_LOADED
    if _ENV_FILE_LOADED:
        return
    _ENV_FILE_LOADED = True

    env_path = PROJECT_ROOT / ".env"
    if not env_path.exists():
        return
    try:
        lines = env_path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _parse_json_object(content: str) -> dict[str, Any] | None:
    content = content.strip()
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?\s*", "", content, flags=re.I)
        content = re.sub(r"\s*```$", "", content)
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", content, flags=re.S)
        if not match:
            return None
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return None


def _normalize_glm_jd(payload: dict[str, Any], fallback: dict[str, Any]) -> dict[str, Any]:
    position = _clean_text(payload.get("position")) or fallback["position"]
    required_skills = _clean_list(payload.get("required_skills")) or fallback["required_skills"]
    bonus_items = _clean_list(payload.get("bonus_items"))
    keywords = _clean_list(payload.get("keywords")) or fallback["keywords"]
    education_requirement = _clean_text(payload.get("education_requirement")) or fallback["education_requirement"]
    min_experience_years = _safe_int(payload.get("min_experience_years"), fallback.get("min_experience_years", 0))
    responsibilities = _clean_list(payload.get("responsibilities"))

    return {
        "position": position,
        "required_skills": required_skills,
        "bonus_items": bonus_items,
        "education_requirement": education_requirement,
        "min_experience_years": min_experience_years,
        "keywords": _dedupe_keep_order(keywords),
        "responsibilities": responsibilities,
    }


def _normalize_glm_resume(payload: dict[str, Any], fallback: dict[str, Any], text: str) -> dict[str, Any]:
    skills = _clean_list(payload.get("skills")) or fallback["skills"]
    project_keywords = _clean_list(payload.get("project_keywords")) or fallback["project_keywords"]
    projects = _clean_list(payload.get("projects")) or fallback.get("projects", [])
    internships = _clean_list(payload.get("internships")) or fallback.get("internships", [])
    has_internship = bool(payload.get("has_internship")) or bool(internships) or fallback["has_internship"]

    return {
        "name": _clean_text(payload.get("name")),
        "education": _clean_text(payload.get("education")) or fallback["education"],
        "major": _clean_text(payload.get("major")),
        "school": _clean_text(payload.get("school")),
        "skills": _dedupe_keep_order(skills),
        "experience_years": _safe_int(payload.get("experience_years"), fallback.get("experience_years", 0)),
        "project_keywords": _dedupe_keep_order(project_keywords),
        "projects": projects,
        "internships": internships,
        "has_internship": has_internship,
        "certificates": _clean_list(payload.get("certificates")),
        "target_position": _clean_text(payload.get("target_position")),
        "raw_text_length": len(text),
    }


def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _clean_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        raw_items = value
    else:
        raw_items = re.split(r"[,，、;\n]+", str(value))
    return [str(item).strip() for item in raw_items if str(item).strip()]


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _load_candidate_pool(target_position: str) -> list[dict[str, Any]]:
    parsed_path = PROJECT_ROOT / "data" / "parsed_resumes.json"
    if parsed_path.exists():
        try:
            data = json.loads(parsed_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = []
        if isinstance(data, list) and data:
            return [item for item in data if isinstance(item, dict)]

    return [
        {
            "id": f"MOCK-{name}",
            "name": name,
            "target_position": target_position or _default_candidate_position(name),
            "raw_text_preview": resume_text,
        }
        for name, resume_text in MOCK_CANDIDATE_RESUMES.items()
    ]


def _candidate_to_scoring_text(candidate: dict[str, Any], target_position: str) -> str:
    parts = [
        f"候选人：{candidate.get('name', '')}",
        f"学历：{candidate.get('education', '')}",
        f"专业：{candidate.get('major', '')}",
        f"学校：{candidate.get('school', '')}",
        f"技能栈：{'、'.join(candidate.get('skills', []) or [])}",
        f"项目经历：{'；'.join(candidate.get('projects', []) or [])}",
        f"实习经历：{'；'.join(candidate.get('internships', []) or [])}",
        f"证书/竞赛：{'；'.join((candidate.get('certificates', []) or []) + (candidate.get('competitions', []) or []))}",
        f"求职意向：{target_position or candidate.get('target_position', '')}",
        candidate.get("raw_text_preview", ""),
    ]
    return "\n".join(str(part) for part in parts if part)


def generate_report_tool(report_type: str) -> dict[str, Any]:
    return get_data_repository().generate_report(report_type)


def login_tool(target_role: str) -> dict[str, Any]:
    user = DEMO_LOGIN_USERS.get(target_role)
    if not user:
        return {
            "success": False,
            "target_role": target_role,
            "message": "没有找到对应身份，请选择员工、HR、主管或管理员。",
        }
    return {
        "success": True,
        "target_role": target_role,
        "user": user,
        "message": f"已切换为{user['role_label']}身份：{user['name']}。",
    }


def _check_salary_access(user_id: str, user_role: str, target_user_id: str) -> dict[str, Any]:
    if user_id == target_user_id:
        return {"allowed": True, "reason": "用户查询本人薪资。"}

    if user_role == "employee":
        return {"allowed": False, "reason": "普通员工只能查询自己的工资条。"}

    if user_role == "manager":
        if get_data_repository().manager_has_employee(user_id, target_user_id):
            return {"allowed": True, "reason": "主管查询下属薪资。"}
        return {"allowed": False, "reason": "主管只能查询授权团队成员的工资条。"}

    if user_role == "admin":
        return {"allowed": True, "reason": "管理员查询授权薪资数据。"}

    if user_role == "hr":
        return {"allowed": True, "reason": "HR 查询授权薪资数据。"}

    return {"allowed": False, "reason": "当前角色没有个人薪资查询权限。"}


def _detect_position(text: str) -> str:
    lowered = text.lower()
    if "ai" in lowered or "大模型" in text or "rag" in lowered or "agent" in lowered:
        return "AI 应用实习生"
    if "前端" in text or "vue" in lowered or "react" in lowered:
        return "前端开发实习生"
    return "Java 后端实习生"


def _extract_skills(text: str) -> list[str]:
    lowered = text.lower()
    skills = []
    for skill in SKILL_CATALOG:
        if skill.lower() in lowered or skill in text:
            skills.append(skill)
    if "Spring Boot" in skills and "Spring" in skills:
        skills.remove("Spring")
    return skills


def _extract_keywords(text: str) -> list[str]:
    candidates = ["后端", "前端", "接口", "数据库", "组件", "项目", "Agent", "知识库", "检索", "面试", "实习"]
    return [keyword for keyword in candidates if keyword.lower() in text.lower()]


def _extract_project_keywords(text: str) -> list[str]:
    candidates = [
        "后端",
        "前端",
        "接口",
        "数据库",
        "组件",
        "项目",
        "系统",
        "平台",
        "Agent",
        "知识库",
        "检索",
        "RAG",
        "实习",
    ]
    return [keyword for keyword in candidates if keyword.lower() in text.lower()]


def _extract_multiline_resume_entries(text: str, labels: tuple[str, ...]) -> list[str]:
    """Extract entries when a resume puts the section title on its own line."""

    entries: list[str] = []
    label_pattern = "|".join(re.escape(label) for label in sorted(labels, key=len, reverse=True))
    heading_pattern = re.compile(rf"^\s*(?:{label_pattern})\s*[\uff1a:\u2014-]?\s*$", re.IGNORECASE)
    section_pattern = re.compile(
        r"^\s*(?:\u6559\u80b2(?:\u7ecf\u5386|\u80cc\u666f)?|\u6280\u80fd(?:\u6808)?|\u9879\u76ee(?:\u7ecf\u5386|\u7ecf\u9a8c|\u5b9e\u8df5)?|"
        r"\u5b9e\u4e60(?:\u7ecf\u5386|\u7ecf\u9a8c)?|\u5de5\u4f5c(?:\u7ecf\u5386|\u7ecf\u9a8c)?|\u8bc1\u4e66|\u83b7\u5956|\u5956\u9879|"
        r"\u6c42\u804c\u610f\u5411|\u81ea\u6211\u8bc4\u4ef7)\s*(?:[\uff1a:\u2014-].*)?$",
        re.IGNORECASE,
    )
    lines = [line.strip() for line in re.split(r"[\r\n]+", text)]
    for index, line in enumerate(lines):
        if not heading_pattern.match(line):
            continue
        following: list[str] = []
        for next_line in lines[index + 1:]:
            if not next_line:
                if following:
                    break
                continue
            if section_pattern.match(next_line):
                break
            following.append(next_line)
            if len(following) >= 4:
                break
        entry = " ".join(following).strip(" \u3002\uff1b;")
        if entry:
            entries.append(entry)
    return entries


def _extract_resume_entries(text: str, labels: tuple[str, ...]) -> list[str]:
    """Preserve explicit project/internship evidence for targeted interview questions."""

    entries = _extract_multiline_resume_entries(text, labels)
    label_pattern = "|".join(re.escape(label) for label in labels)
    for line in re.split(r"[\r\n]+", text):
        match = re.search(rf"(?:{label_pattern})\s*[：:]\s*(.+)", line, flags=re.IGNORECASE)
        if not match:
            continue
        entry = match.group(1).strip(" 。；;")
        if entry:
            entries.append(entry)
    return _dedupe_keep_order(entries)


def _resume_entry_title(entry: str) -> str:
    """Use the named project in a question while keeping the full entry as evidence."""

    return re.split(r"[（(，,；;。:：]", entry, maxsplit=1)[0].strip() or entry


def _skill_mentioned_in_evidence(skills: list[str], evidence: str) -> str | None:
    evidence_lower = evidence.lower()
    return next((skill for skill in skills if skill.lower() in evidence_lower), None)


def _extract_education(text: str) -> str:
    if "博士" in text:
        return "博士"
    if "硕士" in text or "研究生" in text:
        return "硕士"
    if "本科" in text:
        return "本科"
    if "大专" in text or "专科" in text:
        return "大专"
    return "未提及"


def _extract_experience_years(text: str) -> int:
    matches = re.findall(r"(\d+)\s*年", text)
    if not matches:
        return 0
    return max(int(match) for match in matches)


def _ordered_intersection(expected: list[str], actual: list[str]) -> list[str]:
    actual_lower = {item.lower() for item in actual}
    return [item for item in expected if item.lower() in actual_lower]


def _ratio_score(numerator: int, denominator: int) -> int:
    if denominator <= 0:
        return 100
    return round(min(100, numerator / denominator * 100))


def _project_score(project_keywords: list[str], jd_keywords: list[str]) -> int:
    if not project_keywords:
        return 30
    overlap = _ordered_intersection(jd_keywords, project_keywords)
    base = _ratio_score(len(overlap), len(jd_keywords))
    if "项目" in project_keywords or "系统" in project_keywords or "平台" in project_keywords:
        base = max(base, 70)
    return min(100, base)


def _education_score(candidate: str, requirement: str) -> int:
    ranks = {"未提及": 0, "大专": 1, "本科": 2, "硕士": 3, "博士": 4}
    candidate_rank = ranks.get(candidate, 0)
    required_rank = ranks.get(requirement, 2)
    if candidate_rank >= required_rank:
        return 100
    if candidate_rank == required_rank - 1:
        return 70
    if candidate_rank == 0:
        return 55
    return 40


def _experience_score(years: int, required_years: int, has_internship: bool) -> int:
    if required_years and years >= required_years:
        return 100
    if has_internship:
        return 85
    if years > 0:
        return 75
    return 45


def _build_gap_items(
    missing_skills: list[str],
    dimension_scores: dict[str, int],
    jd: dict[str, Any],
) -> list[str]:
    gaps = [f"缺少技能：{skill}" for skill in missing_skills]
    if dimension_scores["project_experience"] < 70:
        gaps.append("项目经历与岗位关键词关联较弱")
    if dimension_scores["education"] < 70:
        gaps.append(f"学历未明确达到 {jd.get('education_requirement', '本科')} 要求")
    if dimension_scores["internship_experience"] < 70:
        gaps.append("未体现相关实习或工作经历")
    return gaps or ["暂无明显短板"]


def _build_resume_recommendation(
    score: float,
    recommended: bool,
    matched_skills: list[str],
    gap_items: list[str],
) -> str:
    matched_text = "、".join(matched_skills) if matched_skills else "核心技能"
    if recommended:
        return f"综合评分 {score} 分，{matched_text} 匹配较好，建议进入面试。"
    return f"综合评分 {score} 分，主要短板为：{'；'.join(gap_items[:3])}，建议补充信息后再评估。"


def _build_position_match(
    jd: dict[str, Any],
    resume: dict[str, Any],
    dimension_scores: dict[str, int],
    weighted_score: float,
    matched_skills: list[str],
    missing_skills: list[str],
) -> dict[str, Any]:
    if weighted_score >= 85:
        level = "高匹配"
        conclusion = "岗位要求与简历经历高度一致，建议优先面试。"
    elif weighted_score >= 75:
        level = "较匹配"
        conclusion = "核心能力基本匹配，建议进入面试并重点验证项目深度。"
    elif weighted_score >= 60:
        level = "可培养"
        conclusion = "具备部分相关基础，需要通过面试确认学习速度和岗位适配。"
    else:
        level = "暂不匹配"
        conclusion = "当前简历与岗位要求差距较大，建议补充材料后再评估。"

    evidence = []
    if matched_skills:
        evidence.append(f"命中岗位技能：{', '.join(matched_skills)}")
    if resume.get("has_internship"):
        evidence.append("体现实习或实践经历")
    if dimension_scores.get("project_experience", 0) >= 70:
        evidence.append("项目经历与岗位关键词有关联")

    concerns = []
    if missing_skills:
        concerns.append(f"缺少技能：{', '.join(missing_skills)}")
    if dimension_scores.get("project_experience", 0) < 70:
        concerns.append("项目架构、难点和成果描述需要进一步核实")
    if dimension_scores.get("keyword_coverage", 0) < 70:
        concerns.append("岗位关键词覆盖不足")

    return {
        "position": jd.get("position"),
        "score": weighted_score,
        "level": level,
        "conclusion": conclusion,
        "evidence": evidence or ["简历信息较少，需面试补充验证"],
        "concerns": concerns or ["暂无明显岗位匹配风险"],
    }


def _build_resume_analysis(
    jd: dict[str, Any],
    resume: dict[str, Any],
    dimension_scores: dict[str, int],
    matched_skills: list[str],
    missing_skills: list[str],
) -> dict[str, Any]:
    strengths = []
    risks = []
    suggestions = []

    if matched_skills:
        strengths.append(f"技能命中：{', '.join(matched_skills)}")
    if dimension_scores.get("project_experience", 0) >= 70:
        strengths.append("简历体现了与岗位相关的项目或系统实践")
    if dimension_scores.get("education", 0) >= 90:
        strengths.append("学历背景满足岗位基础要求")
    if resume.get("has_internship"):
        strengths.append("具备实习/实践经历，可进一步追问真实贡献")

    if missing_skills:
        risks.append(f"缺少关键技能：{', '.join(missing_skills)}")
        suggestions.append("面试中优先验证缺失技能的学习能力和替代经验")
    if dimension_scores.get("keyword_coverage", 0) < 70:
        risks.append("岗位关键词覆盖不足，可能存在经历描述不完整或匹配度不足")
        suggestions.append("要求候选人补充与 JD 关键词相关的具体案例")
    if dimension_scores.get("project_experience", 0) < 70:
        risks.append("项目经验与岗位要求的关联度偏弱")
        suggestions.append("追问项目背景、技术选型、个人职责和可量化结果")
    if not resume.get("has_internship"):
        risks.append("未明确体现实习或工作经历")
        suggestions.append("追问课程项目、开源实践或团队协作经历")

    return {
        "target_position": jd.get("position"),
        "education": resume.get("education"),
        "experience_years": resume.get("experience_years", 0),
        "strengths": strengths or ["简历信息较少，暂未识别出明显优势"],
        "risks": risks or ["暂无明显风险，建议通过面试验证真实性和深度"],
        "suggestions": suggestions or ["围绕项目细节、个人贡献和岗位动机继续追问"],
    }


def _build_interview_question_groups(
    jd: dict[str, Any],
    resume: dict[str, Any],
    matched_skills: list[str],
    missing_skills: list[str],
    dimension_scores: dict[str, int],
) -> list[dict[str, Any]]:
    groups: list[dict[str, Any]] = []
    target_position = jd.get("position", "目标岗位")
    skills = matched_skills or resume.get("skills", [])
    projects = _clean_list(resume.get("projects"))
    internships = _clean_list(resume.get("internships"))
    project_entry = projects[0] if projects else "简历中最能代表你的项目"
    project = _resume_entry_title(project_entry)
    internship = internships[0] if internships else "相关项目或实践"
    primary_skill = _skill_mentioned_in_evidence(skills, project_entry) or (skills[0] if skills else "核心技术")

    groups.extend(
        [
            {
                "focus": f"项目核验：{project}",
                "reason": "从简历中明确列出的项目切入，核验候选人的真实职责、技术决策和结果。",
                "questions": [
                    f"你在“{project}”中具体负责哪些模块？请按输入、处理过程、输出结果说明。",
                    f"围绕“{project}”，你亲自做出的一个技术取舍是什么？为什么没有选择其他方案？",
                    f"“{project}”最终如何验证效果？请给出可量化结果、用户反馈或可复现的交付物。",
                ],
            },
            {
                "focus": f"经历核验：{internship}",
                "reason": "结合候选人明确写出的实习或实践，确认协作场景与个人贡献。",
                "questions": [
                    f"在“{internship}”中，你与谁协作、如何同步进度？请讲一个具体任务。",
                    f"在这段经历里遇到过什么质量、进度或沟通问题？你如何推动解决？",
                    "请展示或描述一个你自己提交过的模块：如何拆分、测试、处理异常和维护？",
                ],
            },
            {
                "focus": f"岗位技术验证：{target_position}",
                "reason": "把简历中已命中的技能放回候选人的项目上下文中追问，而非孤立背题。",
                "questions": [
                    f"若把“{project}”中使用的方法迁移到 {target_position}，哪些部分可复用，哪些需要重做？",
                    f"请针对“{project}”中的一个关键链路说明如何定位性能、稳定性或数据正确性问题。",
                    "如果给你一个相似但需求更模糊的任务，你会先补哪些信息，再如何拆分和验收？",
                ],
            },
        ]
    )

    if skills:
        groups.append(
            {
                "focus": "技能真实性与掌握深度",
                "reason": f"简历命中 {', '.join(skills[:4])}，需要结合“{project}”确认是否只是关键词出现。",
                "questions": [
                    f"你在“{project}”中具体如何使用 {primary_skill}？请讲一个最复杂的问题和解决过程。",
                    f"若“{project}”的访问量或数据量扩大十倍，{primary_skill} 相关部分会先暴露什么问题？如何验证？",
                    f"请结合“{project}”比较 {primary_skill} 与另一种你熟悉方案的适用场景、限制和踩坑经验。",
                ],
            }
        )

    groups.append(
        {
            "focus": "项目经历与个人贡献",
            "reason": f"项目分是简历评分里的关键权重，需要核实“{project}”中的真实参与度。",
            "questions": [
                f"请用 3 分钟介绍“{project}”：背景、目标、架构和结果分别是什么？",
                f"“{project}”里哪些模块是你独立完成的？有没有可以量化的效果或指标？",
                f"“{project}”中最大的技术或协作问题是什么？你当时怎么推动解决？",
            ],
        }
    )

    if missing_skills:
        groups.append(
            {
                "focus": "岗位缺口与学习能力",
                "reason": f"简历缺少 {', '.join(missing_skills[:4])}，需要判断是否可培养。",
                "questions": [
                    f"你目前对 {missing_skills[0]} 的了解程度如何？如果入职后需要使用，你会怎么快速补齐？",
                    "过往有没有从零学习一项技术并落地的经历？请说明时间线和结果。",
                    "如果遇到陌生业务需求，你通常如何拆解、验证和交付？",
                ],
            }
        )

    if dimension_scores.get("education", 0) < 90 or not resume.get("has_internship"):
        groups.append(
            {
                "focus": "基础能力与稳定性",
                "reason": "学历、实习或经历信息不够充分，需要补充验证基础和动机。",
                "questions": [
                    "你选择这个岗位的主要原因是什么？和你过往学习/项目经历有什么连续性？",
                    "请讲一次你在压力或截止日期下完成任务的经历。",
                    "如果安排你先做基础重复性工作，你希望如何证明自己的成长速度？",
                ],
            }
        )

    return groups


def _build_interview_question_sets(
    jd: dict[str, Any],
    resume: dict[str, Any],
    matched_skills: list[str],
    missing_skills: list[str],
    dimension_scores: dict[str, int],
    resume_analysis: dict[str, Any],
) -> dict[str, list[str]]:
    projects = _clean_list(resume.get("projects"))
    if projects:
        return _build_evidence_grounded_question_sets(
            jd, resume, matched_skills, missing_skills, dimension_scores, resume_analysis, projects
        )

    target_position = jd.get("position", "目标岗位")
    skills = matched_skills or resume.get("skills", [])
    projects = _clean_list(resume.get("projects"))
    internships = _clean_list(resume.get("internships"))
    project_entry = projects[0] if projects else "简历中最能代表你的项目"
    project = _resume_entry_title(project_entry)
    internship = internships[0] if internships else "相关项目或实践"
    first_skill = _skill_mentioned_in_evidence(skills, project_entry) or (skills[0] if skills else "你最熟悉的技术")
    second_skill = next((skill for skill in skills if skill != first_skill), "另一项你熟悉的技术")
    technical_questions = [
        f"你在“{project}”中具体如何使用 {first_skill}？请从代码或设计细节说明。",
        f"请结合“{project}”比较 {first_skill} 和 {second_skill} 的适用场景、限制及一次踩坑经验。",
        f"若把“{project}”扩展为 {target_position} 的生产功能，你会先补哪些监控、测试或异常处理？",
        f"“{project}”出现性能或稳定性问题时，你会如何定位，并用什么证据证明修复有效？",
    ]

    project_questions = [
        f"请介绍“{project}”的背景、目标、整体架构和最终结果。",
        f"“{project}”中你独立负责哪些模块？边界和交付物是什么？",
        f"“{project}”中最大的技术难点是什么？你做了哪些方案取舍？",
        f"“{project}”有没有性能、稳定性或体验优化？优化前后指标如何？",
        f"如果重做“{project}”，你会优先改进哪一部分？为什么？",
    ]

    behavioral_questions = [
        f"在“{internship}”中，你负责什么，如何与他人同步进度？",
        f"“{project}”里出现技术方案分歧时，你如何推动讨论和最终决策？",
        f"如果“{project}”的同伴交付质量影响整体进度，你会怎么处理？",
        f"请结合“{project}”讲一次你在压力或截止日期下完成任务的经历。",
        f"你为什么选择 {target_position}？它与“{project}”或“{internship}”有什么连续性？",
    ]

    risk_followup_questions = []
    for skill in missing_skills[:3]:
        risk_followup_questions.append(f"简历中没有明显体现 {skill}，你目前掌握到什么程度？入职后会如何快速补齐？")
    if dimension_scores.get("project_experience", 0) < 70:
        risk_followup_questions.append("项目经历与岗位关联度不高，请补充一个最贴近该岗位的具体案例。")
    if dimension_scores.get("keyword_coverage", 0) < 70:
        risk_followup_questions.append("JD 关键词覆盖不足，你是否有相关经验但没有写在简历里？请举例说明。")
    if not resume.get("has_internship"):
        risk_followup_questions.append("简历没有明确实习经历，请说明课程项目、开源实践或团队项目中最接近真实工作的部分。")
    for risk in resume_analysis.get("risks", [])[:2]:
        risk_followup_questions.append(f"关于风险点“{risk}”，请用一个真实经历说明你的能力边界和补救方式。")

    if not risk_followup_questions:
        risk_followup_questions = [
            "简历中的项目贡献如何验证？是否可以展示代码、文档或可运行成果？",
            "你提到的核心技能是否有实际落地案例？请说明输入、处理过程和输出结果。",
            "如果面试现场给你一个相似但陌生的业务问题，你会如何拆解并验证方案？",
        ]

    return {
        "technical_questions": _dedupe_keep_order(technical_questions)[:6],
        "project_questions": _dedupe_keep_order(project_questions)[:6],
        "behavioral_questions": _dedupe_keep_order(behavioral_questions)[:6],
        "risk_followup_questions": _dedupe_keep_order(risk_followup_questions)[:6],
    }


def _build_evidence_grounded_question_sets(
    jd: dict[str, Any],
    resume: dict[str, Any],
    matched_skills: list[str],
    missing_skills: list[str],
    dimension_scores: dict[str, int],
    resume_analysis: dict[str, Any],
    projects: list[str],
) -> dict[str, list[str]]:
    """Generate questions tied to a concrete resume claim instead of a generic topic."""

    target_position = jd.get("position", "目标岗位")
    project_entry = projects[0]
    project = _resume_entry_title(project_entry)
    project_evidence = _resume_evidence_excerpt(project_entry)
    skills = matched_skills or _clean_list(resume.get("skills"))
    primary_skill = _skill_mentioned_in_evidence(skills, project_entry) or (skills[0] if skills else "简历中提到的核心技术")
    related_skills = [skill for skill in skills if skill != primary_skill][:2]
    related_skill_text = "、".join([primary_skill, *related_skills])
    internships = _clean_list(resume.get("internships"))
    internship = _resume_evidence_excerpt(internships[0]) if internships else None

    technical_questions = [
        f"简历写到“{project_evidence}”。请按请求输入、关键处理、输出结果说明 {primary_skill} 在这段实现中的具体位置，并解释你亲自完成的部分。",
        f"围绕“{project}”，你提到过 {related_skill_text}：请挑一个真实接口、数据流或调用链，说明方案取舍、失败场景和对应的测试或监控证据。",
        f"如果“{project}”出现简历所述链路的性能、稳定性或数据正确性问题，你会先看哪些日志、指标或复现步骤？请给出一次你实际使用过的判断依据。",
    ]
    project_questions = [
        f"请基于简历中的这句话“{project_evidence}”，拆解你的个人职责：哪些模块由你设计或编码、与谁协作、最终交付如何验收？",
        f"“{project}”中最能证明你技术深度的一项决策是什么？请说明备选方案、选择理由，以及结果如何量化或复盘。",
        f"将“{project}”迁移到 {target_position} 的真实工作场景时，哪些简历中的做法可以复用，哪些部分必须重做？请结合约束条件回答。",
    ]
    behavioral_questions = [
        (
            f"简历中写到“{internship}”。请挑一项具体任务说明你如何同步进度、处理分歧，并用最终产出证明个人贡献。"
            if internship
            else f"在“{project}”中，请举一个需要与他人配合的具体任务：你的输入、决策、沟通对象和交付结果分别是什么？"
        ),
        f"“{project}”遇到截止日期或方案变化时，你会怎样调整范围和优先级？请只讲一件简历中真实发生过的事情，并说明结果。",
        f"你选择 {target_position} 与“{project}”的哪一项已写经历直接相关？入职前三个月你准备把这项能力应用到什么工作任务？",
    ]

    risk_followup_questions = [
        f"JD 要求 {skill}，但“{project_evidence}”中没有明确体现它。请说明你是否做过相关实践；若没有，请给出两周内能交付的学习和验证计划。"
        for skill in missing_skills[:3]
    ]
    if dimension_scores.get("project_experience", 0) < 70:
        risk_followup_questions.append(
            f"当前项目证据主要是“{project_evidence}”。请补充一个与 {target_position} 最接近的真实场景，并说明你的角色、技术细节和可验证结果。"
        )
    if dimension_scores.get("keyword_coverage", 0) < 70:
        risk_followup_questions.append(
            f"岗位关键词与简历“{project}”的覆盖仍有限。请从已有项目中选一个对应环节，说明它如何满足岗位的具体要求，而不是仅列出技术名词。"
        )
    for risk in resume_analysis.get("risks", [])[:2]:
        risk_followup_questions.append(
            f"系统识别到“{risk}”。请用“{project}”中的一个事实说明能力边界、补救动作和验证结果。"
        )
    if not risk_followup_questions:
        risk_followup_questions.append(
            f"针对“{project_evidence}”，请展示或描述一项可核验产物（代码、接口文档、测试记录或结果指标），以证明简历中的个人贡献。"
        )

    return {
        "technical_questions": _dedupe_keep_order(technical_questions),
        "project_questions": _dedupe_keep_order(project_questions),
        "behavioral_questions": _dedupe_keep_order(behavioral_questions),
        "risk_followup_questions": _dedupe_keep_order(risk_followup_questions),
    }


def _resume_evidence_excerpt(entry: str, limit: int = 100) -> str:
    normalized = re.sub(r"\s+", " ", str(entry)).strip()
    if len(normalized) <= limit:
        return normalized
    return f"{normalized[:limit].rstrip('，,；;。 ')}…"


def _refine_interview_question_sets_with_llm(
    question_sets: dict[str, list[str]],
    jd: dict[str, Any],
    resume: dict[str, Any],
    matched_skills: list[str],
    missing_skills: list[str],
    resume_analysis: dict[str, Any],
) -> tuple[dict[str, list[str]], str]:
    """Regenerate questions with an LLM while local evidence and coverage stay authoritative."""

    if not _question_llm_enabled():
        return question_sets, "rule"

    payload = _call_question_refinement_llm(
        question_sets, jd, resume, matched_skills, missing_skills, resume_analysis
    )
    refined = _validated_refined_question_sets(payload, question_sets, resume, matched_skills)
    return (refined, "llm_generated") if refined else (question_sets, "rule_fallback")


def _question_llm_enabled() -> bool:
    _load_env_file_once()
    return os.getenv("HR_AGENT_QUESTION_LLM_ENABLED", "false").lower() in {"1", "true", "yes", "on"} \
        and bool(os.getenv("OPENAI_API_KEY", "").strip())


def _call_question_refinement_llm(
    question_sets: dict[str, list[str]],
    jd: dict[str, Any],
    resume: dict[str, Any],
    matched_skills: list[str],
    missing_skills: list[str],
    resume_analysis: dict[str, Any],
) -> dict[str, Any] | None:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    base_url = os.getenv("OPENAI_BASE_URL", "https://open.bigmodel.cn/api/paas/v4").rstrip("/")
    projects = _clean_list(resume.get("projects"))
    internships = _clean_list(resume.get("internships"))
    evidence = {
        "targetPosition": jd.get("position", ""),
        "projects": projects[:2],
        "internships": internships[:2],
        "resumeSkills": _dedupe_keep_order(matched_skills + _clean_list(resume.get("skills")))[:8],
        "skillGaps": missing_skills[:4],
        "riskNotes": _clean_list(resume_analysis.get("risks"))[:3],
    }
    job_requirements = {
        "requiredSkills": _clean_list(jd.get("required_skills") or jd.get("requiredSkills"))[:8],
        "preferredSkills": _clean_list(jd.get("bonus_items") or jd.get("preferredSkills"))[:6],
        "responsibilities": _clean_list(jd.get("responsibilities"))[:4],
    }
    request_payload = {
        "task": "generate_evidence_grounded_interview_questions",
        "rules": [
            "可重写或替换草稿问题的切入点，但不得新增、删除或合并问题；每个分类的题数必须保持不变。",
            "每个问题必须明确包含至少一个来自 resumeEvidence 的项目、技能或实习锚点。",
            "不得捏造候选人经历、指标、职责、公司或技术；不要提及年龄、性别等个人属性。",
            "每题只考察一个可回答的重点，优先追问实现细节、个人贡献、技术取舍、验证方式或协作决策。",
            "按分类保持考察目标：technical_questions 考察技术实现，project_questions 考察项目职责与结果，behavioral_questions 考察协作决策，risk_followup_questions 核实风险或技能缺口。",
            "使用自然、专业的中文，避免空泛的“请介绍一下”；只输出符合 responseSchema 的纯 JSON。",
        ],
        "resumeEvidence": evidence,
        "jobRequirements": job_requirements,
        "draftQuestionSets": question_sets,
        "responseSchema": {"questionSets": question_sets},
    }
    try:
        import requests

        response = requests.post(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": _question_model_name(),
                "temperature": 0.35,
                "max_tokens": int(os.getenv("HR_AGENT_QUESTION_MAX_TOKENS", "1400")),
                "messages": [
                    {
                        "role": "system",
                        "content": "你是招聘面试问题生成助手。请根据简历证据、岗位要求和草稿题目重新组织更具针对性的面试问题；可以改变问题的表达和切入点，但不能补充简历中不存在的事实，且必须遵守题数和证据锚点约束。只输出 JSON。",
                    },
                    {"role": "user", "content": json.dumps(request_payload, ensure_ascii=False)},
                ],
            },
            timeout=float(os.getenv("HR_AGENT_QUESTION_TIMEOUT", "8")),
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        parsed = _parse_json_object(content)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        return None


def _question_model_name() -> str:
    return os.getenv("HR_AGENT_QUESTION_MODEL") or _glm_parse_model_name()


def _validated_refined_question_sets(
    payload: dict[str, Any] | None,
    original: dict[str, list[str]],
    resume: dict[str, Any],
    matched_skills: list[str],
) -> dict[str, list[str]] | None:
    if not isinstance(payload, dict):
        return None
    candidate_sets = payload.get("questionSets")
    if not isinstance(candidate_sets, dict) or set(candidate_sets) != set(original):
        return None
    anchors = _resume_question_anchors(resume, matched_skills)
    if not anchors:
        return None

    refined: dict[str, list[str]] = {}
    for category, source_questions in original.items():
        questions = candidate_sets.get(category)
        if not isinstance(questions, list) or len(questions) != len(source_questions):
            return None
        cleaned = [str(question).strip() for question in questions]
        if any(not question or len(question) > 260 or not _contains_resume_anchor(question, anchors) for question in cleaned):
            return None
        refined[category] = cleaned
    return refined


def _resume_question_anchors(resume: dict[str, Any], matched_skills: list[str]) -> list[str]:
    project_titles = [_resume_entry_title(entry) for entry in _clean_list(resume.get("projects"))]
    internship_titles = [_resume_entry_title(entry) for entry in _clean_list(resume.get("internships"))]
    skills = _dedupe_keep_order(matched_skills + _clean_list(resume.get("skills")))
    return [anchor for anchor in _dedupe_keep_order(project_titles + internship_titles + skills) if len(anchor.strip()) >= 2]


def _contains_resume_anchor(question: str, anchors: list[str]) -> bool:
    normalized_question = question.casefold()
    return any(anchor.casefold() in normalized_question for anchor in anchors)


def _dedupe_keep_order(items: list[str]) -> list[str]:
    deduped = []
    for item in items:
        if item and item not in deduped:
            deduped.append(item)
    return deduped


def _find_interview_options(
    candidate_slots: list[tuple[str, str]],
    interviewer_slots: dict[str, list[tuple[str, str]]],
    room_slots: dict[str, list[tuple[str, str]]],
    duration_minutes: int,
) -> list[dict[str, Any]]:
    duration = timedelta(minutes=duration_minutes)
    options: list[dict[str, Any]] = []

    for candidate_start, candidate_end in _normalize_intervals(candidate_slots):
        for interviewer, interviewer_intervals in interviewer_slots.items():
            for interviewer_start, interviewer_end in _normalize_intervals(interviewer_intervals):
                people_start = max(candidate_start, interviewer_start)
                people_end = min(candidate_end, interviewer_end)
                if people_end - people_start < duration:
                    continue

                for room, room_intervals in room_slots.items():
                    for room_start, room_end in _normalize_intervals(room_intervals):
                        start = max(people_start, room_start)
                        end = min(people_end, room_end)
                        if end - start >= duration:
                            scheduled_end = start + duration
                            options.append(
                                {
                                    "start_time": _format_dt(start),
                                    "end_time": _format_dt(scheduled_end),
                                    "available_until": _format_dt(end),
                                    "interviewer": interviewer,
                                    "room": room,
                                    "overlap_minutes": int((end - start).total_seconds() // 60),
                                }
                            )

    options.sort(key=lambda item: (item["start_time"], item["interviewer"], item["room"]))
    return options


def _normalize_intervals(slots: list[tuple[str, str]]) -> list[tuple[datetime, datetime]]:
    intervals = [(_parse_dt(start), _parse_dt(end)) for start, end in slots]
    return sorted((start, end) for start, end in intervals if end > start)


def _parse_dt(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%d %H:%M")


def _format_dt(value: datetime) -> str:
    return value.strftime("%Y-%m-%d %H:%M")
