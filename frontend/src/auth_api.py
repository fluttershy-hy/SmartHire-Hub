from __future__ import annotations

try:
    from src.api_client import ApiResult, BackendAPIError, _api_error, _backend_request, _friendly_error, _request, _sanitize_sensitive, _unwrap_result, logger, requests
except ModuleNotFoundError:
    from frontend.src.api_client import ApiResult, BackendAPIError, _api_error, _backend_request, _friendly_error, _request, _sanitize_sensitive, _unwrap_result, logger, requests

try:
    from src.normalizers import normalize_backend_user as _normalize_backend_user
except ModuleNotFoundError:
    from frontend.src.normalizers import normalize_backend_user as _normalize_backend_user


def login_user(username: str, password: str) -> ApiResult:
    result = _request(
        "POST",
        "/api/user/login",
        json={"username": username, "password": password},
    )
    if result.ok:
        data = result.get("data")
        if isinstance(data, dict):
            data.setdefault("demo_mode", False)
            data.setdefault("auth_mode", "real")
        return result
    return result


def login_backend(username: str, password: str) -> dict:
    data = _backend_request(
        "POST",
        "/api/user/login",
        json_body={"username": username, "password": password},
    )
    payload = _unwrap_result(data)
    user = payload.get("user") if isinstance(payload, dict) else payload
    if not isinstance(user, dict):
        user = payload if isinstance(payload, dict) else {}
    return _normalize_backend_user(user)


def get_backend_user(user_id: int | str) -> dict:
    data = _backend_request("GET", f"/api/user/{user_id}")
    return _normalize_backend_user(_unwrap_result(data))
