from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import os
import secrets
import time

import streamlit as st
from streamlit.components.v1 import html as component_html

from src.config import ROLE_OPTIONS


LOGIN_PAGE = "pages/1_Login.py"
DEFAULT_CHAT_GREETING = "你好，我是 AI 招聘助手。我会按照当前账号权限处理你的问题。"
AUTH_COOKIE_NAME = "hr_agent_auth_v1"
AUTH_COOKIE_MAX_AGE_SECONDS = 8 * 60 * 60
_AUTH_COOKIE_SIGNING_KEY = (
    os.getenv("FRONTEND_AUTH_COOKIE_SECRET", "").encode("utf-8")
    or secrets.token_bytes(32)
)
ROLE_HOME_PAGES = {
    "employee": "pages/2_AI_Chat.py",
    "hr": "app.py",
    "manager": "app.py",
    "admin": "app.py",
}

_USER_SCOPED_SESSION_KEYS = {
    "chat_messages",
    "job_jd_uploads",
    "login_form",
    "pending_leave_result",
    "recruitment_chat_prompt",
    "selected_backend_job_id",
    "selected_job_jd_id",
    "workflow_active_view",
}
_USER_SCOPED_SESSION_PREFIXES = (
    "agent_",
    "dashboard_",
    "generated_interview_",
    "interview_",
    "last_",
    "leave_",
    "question_",
    "resume_",
    "talent_pool_",
    "workflow_",
)


def _urlsafe_b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _urlsafe_b64decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def _auth_cookie_signature(payload: str) -> str:
    digest = hmac.new(
        _AUTH_COOKIE_SIGNING_KEY,
        payload.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return _urlsafe_b64encode(digest)


def _encode_auth_cookie(token: str, user: dict) -> str:
    role = str(user.get("role") or "")
    normalized_token = str(token or "").strip()
    if not normalized_token or role not in ROLE_OPTIONS:
        raise ValueError("无法保存无效的登录状态")

    normalized_user = {
        key: user.get(key)
        for key in (
            "id",
            "backend_id",
            "employee_id",
            "name",
            "department",
            "role",
        )
    }
    payload = _urlsafe_b64encode(
        json.dumps(
            {
                "token": normalized_token,
                "user": normalized_user,
                "expiresAt": int(time.time()) + AUTH_COOKIE_MAX_AGE_SECONDS,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
    )
    return f"{payload}.{_auth_cookie_signature(payload)}"


def _decode_auth_cookie(value: str) -> tuple[str, dict] | None:
    try:
        payload, signature = str(value or "").split(".", 1)
        if not hmac.compare_digest(signature, _auth_cookie_signature(payload)):
            return None
        decoded = json.loads(_urlsafe_b64decode(payload).decode("utf-8"))
        if not isinstance(decoded, dict):
            return None
        token = str(decoded.get("token") or "").strip()
        user = decoded.get("user")
        expires_at = int(decoded.get("expiresAt") or 0)
    except (binascii.Error, TypeError, ValueError, UnicodeDecodeError, json.JSONDecodeError):
        return None

    if (
        not token
        or not isinstance(user, dict)
        or user.get("role") not in ROLE_OPTIONS
        or expires_at <= int(time.time())
    ):
        return None
    return token, user


def _browser_auth_cookie() -> str:
    try:
        cookies = st.context.cookies
        values = cookies.to_dict() if hasattr(cookies, "to_dict") else dict(cookies)
    except (AttributeError, RuntimeError, TypeError):
        return ""
    return str(values.get(AUTH_COOKIE_NAME) or "").strip()


def _cookie_secure_attribute() -> str:
    try:
        return "; Secure" if str(st.context.url).lower().startswith("https://") else ""
    except (AttributeError, RuntimeError):
        return ""


def _write_browser_cookie(cookie: str, *, reload_parent: bool = False) -> None:
    script = json.dumps(cookie, ensure_ascii=True)
    reload_script = (
        "window.setTimeout(() => window.parent.location.reload(), 80);"
        if reload_parent
        else ""
    )
    component_html(
        f"""
        <script>
        const value = {script};
        try {{
            window.parent.document.cookie = value;
        }} catch (error) {{
            document.cookie = value;
        }}
        {reload_script}
        </script>
        """,
        height=0,
        width=0,
    )


def persist_current_user_auth(
    token: str,
    user: dict,
    *,
    reload_parent: bool = False,
) -> None:
    value = _encode_auth_cookie(token, user)
    _write_browser_cookie(
        f"{AUTH_COOKIE_NAME}={value}; Path=/; Max-Age={AUTH_COOKIE_MAX_AGE_SECONDS}; "
        f"SameSite=Strict{_cookie_secure_attribute()}",
        reload_parent=reload_parent,
    )


def clear_persisted_auth(*, reload_parent: bool = False) -> None:
    _write_browser_cookie(
        f"{AUTH_COOKIE_NAME}=; Path=/; Max-Age=0; SameSite=Strict"
        f"{_cookie_secure_attribute()}",
        reload_parent=reload_parent,
    )


def _restore_auth_from_cookie() -> bool:
    cookie = _browser_auth_cookie()
    if not cookie:
        return False
    restored = _decode_auth_cookie(cookie)
    if restored is None:
        clear_persisted_auth()
        return False

    token, user = restored
    st.session_state.token = token
    st.session_state.user = user
    st.session_state.auth_mode = "real"
    st.session_state.demo_mode = False
    return True


def _clear_user_scoped_session_state() -> None:
    for key in list(st.session_state.keys()):
        key_name = str(key)
        if key_name in _USER_SCOPED_SESSION_KEYS or key_name.startswith(_USER_SCOPED_SESSION_PREFIXES):
            st.session_state.pop(key, None)


def initial_chat_messages() -> list[dict[str, str]]:
    return [{"role": "assistant", "content": DEFAULT_CHAT_GREETING}]


def init_session_state() -> None:
    if "role" not in st.session_state:
        st.session_state.role = "employee"
    if st.session_state.role not in ROLE_OPTIONS:
        st.session_state.role = "employee"
    if "user" not in st.session_state:
        st.session_state.user = {}
    if "token" not in st.session_state:
        st.session_state.token = ""
    if "demo_mode" not in st.session_state:
        st.session_state.demo_mode = False
    if "auth_mode" not in st.session_state:
        st.session_state.auth_mode = "anonymous"
    if not is_authenticated():
        _restore_auth_from_cookie()
    authenticated_role = (st.session_state.user or {}).get("role")
    if st.session_state.auth_mode == "real" and authenticated_role in ROLE_OPTIONS:
        st.session_state.role = authenticated_role
    elif st.session_state.auth_mode != "real":
        st.session_state.user = {}
    restore_role_from_query_params()
    st.session_state.role_label = ROLE_OPTIONS[st.session_state.role]
    if "api_notice" not in st.session_state:
        st.session_state.api_notice = ""
    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = initial_chat_messages()
    if "agent_pending_context" not in st.session_state:
        st.session_state.agent_pending_context = {}
        st.session_state["agent_approval"] = None
    if "agent_last_state" not in st.session_state:
        st.session_state.agent_last_state = {}


def restore_role_from_query_params() -> None:
    authenticated_role = (st.session_state.get("user") or {}).get("role")
    if st.session_state.get("auth_mode") == "real" and authenticated_role in ROLE_OPTIONS:
        st.session_state.role = authenticated_role
        st.session_state.role_label = ROLE_OPTIONS[authenticated_role]
    if "role" in st.query_params:
        del st.query_params["role"]


def set_current_user(user: dict) -> None:
    role = user.get("role", "")
    if role not in ROLE_OPTIONS:
        raise ValueError("后端返回了不受支持的用户角色")
    _clear_user_scoped_session_state()
    st.session_state.role = role
    st.session_state.role_label = ROLE_OPTIONS[role]
    st.session_state.user = {
        **user,
        "backend_id": user.get("backend_id", user.get("id")),
        "employee_id": str(user.get("employee_id", user.get("id", ""))),
    }
    if "role" in st.query_params:
        del st.query_params["role"]


def clear_current_user(*, clear_browser_auth: bool = True) -> None:
    if clear_browser_auth and _browser_auth_cookie():
        clear_persisted_auth()
    _clear_user_scoped_session_state()
    st.session_state.user = {}
    st.session_state.token = ""
    st.session_state.demo_mode = False
    st.session_state.auth_mode = "anonymous"
    st.session_state.api_notice = ""
    st.session_state.role = "employee"
    st.session_state.role_label = ROLE_OPTIONS["employee"]
    if "role" in st.query_params:
        del st.query_params["role"]


def is_authenticated() -> bool:
    user = st.session_state.get("user") or {}
    token = str(st.session_state.get("token") or "").strip()
    return (
        st.session_state.get("auth_mode") == "real"
        and bool(token)
        and user.get("role") in ROLE_OPTIONS
    )


def home_page_for_role(role: str | None = None) -> str:
    current_role = role or (st.session_state.get("user") or {}).get("role")
    return ROLE_HOME_PAGES.get(str(current_role), LOGIN_PAGE)


def require_authenticated_user(allowed_roles: set[str] | frozenset[str] | None = None) -> dict:
    if not is_authenticated():
        notice = st.session_state.get("api_notice") or "请先登录真实账号后再进入系统。"
        clear_current_user()
        st.session_state.api_notice = notice
        st.switch_page(LOGIN_PAGE)
        st.stop()

    user = st.session_state.get("user") or {}
    role = str(user.get("role"))
    if allowed_roles is not None and role not in allowed_roles:
        st.session_state.api_notice = "当前账号无权访问该页面。"
        st.switch_page(home_page_for_role(role))
        st.stop()
    return user


def logout_and_redirect() -> None:
    has_persisted_auth = bool(_browser_auth_cookie())
    clear_current_user(clear_browser_auth=not has_persisted_auth)
    if has_persisted_auth:
        clear_persisted_auth(reload_parent=True)
        st.stop()
    st.switch_page(LOGIN_PAGE)
    st.stop()


def expire_current_user(*, clear_browser_auth: bool = True) -> None:
    """Clear an invalid token while preserving an actionable message for the login page."""
    clear_current_user(clear_browser_auth=clear_browser_auth)
    for key in (
        "last_interview_schedule",
        "local_interview_rows",
        "generated_interview_questions",
        "generated_interview_signature",
    ):
        st.session_state.pop(key, None)
    st.session_state.api_notice = "登录状态已失效。请重新登录后再继续操作；刚才的操作没有写入数据库。"


def expire_and_redirect(message: str | None = None) -> None:
    has_persisted_auth = bool(_browser_auth_cookie())
    expire_current_user(clear_browser_auth=not has_persisted_auth)
    if message:
        st.session_state.api_notice = message
    if has_persisted_auth:
        clear_persisted_auth(reload_parent=True)
        st.stop()
    st.switch_page(LOGIN_PAGE)
    st.stop()


def is_authentication_error(result: dict | None) -> bool:
    if not result:
        return False
    return result.get("error_type") == "authentication_error" or result.get("status_code") == 401


def _cache_nonce_key(namespace: str) -> str:
    safe_namespace = str(namespace).strip().replace(" ", "_")
    return f"cache_nonce_{safe_namespace}"


def get_cache_nonce(namespace: str) -> int:
    key = _cache_nonce_key(namespace)
    if key not in st.session_state:
        st.session_state[key] = 0
    return int(st.session_state[key])


def bump_cache_nonce(*namespaces: str) -> None:
    for namespace in namespaces:
        key = _cache_nonce_key(namespace)
        st.session_state[key] = int(st.session_state.get(key, 0)) + 1
