from __future__ import annotations

from typing import Any

try:
    from src.api_client import ApiResult, BackendAPIError, _api_error, _backend_request, _friendly_error, _request, _sanitize_sensitive, _unwrap_result, logger, requests
except ModuleNotFoundError:
    from frontend.src.api_client import ApiResult, BackendAPIError, _api_error, _backend_request, _friendly_error, _request, _sanitize_sensitive, _unwrap_result, logger, requests

try:
    from src.normalizers import (
        display_score as _display_score,
        flatten_structured_text as _flatten_structured_text,
        match_level_from_score as _match_level_from_score,
        normalize_candidate_evaluation_detail as _normalize_candidate_evaluation_detail,
        normalize_candidate_evaluation_row as _normalize_candidate_evaluation_row,
        optional_float as _optional_float,
        screening_status_label as _screening_status_label,
        structured_text_items as _structured_text_items,
    )
except ModuleNotFoundError:
    from frontend.src.normalizers import (
        display_score as _display_score,
        flatten_structured_text as _flatten_structured_text,
        match_level_from_score as _match_level_from_score,
        normalize_candidate_evaluation_detail as _normalize_candidate_evaluation_detail,
        normalize_candidate_evaluation_row as _normalize_candidate_evaluation_row,
        optional_float as _optional_float,
        screening_status_label as _screening_status_label,
        structured_text_items as _structured_text_items,
    )


def list_candidate_evaluations(job_id: int | str, token: str = "") -> ApiResult:
    result = _request("GET", f"/api/candidate/evaluation/job/{job_id}", token=token)
    if not result.ok:
        return _candidate_evaluation_error(result, "候选人评分加载失败，请稍后刷新重试。", data=[])

    raw_rows = result.get("data")
    if raw_rows is None:
        raw_rows = []
    if not isinstance(raw_rows, list):
        return _api_error(
            "后端候选人评分格式异常，当前无法展示评分列表。",
            error_type="invalid_payload",
            data=[],
        )

    try:
        rows = [_normalize_candidate_evaluation_row(item) for item in raw_rows]
    except (TypeError, ValueError):
        return _api_error(
            "后端候选人评分格式异常，当前无法展示评分列表。",
            error_type="invalid_payload",
            data=[],
        )

    return ApiResult(
        {"ok": True, "message": result.get("message", "操作成功"), "data": rows, "dataSource": "backend"}
    )


def get_candidate_evaluation_detail(candidate_id: int | str, token: str = "") -> ApiResult:
    result = _request("GET", f"/api/candidate/evaluation/detail/{candidate_id}", token=token)
    if not result.ok:
        return _candidate_evaluation_error(result, "候选人评分详情加载失败，请稍后重试。", data=None)

    try:
        detail = _normalize_candidate_evaluation_detail(result.get("data"))
    except (TypeError, ValueError):
        return _api_error(
            "后端候选人评分详情格式异常，当前无法展示。",
            error_type="invalid_payload",
            data=None,
        )

    return ApiResult(
        {
            "ok": True,
            "message": result.get("message", "操作成功"),
            "data": detail,
            "dataSource": "backend",
        }
    )


def _candidate_evaluation_error(result: ApiResult, default_message: str, *, data: Any) -> ApiResult:
    status_code = result.get("status_code")
    if status_code == 401:
        message = "登录状态已失效，请重新登录后查看候选人评分。"
    elif status_code == 403:
        message = "当前账号无权查看候选人评分。"
    else:
        message = default_message
    return _api_error(
        message,
        error_type=result.get("error_type", "backend_error"),
        data=data,
        status_code=status_code,
    )


def deduplicate_candidate_evaluation_rows(rows: list[dict]) -> list[dict]:
    """Keep the newest persisted resume for each candidate name in selection UIs."""
    newest_by_name: dict[str, dict] = {}
    for row in rows:
        name = str(row.get("候选人") or "").strip()
        if not name:
            continue
        key = name.casefold()
        existing = newest_by_name.get(key)
        if existing is None or _candidate_row_id(row) >= _candidate_row_id(existing):
            newest_by_name[key] = row
    return list(newest_by_name.values())


def _candidate_row_id(row: dict) -> int:
    try:
        return int(row.get("候选人ID"))
    except (TypeError, ValueError):
        return -1
