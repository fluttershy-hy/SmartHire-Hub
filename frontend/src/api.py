from __future__ import annotations

from contextlib import contextmanager
from typing import Any

try:
    from src import auth_api, candidate_api, dashboard_api, interview_api, jobs_api, leave_api, local_resume_api, resume_api, status_api
    from src.agent_api import (
        _compact_chat_history,
        _format_agent_reply,
        _json_safe_agent_state,
        _json_safe_value,
        ask_agent as _agent_ask_agent,
        send_agent_message as _agent_send_agent_message,
    )
    from src.api_client import (
        ApiResult,
        BackendAPIError,
        _api_error,
        _backend_request,
        _backend_unavailable_until,
        _backend_unavailable_until_by_target,
        _friendly_error,
        _request,
        _sanitize_sensitive,
        _unwrap_result,
        logger,
        requests,
    )
    from src.normalizers import (
        date_range_text as _date_range_text,
        display_score as _display_score,
        flatten_structured_text as _flatten_structured_text,
        match_level_from_score as _match_level_from_score,
        normalize_backend_user as _normalize_backend_user,
        normalize_candidate_evaluation_detail as _normalize_candidate_evaluation_detail,
        normalize_candidate_evaluation_row as _normalize_candidate_evaluation_row,
        normalize_job_jd as _normalize_job_jd,
        normalize_leave as _normalize_leave,
        normalize_pending_leave_workflow as _normalize_pending_leave_workflow,
        normalize_text_list as _normalize_text_list,
        normalize_workflow_status as _normalize_workflow_status,
        optional_float as _optional_float,
        screening_status_label as _screening_status_label,
        status_text as _status_text,
        structured_text_items as _structured_text_items,
    )
except ModuleNotFoundError:
    from frontend.src import auth_api, candidate_api, dashboard_api, interview_api, jobs_api, leave_api, local_resume_api, resume_api, status_api
    from frontend.src.agent_api import (
        _compact_chat_history,
        _format_agent_reply,
        _json_safe_agent_state,
        _json_safe_value,
        ask_agent as _agent_ask_agent,
        send_agent_message as _agent_send_agent_message,
    )
    from frontend.src.api_client import (
        ApiResult,
        BackendAPIError,
        _api_error,
        _backend_request,
        _backend_unavailable_until,
        _backend_unavailable_until_by_target,
        _friendly_error,
        _request,
        _sanitize_sensitive,
        _unwrap_result,
        logger,
        requests,
    )
    from frontend.src.normalizers import (
        date_range_text as _date_range_text,
        display_score as _display_score,
        flatten_structured_text as _flatten_structured_text,
        match_level_from_score as _match_level_from_score,
        normalize_backend_user as _normalize_backend_user,
        normalize_candidate_evaluation_detail as _normalize_candidate_evaluation_detail,
        normalize_candidate_evaluation_row as _normalize_candidate_evaluation_row,
        normalize_job_jd as _normalize_job_jd,
        normalize_leave as _normalize_leave,
        normalize_pending_leave_workflow as _normalize_pending_leave_workflow,
        normalize_text_list as _normalize_text_list,
        normalize_workflow_status as _normalize_workflow_status,
        optional_float as _optional_float,
        screening_status_label as _screening_status_label,
        status_text as _status_text,
        structured_text_items as _structured_text_items,
    )


ALLOWED_UPLOAD_EXTENSIONS = resume_api.ALLOWED_UPLOAD_EXTENSIONS
MAX_UPLOAD_BYTES = resume_api.MAX_UPLOAD_BYTES
JOB_JD_DATA_PATH = jobs_api.JOB_JD_DATA_PATH
PARSED_RESUME_DATA_PATH = local_resume_api.PARSED_RESUME_DATA_PATH
UPLOAD_TARGETS = local_resume_api.UPLOAD_TARGETS

_ORIGINAL_LOCAL_PARSE_CANDIDATE_RESUME = local_resume_api.parse_candidate_resume
_ORIGINAL_LOCAL_ANALYZE_UPLOADED_RESUME = local_resume_api._analyze_uploaded_resume
_ORIGINAL_LOCAL_APPEND_PARSED_RESUME = local_resume_api._append_parsed_resume


def _sync_common(module: Any) -> dict[str, Any]:
    replacements = {
        "_request": _request,
        "_backend_request": _backend_request,
        "_api_error": _api_error,
        "_friendly_error": _friendly_error,
        "_unwrap_result": _unwrap_result,
        "_sanitize_sensitive": _sanitize_sensitive,
        "logger": logger,
        "requests": requests,
    }
    previous: dict[str, Any] = {}
    for name, value in replacements.items():
        if hasattr(module, name):
            previous[name] = getattr(module, name)
            setattr(module, name, value)
    return previous


def _restore(module: Any, previous: dict[str, Any]) -> None:
    for name, value in previous.items():
        setattr(module, name, value)


@contextmanager
def _patched_module(module: Any):
    previous = _sync_common(module)
    try:
        yield module
    finally:
        _restore(module, previous)


@contextmanager
def _patched_jobs_module():
    previous = _sync_common(jobs_api)
    previous["JOB_JD_DATA_PATH"] = jobs_api.JOB_JD_DATA_PATH
    jobs_api.JOB_JD_DATA_PATH = JOB_JD_DATA_PATH
    try:
        yield jobs_api
    finally:
        jobs_api.JOB_JD_DATA_PATH = previous.pop("JOB_JD_DATA_PATH")
        _restore(jobs_api, previous)


@contextmanager
def _patched_local_resume_module():
    previous = _sync_common(local_resume_api)
    previous["PARSED_RESUME_DATA_PATH"] = local_resume_api.PARSED_RESUME_DATA_PATH
    previous["parse_candidate_resume"] = local_resume_api.parse_candidate_resume
    previous["_analyze_uploaded_resume"] = local_resume_api._analyze_uploaded_resume
    previous["_append_parsed_resume"] = local_resume_api._append_parsed_resume
    local_resume_api.PARSED_RESUME_DATA_PATH = PARSED_RESUME_DATA_PATH
    if parse_candidate_resume is not _facade_parse_candidate_resume:
        local_resume_api.parse_candidate_resume = parse_candidate_resume
    if _analyze_uploaded_resume is not _facade_analyze_uploaded_resume:
        local_resume_api._analyze_uploaded_resume = _analyze_uploaded_resume
    if _append_parsed_resume is not _facade_append_parsed_resume:
        local_resume_api._append_parsed_resume = _append_parsed_resume
    try:
        yield local_resume_api
    finally:
        local_resume_api.PARSED_RESUME_DATA_PATH = previous.pop("PARSED_RESUME_DATA_PATH")
        local_resume_api.parse_candidate_resume = previous.pop("parse_candidate_resume")
        local_resume_api._analyze_uploaded_resume = previous.pop("_analyze_uploaded_resume")
        local_resume_api._append_parsed_resume = previous.pop("_append_parsed_resume")
        _restore(local_resume_api, previous)


def backend_health() -> dict:
    with _patched_module(status_api) as module:
        return module.backend_health()


def get_integration_status() -> list[dict]:
    return status_api.get_integration_status()


def login_user(username: str, password: str) -> ApiResult:
    with _patched_module(auth_api) as module:
        return module.login_user(username, password)


def login_backend(username: str, password: str) -> dict:
    with _patched_module(auth_api) as module:
        return module.login_backend(username, password)


def get_backend_user(user_id: int | str) -> dict:
    with _patched_module(auth_api) as module:
        return module.get_backend_user(user_id)


def get_recruitment_dashboard(token: str = "") -> ApiResult:
    with _patched_module(dashboard_api) as module:
        return module.get_recruitment_dashboard(token)


def list_backend_leaves(user_id: int | str) -> list[dict]:
    with _patched_module(leave_api) as module:
        return module.list_backend_leaves(user_id)


def create_backend_leave(user_id: int | str, start_time: str, end_time: str, reason: str) -> dict:
    with _patched_module(leave_api) as module:
        return module.create_backend_leave(user_id, start_time, end_time, reason)


def list_pending_workflows(approver_id: int | str) -> list[dict]:
    with _patched_module(leave_api) as module:
        return module.list_pending_workflows(approver_id)


def approve_backend_workflow(workflow_id: int | str, approver_id: int | str, result: str, comment: str = "") -> dict:
    with _patched_module(leave_api) as module:
        return module.approve_backend_workflow(workflow_id, approver_id, result, comment)


def create_leave_request(user_id: int | None, start_date, days: float, reason: str, token: str = "") -> ApiResult:
    with _patched_module(leave_api) as module:
        return module.create_leave_request(user_id, start_date, days, reason, token)


def list_leave_requests(user_id: int | None, token: str = "") -> ApiResult:
    with _patched_module(leave_api) as module:
        return module.list_leave_requests(user_id, token)


def list_pending_leave_workflows(approver_id: int | None, token: str = "") -> ApiResult:
    with _patched_module(leave_api) as module:
        return module.list_pending_leave_workflows(approver_id, token)


def approve_workflow(workflow_id: int, approved: bool, comment: str = "", token: str = "", approver_id: int | None = None) -> ApiResult:
    with _patched_module(leave_api) as module:
        return module.approve_workflow(workflow_id, approved, comment, token, approver_id)


def list_job_jds() -> list[dict]:
    with _patched_jobs_module() as module:
        return module.list_job_jds()


def list_backend_jobs(token: str = "") -> ApiResult:
    with _patched_jobs_module() as module:
        return module.list_backend_jobs(token)


def _backend_job_payload(payload: dict) -> dict:
    return jobs_api._backend_job_payload(payload)


def create_backend_job(payload: dict, token: str = "") -> ApiResult:
    with _patched_jobs_module() as module:
        return module.create_backend_job(payload, token)


def update_backend_job(job_id: int | str, payload: dict, token: str = "") -> ApiResult:
    with _patched_jobs_module() as module:
        return module.update_backend_job(job_id, payload, token)


def import_backend_job_jd(file: Any, token: str = "") -> ApiResult:
    with _patched_jobs_module() as module:
        return module.import_backend_job_jd(file, token)


def get_job_jd(job_id: str) -> dict | None:
    with _patched_jobs_module() as module:
        return module.get_job_jd(job_id)


def create_job_jd(payload: dict) -> dict:
    with _patched_jobs_module() as module:
        return module.create_job_jd(payload)


def update_job_jd(job_id: str, payload: dict) -> dict:
    with _patched_jobs_module() as module:
        return module.update_job_jd(job_id, payload)


def delete_job_jd(job_id: str) -> None:
    with _patched_jobs_module() as module:
        module.delete_job_jd(job_id)


def active_job_names() -> list[str]:
    with _patched_jobs_module() as module:
        return module.active_job_names()


def upload_resume(file_name: str, file_bytes: bytes, target_position: str, source_channel: str, receiver: str, token: str = "", job_id: int | None = None) -> ApiResult:
    with _patched_module(resume_api) as module:
        return module.upload_resume(file_name, file_bytes, target_position, source_channel, receiver, token, job_id)


def list_resumes(token: str = "") -> ApiResult:
    with _patched_module(resume_api) as module:
        return module.list_resumes(token)


def get_resume_detail(resume_id: int | str, token: str = "") -> ApiResult:
    with _patched_module(resume_api) as module:
        return module.get_resume_detail(resume_id, token)


def score_resume(resume_id: int | str, target_position: str, token: str = "") -> ApiResult:
    with _patched_module(resume_api) as module:
        return module.score_resume(resume_id, target_position, token)


def match_resume(candidate_name: str, target_position: str, token: str = "") -> ApiResult:
    with _patched_module(resume_api) as module:
        return module.match_resume(candidate_name, target_position, token)


def upload_files(files: list[Any], upload_type: str, user_id: str = "u001", user_role: str = "employee", target_position: str = "", storage_root=None, parsed_resume_data_path=None) -> dict:
    with _patched_local_resume_module() as module:
        return module.upload_files(files, upload_type, user_id, user_role, target_position, storage_root, parsed_resume_data_path)


def _facade_parse_candidate_resume(file_name: str, content: bytes, target_position: str = "") -> dict:
    return _ORIGINAL_LOCAL_PARSE_CANDIDATE_RESUME(file_name, content, target_position)


def parse_candidate_resume(file_name: str, content: bytes, target_position: str = "") -> dict:
    return _facade_parse_candidate_resume(file_name, content, target_position)


def rank_uploaded_candidates(files: list[dict], top_n: int | None = None) -> list[dict]:
    return local_resume_api.rank_uploaded_candidates(files, top_n)


def _safe_file_name(file_name: str) -> str:
    return local_resume_api._safe_file_name(file_name)


def _facade_append_upload_metadata(metadata_path, records: list[dict]) -> list[dict]:
    return local_resume_api._append_upload_metadata(metadata_path, records)


def _append_upload_metadata(metadata_path, records: list[dict]) -> list[dict]:
    return _facade_append_upload_metadata(metadata_path, records)


def _facade_append_parsed_resume(parsed_resume: dict, data_path=None) -> dict:
    with _patched_local_resume_module() as module:
        return _ORIGINAL_LOCAL_APPEND_PARSED_RESUME(parsed_resume, data_path or module.PARSED_RESUME_DATA_PATH)


def _append_parsed_resume(parsed_resume: dict, data_path=None) -> dict:
    return _facade_append_parsed_resume(parsed_resume, data_path)


def _load_parsed_resumes(data_path=None) -> list[dict]:
    with _patched_local_resume_module() as module:
        return module._load_parsed_resumes(data_path)


def _extract_resume_text(file_name: str, content: bytes) -> dict:
    return local_resume_api._extract_resume_text(file_name, content)


def _decode_text(content: bytes) -> str:
    return local_resume_api._decode_text(content)


def _extract_pdf_text(content: bytes) -> dict:
    return local_resume_api._extract_pdf_text(content)


def _extract_docx_text(content: bytes) -> dict:
    return local_resume_api._extract_docx_text(content)


def _parse_resume_text(text: str, target_position: str) -> dict:
    return local_resume_api._parse_resume_text(text, target_position)


def _extract_resume_name(text: str) -> str:
    return local_resume_api._extract_resume_name(text)


def _extract_labeled_value(text: str, labels: list[str]) -> str:
    return local_resume_api._extract_labeled_value(text, labels)


def _extract_first_match(text: str, candidates: list[str]) -> str:
    return local_resume_api._extract_first_match(text, candidates)


def _extract_resume_skills(text: str) -> list[str]:
    return local_resume_api._extract_resume_skills(text)


def _extract_section_items(text: str, headings: list[str]) -> list[str]:
    return local_resume_api._extract_section_items(text, headings)


def _extract_contact(text: str) -> dict:
    return local_resume_api._extract_contact(text)


def _resume_to_scoring_text(parsed_resume: dict) -> str:
    return local_resume_api._resume_to_scoring_text(parsed_resume)


def _facade_analyze_uploaded_resume(parsed_resume: dict) -> dict:
    return _ORIGINAL_LOCAL_ANALYZE_UPLOADED_RESUME(parsed_resume)


def _analyze_uploaded_resume(parsed_resume: dict) -> dict:
    return _facade_analyze_uploaded_resume(parsed_resume)


def list_candidate_evaluations(job_id: int | str, token: str = "") -> ApiResult:
    with _patched_module(candidate_api) as module:
        return module.list_candidate_evaluations(job_id, token)


def get_candidate_evaluation_detail(candidate_id: int | str, token: str = "") -> ApiResult:
    with _patched_module(candidate_api) as module:
        return module.get_candidate_evaluation_detail(candidate_id, token)


def _candidate_evaluation_error(result: ApiResult, default_message: str, *, data: Any) -> ApiResult:
    with _patched_module(candidate_api) as module:
        return module._candidate_evaluation_error(result, default_message, data=data)


def deduplicate_candidate_evaluation_rows(rows: list[dict]) -> list[dict]:
    return candidate_api.deduplicate_candidate_evaluation_rows(rows)


def _candidate_row_id(row: dict) -> int:
    return candidate_api._candidate_row_id(row)


def generate_personalized_interview_questions(
    candidate_name: str,
    target_position: str,
    focus_areas: list[str] | None = None,
    candidate_id: int | str | None = None,
    token: str = "",
    user_id: int | str = 0,
    user_role: str = "employee",
) -> ApiResult:
    with _patched_module(interview_api) as module:
        return module.generate_personalized_interview_questions(
            candidate_name,
            target_position,
            focus_areas,
            candidate_id,
            token,
            user_id,
            user_role,
        )


def schedule_interview(
    candidate_name: str,
    target_position: str,
    earliest_date,
    latest_date,
    duration_minutes: int,
    interviewer_id: int | str,
    room_id: int | str,
    token: str = "",
    candidate_id: int | str | None = None,
    job_id: int | str | None = None,
) -> ApiResult:
    with _patched_module(interview_api) as module:
        return module.schedule_interview(
            candidate_name,
            target_position,
            earliest_date,
            latest_date,
            duration_minutes,
            interviewer_id,
            room_id,
            token,
            candidate_id,
            job_id,
        )


def list_interview_schedules(job_id: int | str, token: str = "") -> ApiResult:
    with _patched_module(interview_api) as module:
        return module.list_interview_schedules(job_id, token)


def list_interviewers(token: str = "") -> ApiResult:
    with _patched_module(interview_api) as module:
        return module.list_interviewers(token)


def list_interview_rooms(token: str = "") -> ApiResult:
    with _patched_module(interview_api) as module:
        return module.list_interview_rooms(token)


def send_agent_message(user_id: int, message: str, token: str = "", user_role: str = "employee", history: list[dict] | None = None, pending_context: dict | None = None) -> ApiResult:
    return _agent_send_agent_message(user_id, message, token=token, user_role=user_role, history=history, pending_context=pending_context, request_func=_request)


def ask_agent(message: str, user_id: int | str = 0, user_role: str = "employee", pending_state: dict | None = None, history: list[dict] | None = None, token: str = "") -> dict:
    return _agent_ask_agent(message, user_id=user_id, user_role=user_role, pending_state=pending_state, history=history, token=token, request_func=_request)


def answer_recruitment_question(message: str, user_id: int | str = 0, user_role: str = "hr", pending_state: dict | None = None, history: list[dict] | None = None, token: str = "") -> dict:
    return ask_agent(message, user_id=user_id, user_role=user_role, pending_state=pending_state, history=history, token=token)
