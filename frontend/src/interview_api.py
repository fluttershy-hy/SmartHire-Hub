from __future__ import annotations

from datetime import date
from typing import Any

try:
    from src import agent_api
    from src.api_client import ApiResult, _friendly_error, _request
except ModuleNotFoundError:
    from frontend.src import agent_api
    from frontend.src.api_client import ApiResult, _friendly_error, _request


def generate_personalized_interview_questions(
    candidate_name: str,
    target_position: str,
    focus_areas: list[str] | None = None,
    candidate_id: int | str | None = None,
    token: str = "",
    user_id: int | str = 0,
    user_role: str = "employee",
) -> ApiResult:
    try:
        normalized_candidate_id = int(candidate_id)
    except (TypeError, ValueError):
        normalized_candidate_id = 0
    if normalized_candidate_id <= 0:
        return ApiResult(
            {
                "ok": False,
                "message": "候选人 ID 无效，无法生成面试问题。",
                "data": {"questions": []},
                "error_type": "validation_error",
            }
        )

    selected_focus = [str(item).strip() for item in (focus_areas or []) if str(item).strip()]
    focus_text = f"，重点关注：{'、'.join(selected_focus)}" if selected_focus else ""
    message = (
        f"请为候选人“{candidate_name}”（候选人 ID {normalized_candidate_id}）"
        f"应聘“{target_position}”生成面试题{focus_text}。"
    )
    reply = agent_api.ask_agent(
        message,
        user_id=user_id,
        user_role=user_role,
        token=token,
        request_func=_request,
    )
    if not reply.get("ok"):
        return ApiResult(
            {
                "ok": False,
                "message": reply.get("message") or _friendly_error(),
                "data": {"questions": []},
                "error_type": reply.get("error_type", "backend_error"),
                "status_code": reply.get("status_code"),
            }
        )

    payload = reply.get("payload") if isinstance(reply.get("payload"), dict) else {}
    payload_candidate = str(payload.get("candidateName") or "").strip()
    payload_position = str(payload.get("targetPosition") or "").strip()
    if payload_candidate and payload_candidate.casefold() != candidate_name.strip().casefold():
        return ApiResult(
            {
                "ok": False,
                "message": "后端返回的候选人与当前选择不一致，请刷新候选人数据后重试。",
                "data": {"questions": []},
                "error_type": "invalid_response",
            }
        )
    if payload_position and payload_position.casefold() != target_position.strip().casefold():
        return ApiResult(
            {
                "ok": False,
                "message": "后端返回的目标岗位与当前选择不一致，请刷新岗位数据后重试。",
                "data": {"questions": []},
                "error_type": "invalid_response",
            }
        )

    questions = _normalize_agent_questions(payload.get("questions"))
    if str(reply.get("intent") or "") != "interview_question" or not questions:
        return ApiResult(
            {
                "ok": False,
                "message": reply.get("result")
                or reply.get("summary")
                or "后端 Agent 未返回有效的面试问题，请稍后重试。",
                "data": {"questions": []},
                "error_type": "generation_error",
            }
        )

    return ApiResult(
        {
            "ok": True,
            "message": "已通过后端 Agent 生成面试问题。",
            "data": {
                "candidateName": payload_candidate or candidate_name,
                "targetPosition": payload_position or target_position,
                "questions": questions,
                "source": "backend_agent",
            },
        }
    )


def _normalize_agent_questions(value: Any) -> list[dict[str, str]]:
    if not isinstance(value, list):
        return []
    rows: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in value:
        if isinstance(item, dict):
            question = str(item.get("问题") or item.get("question") or "").strip()
        else:
            question = str(item).strip()
        if question and question not in seen:
            rows.append({"问题": question})
            seen.add(question)
    return rows[:12]


def schedule_interview(
    candidate_name: str,
    target_position: str,
    earliest_date: date,
    latest_date: date,
    duration_minutes: int,
    interviewer_id: int | str,
    room_id: int | str,
    token: str = "",
    candidate_id: int | str | None = None,
    job_id: int | str | None = None,
) -> ApiResult:
    try:
        candidate_id = int(candidate_id)
    except (TypeError, ValueError):
        return ApiResult({"ok": False, "message": "候选人 ID 无效。", "data": None})
    try:
        job_id = int(job_id)
    except (TypeError, ValueError):
        return ApiResult({"ok": False, "message": "岗位 ID 无效。", "data": None})
    try:
        duration_minutes = int(duration_minutes)
        interviewer_id = int(interviewer_id)
        room_id = int(room_id)
    except (TypeError, ValueError):
        return ApiResult({"ok": False, "message": "排期资源参数无效。", "data": None})
    if candidate_id <= 0 or job_id <= 0:
        return ApiResult({"ok": False, "message": "候选人或岗位 ID 无效。", "data": None})
    if duration_minutes <= 0 or interviewer_id <= 0 or room_id <= 0:
        return ApiResult({"ok": False, "message": "排期资源参数无效。", "data": None})
    if not isinstance(earliest_date, date) or not isinstance(latest_date, date):
        return ApiResult({"ok": False, "message": "面试日期无效。", "data": None})
    if latest_date < earliest_date:
        return ApiResult({"ok": False, "message": "最晚面试日期不能早于最早面试日期。", "data": None})

    payload = {
        "candidateId": candidate_id,
        "jobId": job_id,
        "durationMinutes": duration_minutes,
        "earliestDate": earliest_date.isoformat(),
        "latestDate": latest_date.isoformat(),
        "interviewerIds": [interviewer_id],
        "roomIds": [room_id],
    }
    result = _request("POST", "/api/interview/schedule/auto", token=token, json=payload)
    if result.ok:
        data = result.get("data") or {}
        scheduled_date = data.get("interviewDate")
        start_time = data.get("startTime")
        if not scheduled_date or not start_time:
            return ApiResult({"ok": False, "message": "后端未返回有效的面试时间。", "data": None})
        normalized = {
            **data,
            "candidateName": candidate_name,
            "targetPosition": target_position,
            "interviewTime": f"{scheduled_date} {str(start_time)[:5]}",
            "status": data.get("status", "已安排"),
        }
        return ApiResult({"ok": True, "message": result.get("message", "操作成功"), "data": normalized})

    return ApiResult(
        {
            "ok": False,
            "message": result.get("message", _friendly_error()),
            "data": None,
            "error_type": result.get("error_type", "backend_error"),
            "status_code": result.get("status_code"),
        }
    )


def list_interview_schedules(job_id: int | str, token: str = "") -> ApiResult:
    """List persisted schedules for a database job, without falling back to demo rows."""
    try:
        normalized_job_id = int(job_id)
    except (TypeError, ValueError):
        return ApiResult({"ok": False, "message": "岗位 ID 无效。", "data": []})
    result = _request("GET", f"/api/interview/schedule/job/{normalized_job_id}", token=token)
    if result.ok:
        return ApiResult({"ok": True, "message": result.get("message", "操作成功"), "data": result.get("data") or []})
    return ApiResult({"ok": False, "message": result.get("message", _friendly_error()), "data": []})

def list_interviewers(token: str = "") -> ApiResult:
    """Return the safe interviewer summaries used by the scheduling form."""
    result = _request("GET", "/api/interview/interviewers", token=token)
    if result.ok:
        return ApiResult({"ok": True, "message": result.get("message", "操作成功"), "data": result.get("data") or []})
    return ApiResult({"ok": False, "message": result.get("message", _friendly_error()), "data": []})


def create_interview_room(room_name: str, token: str = "") -> ApiResult:
    """Create a persisted interview room through the backend API."""
    if not token:
        return ApiResult(
            {
                "ok": False,
                "message": "请先使用真实账号登录后再新增会议室。",
                "data": None,
                "error_type": "missing_authentication",
            }
        )

    normalized_name = str(room_name or "").strip()
    if not normalized_name:
        return ApiResult(
            {
                "ok": False,
                "message": "请输入会议室名称。",
                "data": None,
                "error_type": "validation_error",
            }
        )
    if len(normalized_name) > 100:
        return ApiResult(
            {
                "ok": False,
                "message": "会议室名称不能超过 100 个字符。",
                "data": None,
                "error_type": "validation_error",
            }
        )

    return _request(
        "POST",
        "/api/interview/room/create",
        token=token,
        json={"roomName": normalized_name},
    )


def list_interview_rooms(token: str = "") -> ApiResult:
    """Return the interview rooms available for scheduling."""
    result = _request("GET", "/api/interview/rooms", token=token)
    if result.ok:
        return ApiResult({"ok": True, "message": result.get("message", "操作成功"), "data": result.get("data") or []})
    return ApiResult({"ok": False, "message": result.get("message", _friendly_error()), "data": []})
