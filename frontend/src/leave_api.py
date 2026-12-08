from __future__ import annotations

from datetime import date, timedelta

try:
    from src.api_client import ApiResult, BackendAPIError, _api_error, _backend_request, _friendly_error, _request, _sanitize_sensitive, _unwrap_result, logger, requests
except ModuleNotFoundError:
    from frontend.src.api_client import ApiResult, BackendAPIError, _api_error, _backend_request, _friendly_error, _request, _sanitize_sensitive, _unwrap_result, logger, requests

try:
    from src.normalizers import (
        normalize_leave as _normalize_leave,
        normalize_pending_leave_workflow as _normalize_pending_leave_workflow,
        normalize_workflow_status as _normalize_workflow_status,
    )
except ModuleNotFoundError:
    from frontend.src.normalizers import (
        normalize_leave as _normalize_leave,
        normalize_pending_leave_workflow as _normalize_pending_leave_workflow,
        normalize_workflow_status as _normalize_workflow_status,
    )


def list_backend_leaves(user_id: int | str) -> list[dict]:
    data = _backend_request("GET", f"/api/leave/list/{user_id}")
    leaves = _unwrap_result(data)
    return [_normalize_leave(item) for item in leaves or []]


def create_backend_leave(user_id: int | str, start_time: str, end_time: str, reason: str) -> dict:
    data = _backend_request(
        "POST",
        "/api/leave/create",
        json_body={
            "userId": int(user_id),
            "startTime": start_time,
            "endTime": end_time,
            "reason": reason,
        },
    )
    return _normalize_leave(_unwrap_result(data))


def list_pending_workflows(approver_id: int | str) -> list[dict]:
    data = _backend_request("GET", f"/api/workflow/pending/{approver_id}")
    pending = _unwrap_result(data)
    return [_sanitize_sensitive(item) for item in pending or []]


def approve_backend_workflow(
    workflow_id: int | str,
    approver_id: int | str,
    result: str,
    comment: str = "",
) -> dict:
    data = _backend_request(
        "POST",
        "/api/workflow/approve",
        json_body={
            "workflowId": int(workflow_id),
            "approverId": int(approver_id),
            "result": result,
            "comment": comment,
        },
    )
    return _sanitize_sensitive(_unwrap_result(data))


def create_leave_request(
    user_id: int | None,
    start_date: date,
    days: float,
    reason: str,
    token: str = "",
) -> ApiResult:
    if user_id is None:
        return _api_error(
            "请先完成真实登录后再提交请假申请。",
            error_type="missing_user_identity",
            data=[],
        )
    if int(days) != days or days <= 0:
        return _api_error(
            "请假天数目前只支持正整数天。",
            error_type="invalid_leave_days",
            data=[],
        )
    end_date = start_date + timedelta(days=int(days) - 1)
    payload = {
        "userId": user_id,
        "startTime": start_date.isoformat(),
        "endTime": end_date.isoformat(),
        "reason": reason,
    }
    result = _request("POST", "/api/leave/create", token=token, json=payload)
    if result.ok:
        return ApiResult(
            {
                "ok": True,
                "message": result.get("message", "操作成功"),
                "data": _normalize_leave(result.get("data") or payload),
                "dataSource": "backend",
            }
        )

    if result.get("error_type") == "authentication_error" or result.get("status_code") == 401:
        return ApiResult(
            {
                "ok": False,
                "message": result.get("message", "登录状态已失效，请重新登录后再提交请假申请。"),
                "data": None,
                "dataSource": "authentication_error",
                "error_type": "authentication_error",
                "status_code": result.get("status_code", 401),
            }
        )

    return ApiResult(
        {
            "ok": False,
            "message": result.get("message", _friendly_error()),
            "data": None,
            "dataSource": result.get("error_type", "backend_error"),
            "error_type": result.get("error_type", "backend_error"),
            "status_code": result.get("status_code"),
        }
    )


def list_leave_requests(user_id: int | None, token: str = "") -> ApiResult:
    if user_id is None:
        return ApiResult(
            {
                "ok": False,
                "message": "请先完成真实登录后再查看请假记录。",
                "data": [],
                "dataSource": "missing_user_identity",
                "error_type": "missing_user_identity",
            }
        )
    result = _request("GET", f"/api/leave/list/{user_id}", token=token)
    if result.ok:
        data = result.get("data") or []
        return ApiResult(
            {
                "ok": True,
                "message": result.get("message", "操作成功"),
                "data": [_normalize_leave(item) for item in data],
                "dataSource": "backend",
            }
        )

    if result.get("error_type") == "authentication_error" or result.get("status_code") == 401:
        return ApiResult(
            {
                "ok": False,
                "message": result.get("message", "登录状态已失效，请重新登录后再查看请假记录。"),
                "data": [],
                "dataSource": "authentication_error",
                "error_type": "authentication_error",
                "status_code": result.get("status_code", 401),
            }
        )

    return ApiResult(
        {
            "ok": False,
            "message": result.get("message", _friendly_error()),
            "data": [],
            "dataSource": result.get("error_type", "backend_error"),
            "error_type": result.get("error_type", "backend_error"),
            "status_code": result.get("status_code"),
        }
    )


def list_pending_leave_workflows(approver_id: int | None, token: str = "") -> ApiResult:
    if approver_id is None:
        return ApiResult(
            {
                "ok": False,
                "message": "缺少真实审批人身份，暂不能查看待审批请假申请。",
                "data": [],
                "dataSource": "missing_approver_identity",
                "error_type": "missing_approver_identity",
            }
        )
    result = _request("GET", f"/api/workflow/pending/{approver_id}", token=token)
    if result.ok:
        pending = result.get("data") or []
        leave_items = [item for item in pending if item.get("businessType") == "LEAVE"]
        return ApiResult(
            {
                "ok": True,
                "message": result.get("message", "操作成功"),
                "data": [_normalize_pending_leave_workflow(item) for item in leave_items],
                "dataSource": "backend",
            }
        )

    if result.get("error_type") == "authentication_error" or result.get("status_code") == 401:
        return ApiResult(
            {
                "ok": False,
                "message": result.get("message", "登录状态已失效，请重新登录后再查看待审批请假申请。"),
                "data": [],
                "dataSource": "authentication_error",
                "error_type": "authentication_error",
                "status_code": result.get("status_code", 401),
            }
        )

    return ApiResult(
        {
            "ok": False,
            "message": result.get("message", _friendly_error()),
            "data": [],
            "dataSource": result.get("error_type", "backend_error"),
            "error_type": result.get("error_type", "backend_error"),
            "status_code": result.get("status_code"),
        }
    )


def approve_workflow(
    workflow_id: int,
    approved: bool,
    comment: str = "",
    token: str = "",
    approver_id: int | None = None,
) -> ApiResult:
    if approver_id is None:
        return _api_error(
            "缺少真实审批人身份，暂不能更新请假状态。",
            error_type="missing_approver_identity",
            data={},
        )
    result = _request(
        "POST",
        "/api/workflow/approve",
        token=token,
        json={
            "workflowId": workflow_id,
            "approverId": approver_id,
            "result": "PASS" if approved else "REJECT",
            "comment": comment,
        },
    )
    if result.ok:
        return ApiResult(
            {
                "ok": True,
                "message": result.get("message", "操作成功"),
                "data": _normalize_workflow_status(result.get("data") or {}, approved),
                "dataSource": "backend",
            }
        )

    if result.get("error_type") == "authentication_error" or result.get("status_code") == 401:
        return ApiResult(
            {
                "ok": False,
                "message": result.get("message", "登录状态已失效，请重新登录后再更新请假状态。"),
                "data": None,
                "dataSource": "authentication_error",
                "error_type": "authentication_error",
                "status_code": result.get("status_code", 401),
            }
        )

    return ApiResult(
        {
            "ok": False,
            "message": result.get("message", _friendly_error()),
            "data": None,
            "dataSource": result.get("error_type", "backend_error"),
            "error_type": result.get("error_type", "backend_error"),
            "status_code": result.get("status_code"),
        }
    )
