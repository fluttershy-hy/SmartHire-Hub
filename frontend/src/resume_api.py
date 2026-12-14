from __future__ import annotations

import re
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from pathlib import Path

try:
    from src.api_client import ApiResult, BackendAPIError, _api_error, _backend_request, _friendly_error, _request, _sanitize_sensitive, _unwrap_result, logger, requests
except ModuleNotFoundError:
    from frontend.src.api_client import ApiResult, BackendAPIError, _api_error, _backend_request, _friendly_error, _request, _sanitize_sensitive, _unwrap_result, logger, requests

ALLOWED_UPLOAD_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_CONCURRENT_RESUME_UPLOADS = 3


def _safe_file_name(file_name: str) -> str:
    name = Path(file_name).name.strip() or "uploaded_file"
    return re.sub(r"[^0-9A-Za-z一-鿿._ -]+", "_", name)


def _validate_upload_file(file_name: str, file_bytes: bytes, file_label: str = "文件") -> ApiResult | None:
    safe_name = _safe_file_name(file_name)
    suffix = Path(safe_name).suffix.lower()
    if suffix not in ALLOWED_UPLOAD_EXTENSIONS:
        return ApiResult(
            {
                "ok": False,
                "message": f"{file_label}类型不支持：{suffix or '无扩展名'}。",
                "data": None,
                "error_type": "unsupported_file_type",
            }
        )
    if not file_bytes:
        return ApiResult(
            {
                "ok": False,
                "message": f"{file_label}不能为空。",
                "data": None,
                "error_type": "empty_upload",
            }
        )
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        return ApiResult(
            {
                "ok": False,
                "message": f"{file_label}超过 {MAX_UPLOAD_BYTES // (1024 * 1024)}MB 限制。",
                "data": None,
                "error_type": "file_too_large",
            }
        )
    return None


def upload_resume(
    file_name: str,
    file_bytes: bytes,
    target_position: str,
    source_channel: str,
    receiver: str,
    token: str = "",
    job_id: int | None = None,
) -> ApiResult:
    if not token:
        return ApiResult(
            {
                "ok": False,
                "message": "请先使用真实账号登录后再上传简历。",
                "data": None,
                "error_type": "missing_authentication",
            }
        )
    try:
        normalized_job_id = int(job_id)
    except (TypeError, ValueError):
        normalized_job_id = 0
    if normalized_job_id <= 0:
        return ApiResult(
            {
                "ok": False,
                "message": "请输入有效的数据库岗位 ID。",
                "data": None,
                "error_type": "invalid_job_id",
            }
        )
    if not target_position.strip():
        return ApiResult(
            {
                "ok": False,
                "message": "请选择真实招聘岗位。",
                "data": None,
                "error_type": "missing_target_position",
            }
        )
    validation_error = _validate_upload_file(file_name, file_bytes, "简历文件")
    if validation_error is not None:
        return validation_error
    safe_name = _safe_file_name(file_name)
    return _request(
        "POST",
        "/api/resume/upload",
        token=token,
        files={"file": (safe_name, file_bytes)},
        data={
            "targetPosition": target_position.strip(),
            "jobId": str(normalized_job_id),
            "sourceChannel": source_channel,
            "receiver": receiver,
        },
        timeout=20,
    )


def upload_resume_batch(
    files: list[tuple[str, bytes]],
    target_position: str,
    source_channel: str,
    receiver: str,
    token: str = "",
    job_id: int | None = None,
    *,
    max_workers: int = MAX_CONCURRENT_RESUME_UPLOADS,
    should_stop: Callable[[ApiResult], bool] | None = None,
    on_progress: Callable[[int, int, str], None] | None = None,
    upload_func: Callable[..., ApiResult] | None = None,
) -> list[dict]:
    if not files:
        return []

    upload_call = upload_func or upload_resume
    total = len(files)
    worker_count = min(total, max(1, max_workers))
    queued_files = iter(enumerate(files))
    results: dict[int, dict] = {}
    in_flight: dict[Future, tuple[int, str]] = {}
    completed_count = 0

    def submit_next(executor: ThreadPoolExecutor) -> bool:
        try:
            index, (file_name, file_bytes) = next(queued_files)
        except StopIteration:
            return False
        future = executor.submit(
            upload_call,
            file_name,
            file_bytes,
            target_position,
            source_channel,
            receiver,
            token=token,
            job_id=job_id,
        )
        in_flight[future] = (index, file_name)
        return True

    with ThreadPoolExecutor(
        max_workers=worker_count,
        thread_name_prefix="resume-upload",
    ) as executor:
        for _ in range(worker_count):
            submit_next(executor)

        while in_flight:
            completed_futures, _ = wait(tuple(in_flight), return_when=FIRST_COMPLETED)
            stop_requested = False
            for future in completed_futures:
                index, file_name = in_flight.pop(future)
                result = future.result()
                results[index] = {"file": file_name, "result": result}
                completed_count += 1
                if on_progress is not None:
                    on_progress(completed_count, total, file_name)
                if should_stop is not None and should_stop(result):
                    stop_requested = True

            if stop_requested:
                for future in in_flight:
                    future.cancel()
                break

            for _ in completed_futures:
                submit_next(executor)

    return [results[index] for index in sorted(results)]


def reprocess_resume(candidate_id: int | str, token: str = "") -> ApiResult:
    if not token:
        return ApiResult(
            {
                "ok": False,
                "message": "请先使用真实账号登录后再重新解析简历。",
                "data": None,
                "error_type": "missing_authentication",
            }
        )
    try:
        normalized_candidate_id = int(candidate_id)
    except (TypeError, ValueError):
        normalized_candidate_id = 0
    if normalized_candidate_id <= 0:
        return ApiResult(
            {
                "ok": False,
                "message": "候选人 ID 无效，无法重新解析。",
                "data": None,
                "error_type": "invalid_candidate_id",
            }
        )
    return _request("POST", f"/api/resume/reprocess/{normalized_candidate_id}", token=token, timeout=30)


def list_resumes(token: str = "") -> ApiResult:
    result = _request("GET", "/api/resume/list", token=token)
    if result.ok:
        return result

    return ApiResult({"ok": False, "message": result.get("message", _friendly_error()), "data": []})


def get_resume_detail(resume_id: int | str, token: str = "") -> ApiResult:
    result = _request("GET", f"/api/resume/detail/{resume_id}", token=token)
    if result.ok:
        return result

    return ApiResult({"ok": False, "message": result.get("message", _friendly_error()), "data": None})


def score_resume(resume_id: int | str, target_position: str, token: str = "") -> ApiResult:
    payload = {"resumeId": resume_id, "targetPosition": target_position}
    result = _request("POST", "/api/resume/score", token=token, json=payload)
    if result.ok:
        return result

    return ApiResult(
        {
            "ok": False,
            "message": result.get("message", _friendly_error()),
            "data": None,
            "error_type": result.get("error_type", "backend_error"),
            "status_code": result.get("status_code"),
        }
    )


def match_resume(candidate_name: str, target_position: str, token: str = "") -> ApiResult:
    payload = {"candidateName": candidate_name, "targetPosition": target_position}
    result = _request("POST", "/api/resume/match", token=token, json=payload)
    if result.ok:
        return result

    return ApiResult(
        {
            "ok": False,
            "message": result.get("message", _friendly_error()),
            "data": None,
            "error_type": result.get("error_type", "backend_error"),
            "status_code": result.get("status_code"),
        }
    )


def submit_resume_task(
    file_name: str, file_bytes: bytes, target_position: str, source_channel: str,
    receiver: str, token: str = "", job_id: int | None = None,
    *, candidate_id: int | None = None, idempotency_key: str | None = None,
) -> ApiResult:
    import hashlib
    import json
    validation = _validate_upload_file(file_name, file_bytes, "简历文件")
    if validation is not None:
        return validation
    if not token:
        return ApiResult({"ok": False, "message": "请先登录后再提交简历。", "data": None})
    metadata = json.dumps([job_id, candidate_id, _safe_file_name(file_name), source_channel, receiver],
                          ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    stable_key = "upload-v1-" + hashlib.sha256(metadata + file_bytes).hexdigest()
    data = {"jobId": str(job_id or ""), "sourceChannel": source_channel, "receiver": receiver,
            "idempotencyKey": idempotency_key or stable_key}
    if candidate_id is not None:
        data["candidateId"] = str(candidate_id)
    return _request("POST", "/api/resume/tasks", token=token,
                    files={"file": (_safe_file_name(file_name), file_bytes)}, data=data, timeout=20)


def list_resume_tasks(token: str) -> ApiResult:
    return _request("GET", "/api/resume/tasks", token=token, timeout=10)


def get_resume_task(task_id: str, token: str) -> ApiResult:
    return _request("GET", f"/api/resume/tasks/{task_id}", token=token, timeout=10)


def retry_resume_task(task_id: str, token: str) -> ApiResult:
    return _request("POST", f"/api/resume/tasks/{task_id}/retry", token=token, timeout=10)


def reprocess_resume_task(candidate_id: int, source_task_id: str, token: str) -> ApiResult:
    return _request("POST", f"/api/resume/tasks/reprocess/{candidate_id}", token=token,
                    json={"idempotencyKey": f"reprocess-v1-{source_task_id}"}, timeout=10)
