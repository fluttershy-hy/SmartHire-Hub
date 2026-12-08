from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    from src.api_client import ApiResult, BackendAPIError, _api_error, _backend_request, _friendly_error, _request, _sanitize_sensitive, _unwrap_result, logger, requests
except ModuleNotFoundError:
    from frontend.src.api_client import ApiResult, BackendAPIError, _api_error, _backend_request, _friendly_error, _request, _sanitize_sensitive, _unwrap_result, logger, requests

try:
    from src.local_storage import write_json_file
    from src.normalizers import normalize_job_jd as _normalize_job_jd, normalize_text_list as _normalize_text_list
    from src.resume_api import MAX_UPLOAD_BYTES
except ModuleNotFoundError:
    from frontend.src.local_storage import write_json_file
    from frontend.src.normalizers import normalize_job_jd as _normalize_job_jd, normalize_text_list as _normalize_text_list
    from frontend.src.resume_api import MAX_UPLOAD_BYTES


PROJECT_ROOT = Path(__file__).resolve().parents[2]
JOB_JD_DATA_PATH = PROJECT_ROOT / "data" / "job_jds.json"


def _safe_file_name(file_name: str) -> str:
    name = Path(file_name).name.strip() or "uploaded_file"
    return re.sub(r"[^0-9A-Za-z一-鿿._ -]+", "_", name)


def list_job_jds() -> list[dict]:
    jobs = _load_job_jds()
    return sorted(jobs, key=lambda item: (item.get("status") != "招聘中", item.get("updated_at", "")), reverse=False)


def list_backend_jobs(token: str = "") -> ApiResult:
    """Return a structured result containing normalized database jobs."""
    result = _request("GET", "/api/recruit/list", token=token)
    if not result.ok:
        return result

    raw_jobs = result.get("data")
    if raw_jobs is None:
        raw_jobs = []
    if not isinstance(raw_jobs, list):
        return ApiResult({
            "ok": False,
            "message": "后端岗位数据格式异常，当前无法上传简历。",
            "data": None,
            "error_type": "invalid_payload",
        })

    jobs: list[dict] = []
    for item in raw_jobs:
        if not isinstance(item, dict) or item.get("id") is None or not item.get("jobTitle"):
            continue
        jobs.append({
            "id": str(item["id"]),
            "backend_id": int(item["id"]),
            "job_name": item["jobTitle"],
            "responsibilities": item.get("jobDescription") or "",
            "required_skills": _normalize_text_list(item.get("requiredSkills")),
            "bonus_items": _normalize_text_list(item.get("preferredSkills")),
            "education_requirement": "-",
            "experience_requirement": "-",
            "headcount": 1,
            "location": "-",
            "salary_range": "面议",
            "status": "招聘中",
        })
    return ApiResult({
        "ok": True,
        "message": result.get("message", "操作成功"),
        "data": jobs,
        "error_type": "",
    })


def _backend_job_payload(payload: dict) -> dict:
    """Map the JD form fields to the database-backed recruit API contract."""
    return {
        "jobTitle": str(payload.get("job_name") or payload.get("jobTitle") or "").strip(),
        "jobDescription": str(payload.get("responsibilities") or payload.get("jobDescription") or "").strip(),
        "requiredSkills": json.dumps(_normalize_text_list(payload.get("required_skills") or payload.get("requiredSkills")), ensure_ascii=False),
        "preferredSkills": json.dumps(_normalize_text_list(payload.get("bonus_items") or payload.get("preferredSkills")), ensure_ascii=False),
    }


def create_backend_job(payload: dict, token: str = "") -> ApiResult:
    if not token:
        return ApiResult({"ok": False, "message": "请先使用真实账号登录后再新增岗位 JD。", "data": None})
    return _request("POST", "/api/recruit/create", json=_backend_job_payload(payload), token=token)


def update_backend_job(job_id: int | str, payload: dict, token: str = "") -> ApiResult:
    if not token:
        return ApiResult({"ok": False, "message": "请先使用真实账号登录后再修改岗位 JD。", "data": None})
    try:
        normalized_job_id = int(job_id)
    except (TypeError, ValueError):
        return ApiResult({"ok": False, "message": "岗位 ID 无效。", "data": None})
    return _request("PUT", f"/api/recruit/{normalized_job_id}", json=_backend_job_payload(payload), token=token)


def import_backend_job_jd(file: Any, token: str = "") -> ApiResult:
    if not token:
        return ApiResult({"ok": False, "message": "请先使用真实账号登录后再上传岗位 JD。", "data": None})
    file_name = _safe_file_name(getattr(file, "name", "job-description"))
    try:
        content = file.getvalue()
    except Exception:
        return ApiResult({"ok": False, "message": "读取岗位 JD 文件失败。", "data": None})
    if not content:
        return ApiResult({"ok": False, "message": "岗位 JD 文件不能为空。", "data": None})
    if len(content) > MAX_UPLOAD_BYTES:
        return ApiResult({"ok": False, "message": "岗位 JD 文件超过 25MB 限制。", "data": None})
    return _request(
        "POST",
        "/api/recruit/import",
        token=token,
        files={"file": (file_name, content)},
        timeout=20,
    )


def get_job_jd(job_id: str) -> dict | None:
    for item in _load_job_jds():
        if item.get("id") == job_id:
            return item
    return None


def create_job_jd(payload: dict) -> dict:
    jobs = _load_job_jds()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    job = _normalize_job_jd(
        {
            **payload,
            "id": f"JD-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            "created_at": now,
            "updated_at": now,
        }
    )
    jobs.append(job)
    storage_error = _save_job_jds(jobs)
    if not storage_error.get("ok", True):
        job["storage_error"] = storage_error
    return job


def update_job_jd(job_id: str, payload: dict) -> dict:
    jobs = _load_job_jds()
    updated_job = None
    for index, item in enumerate(jobs):
        if item.get("id") == job_id:
            updated_job = _normalize_job_jd(
                {
                    **item,
                    **payload,
                    "id": job_id,
                    "created_at": item.get("created_at"),
                    "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                }
            )
            jobs[index] = updated_job
            break
    if updated_job is None:
        raise ValueError(f"未找到岗位 JD：{job_id}")
    storage_error = _save_job_jds(jobs)
    if not storage_error.get("ok", True):
        updated_job["storage_error"] = storage_error
    return updated_job


def delete_job_jd(job_id: str) -> None:
    jobs = [item for item in _load_job_jds() if item.get("id") != job_id]
    _save_job_jds(jobs)


def active_job_names() -> list[str]:
    active = [item["job_name"] for item in _load_job_jds() if item.get("status") == "招聘中"]
    return active or ["Java 后端实习生", "前端开发实习生", "AI 应用实习生", "产品助理"]


def _load_job_jds() -> list[dict]:
    if not JOB_JD_DATA_PATH.exists():
        return _default_job_jds()

    try:
        data = json.loads(JOB_JD_DATA_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return _default_job_jds()

    if not isinstance(data, list):
        return _default_job_jds()
    return [_normalize_job_jd(item) for item in data if isinstance(item, dict)]


def _save_job_jds(jobs: list[dict]) -> dict:
    normalized = [_normalize_job_jd(item) for item in jobs]
    return write_json_file(JOB_JD_DATA_PATH, normalized, "job_jd_write_failed")


def _default_job_jds() -> list[dict]:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return [
        _normalize_job_jd(
            {
                "id": "JD-AI-INTERN",
                "job_name": "AI 应用实习生",
                "responsibilities": "参与企业知识库、RAG 问答、Agent 工作流和内部自动化工具建设。",
                "required_skills": ["Python", "SQL", "LangGraph", "RAG"],
                "bonus_items": ["有大模型 API 接入经验", "做过知识库或检索增强项目"],
                "education_requirement": "本科及以上",
                "experience_requirement": "有项目或实习经历优先",
                "headcount": 2,
                "location": "上海/远程",
                "salary_range": "150-250/天",
                "status": "招聘中",
                "created_at": now,
            }
        ),
        _normalize_job_jd(
            {
                "id": "JD-JAVA-INTERN",
                "job_name": "Java 后端实习生",
                "responsibilities": "参与后端接口、业务流程、数据库表设计和系统联调。",
                "required_skills": ["Java", "Spring Boot", "MySQL", "SQL"],
                "bonus_items": ["了解 Redis", "有接口开发或权限系统经验"],
                "education_requirement": "本科及以上",
                "experience_requirement": "不限，需有后端项目经历",
                "headcount": 3,
                "location": "杭州",
                "salary_range": "120-220/天",
                "status": "招聘中",
                "created_at": now,
            }
        ),
    ]
