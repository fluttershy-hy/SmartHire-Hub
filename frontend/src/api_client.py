from __future__ import annotations

import logging
import time as time_module
from typing import Any

import requests

try:
    from src.config import BACKEND_BASE_URL
except ModuleNotFoundError:
    from frontend.src.config import BACKEND_BASE_URL


REQUEST_TIMEOUT = 1.5
BACKEND_RETRY_COOLDOWN = 10.0
_backend_unavailable_until = 0.0
_backend_unavailable_until_by_target: dict[tuple[str, str], float] = {}
logger = logging.getLogger(__name__)


class ApiResult(dict):
    @property
    def ok(self) -> bool:
        return bool(self.get("ok"))


class BackendAPIError(RuntimeError):
    pass


def _friendly_error() -> str:
    return "后端服务不可用，请确认服务已启动后刷新重试。"


def _write_failure_suffix(method: str) -> str:
    return "此次操作未写入数据库。" if method.upper() in {"POST", "PUT", "PATCH", "DELETE"} else ""


def _join_message(message: str, suffix: str) -> str:
    if suffix and suffix not in message:
        return f"{message}{suffix}"
    return message


def _api_error(
    message: str | None = None,
    *,
    error_type: str,
    data: Any = None,
    status_code: int | None = None,
) -> ApiResult:
    result = {
        "ok": False,
        "message": message or _friendly_error(),
        "data": data,
        "error_type": error_type,
    }
    if status_code is not None:
        result["status_code"] = status_code
    return ApiResult(result)


def _request(method: str, path: str, **kwargs: Any) -> ApiResult:
    method = method.upper()
    write_failure_suffix = _write_failure_suffix(method)
    base_url = BACKEND_BASE_URL.rstrip("/")
    cooldown_key = (base_url, path)
    if time_module.monotonic() < _backend_unavailable_until_by_target.get(cooldown_key, 0.0):
        return _api_error(_join_message(_friendly_error(), write_failure_suffix), error_type="connection_error")

    url = f"{base_url}{path}"
    headers = kwargs.pop("headers", {})
    token = kwargs.pop("token", "")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        response = requests.request(
            method,
            url,
            timeout=kwargs.pop("timeout", REQUEST_TIMEOUT),
            headers=headers,
            **kwargs,
        )
        response.raise_for_status()
        try:
            body = response.json()
        except ValueError:
            logger.warning("Backend returned non-JSON response for %s %s", method, path)
            return _api_error(_join_message("后端返回格式异常，请稍后刷新重试。", write_failure_suffix), error_type="invalid_json")
        _backend_unavailable_until_by_target.pop(cooldown_key, None)
    except requests.exceptions.Timeout:
        _backend_unavailable_until_by_target[cooldown_key] = time_module.monotonic() + BACKEND_RETRY_COOLDOWN
        logger.info("Backend request timed out for %s %s", method, path)
        return _api_error(_join_message("后端连接超时，请稍后刷新重试。", write_failure_suffix), error_type="timeout")
    except requests.exceptions.ConnectionError:
        _backend_unavailable_until_by_target[cooldown_key] = time_module.monotonic() + BACKEND_RETRY_COOLDOWN
        logger.info("Backend connection failed for %s %s", method, path)
        return _api_error(_join_message(_friendly_error(), write_failure_suffix), error_type="connection_error")
    except requests.exceptions.HTTPError as exc:
        status_code = exc.response.status_code if exc.response is not None else None
        logger.info("Backend returned HTTP error for %s %s: %s", method, path, status_code)
        if status_code == 401:
            return _api_error(
                _join_message("登录状态已失效，请重新登录后再操作。", write_failure_suffix),
                error_type="authentication_error",
                status_code=status_code,
            )
        if status_code == 403:
            return _api_error(
                _join_message("当前账号没有执行此操作的权限。", write_failure_suffix),
                error_type="authorization_error",
                status_code=status_code,
            )
        status_message = f"后端接口返回 HTTP {status_code}，请稍后刷新重试。" if status_code else _friendly_error()
        return _api_error(_join_message(status_message, write_failure_suffix), error_type="http_error", status_code=status_code)
    except requests.exceptions.RequestException as exc:
        logger.warning("Backend request failed for %s %s: %s", method, path, exc.__class__.__name__)
        return _api_error(_join_message("后端请求失败，请稍后刷新重试。", write_failure_suffix), error_type="request_error")
    except Exception as exc:
        logger.warning("Unexpected backend request error for %s %s: %s", method, path, exc.__class__.__name__)
        return _api_error(_join_message("后端请求出现异常，请稍后刷新重试。", write_failure_suffix), error_type="unknown_error")

    if not isinstance(body, dict):
        logger.warning("Backend returned non-dict JSON for %s %s", method, path)
        return _api_error(_join_message("后端返回结构异常，请稍后刷新重试。", write_failure_suffix), error_type="invalid_payload")

    code = body.get("code", response.status_code)
    message = body.get("message", "")
    data = body.get("data")
    if code in (0, 200):
        return ApiResult({"ok": True, "message": message or "操作成功", "data": data, "error_type": ""})

    return _api_error(_join_message(message or _friendly_error(), write_failure_suffix), error_type="business_error", data=data)


def _backend_request(
    method: str,
    path: str,
    json_body: dict | None = None,
    timeout: int = 10,
) -> dict:
    result = _request(method, path, json=json_body, timeout=timeout)
    if not result.ok:
        raise BackendAPIError(result.get("message", _friendly_error()))
    return {"code": 200, "message": result.get("message", "操作成功"), "data": result.get("data")}


def _unwrap_result(data: dict) -> Any:
    if "code" in data and data.get("code") not in {0, 200}:
        raise BackendAPIError(data.get("message", "后端接口返回失败"))
    return _sanitize_sensitive(data.get("data", data))


def _sanitize_sensitive(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: _sanitize_sensitive(item)
            for key, item in value.items()
            if key.lower() not in {"password", "token", "access_token", "refresh_token"}
        }
    if isinstance(value, list):
        return [_sanitize_sensitive(item) for item in value]
    return value
