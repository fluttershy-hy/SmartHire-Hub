import streamlit as st

from src.auth_api import login_user
from src.cached_api import cached_backend_health
from src.config import APP_TITLE
from src.state import (
    bump_cache_nonce,
    clear_current_user,
    get_cache_nonce,
    home_page_for_role,
    init_session_state,
    is_authenticated,
    persist_current_user_auth,
    set_current_user,
)
from src.styles import (
    accessible_field_label,
    apply_login_styles,
    login_brand_panel,
    login_field_error,
    login_notice,
    login_pending_status,
    login_service_status,
    login_support_hint,
    login_workspace_header,
)


SERVICE_LOGIN_ERROR_TYPES = {
    "connection_error",
    "http_error",
    "invalid_json",
    "invalid_payload",
    "request_error",
    "timeout",
    "unknown_error",
}


def _login_failure_notice(result: dict) -> tuple[str, bool]:
    error_type = str(result.get("error_type") or "").strip()
    if error_type in SERVICE_LOGIN_ERROR_TYPES:
        return (
            "登录服务暂时不可用。请刷新服务状态后重试；仍无法登录时，请联系系统管理员。",
            False,
        )
    if error_type == "authorization_error":
        return "当前账号暂时无法登录，请联系系统管理员核对账号状态。", True
    if error_type in {"authentication_error", "business_error"}:
        return "账号或密码不正确，请重新输入。如账号未开通，请联系系统管理员。", True
    return "登录未完成，请重试；仍无法登录时，请联系系统管理员。", True


def _login_notice_tone(message: str) -> str:
    if any(fragment in message for fragment in ("服务暂时不可用", "登录状态已失效")):
        return "warning"
    if any(
        fragment in message
        for fragment in ("账号或密码不正确", "账号暂时无法登录", "登录响应无效", "角色暂不受支持", "登录未完成")
    ):
        return "danger"
    return "info"


st.set_page_config(
    page_title=f"登录 | {APP_TITLE}",
    page_icon="🔐",
    layout="wide",
    initial_sidebar_state="collapsed",
)
init_session_state()
if is_authenticated():
    st.switch_page(home_page_for_role())
    st.stop()
apply_login_styles()
login_pending = bool(st.session_state.get("login_pending", False))

brand_col, workspace_col = st.columns([0.38, 0.62])
with brand_col:
    login_brand_panel()

with workspace_col:
    with st.container(key="login_workspace_shell"):
        login_workspace_header()

        with st.container(key="login_service_row"):
            health_cols = st.columns([0.76, 0.24])
            with health_cols[1]:
                refresh_requested = st.button(
                    "刷新",
                    icon=":material/refresh:",
                    width="content",
                    key="refresh_login_health",
                    help="刷新登录服务状态",
                    disabled=login_pending,
                )
            if refresh_requested:
                bump_cache_nonce("backend_health")
            health = cached_backend_health(get_cache_nonce("backend_health"))
            with health_cols[0]:
                login_service_status(bool(health["ok"]))

        api_notice = str(st.session_state.get("api_notice") or "").strip()
        if api_notice:
            login_notice(api_notice, _login_notice_tone(api_notice))

        if st.session_state.pop("clear_login_password", False):
            st.session_state["login_password"] = ""
        saved_field_errors = st.session_state.pop("login_field_errors", {})
        field_errors = saved_field_errors if isinstance(saved_field_errors, dict) else {}
        account_error = str(field_errors.get("account") or "").strip()
        password_error = str(field_errors.get("password") or "").strip()

        with st.form("system_login_form"):
            with st.container(key="login_account_field"):
                account = st.text_input(
                    accessible_field_label("账号", account_error),
                    key="login_account",
                    placeholder="请输入企业账号",
                    autocomplete="username",
                    icon=":material/person:",
                    disabled=login_pending,
                )
                if account_error:
                    login_field_error(account_error)
            with st.container(key="login_password_field"):
                password = st.text_input(
                    accessible_field_label("密码", password_error),
                    key="login_password",
                    placeholder="请输入密码",
                    type="password",
                    autocomplete="current-password",
                    icon=":material/lock:",
                    disabled=login_pending,
                )
                if password_error:
                    login_field_error(password_error)
            submitted = st.form_submit_button(
                "正在登录" if login_pending else "登录系统",
                icon=":material/progress_activity:" if login_pending else ":material/login:",
                type="primary",
                width="stretch",
                disabled=login_pending,
            )
            if login_pending:
                login_pending_status()
        login_support_hint()

if submitted:
    normalized_account = account.strip()
    next_field_errors = {}
    if not normalized_account:
        next_field_errors["account"] = "请输入账号。"
    if not password:
        next_field_errors["password"] = "请输入密码。"
    if next_field_errors:
        st.session_state.login_field_errors = next_field_errors
        st.session_state.api_notice = ""
        st.rerun()

    st.session_state.api_notice = ""
    st.session_state.login_pending = True
    st.rerun()

if st.session_state.get("login_pending"):
    normalized_account = str(st.session_state.get("login_account") or "").strip()
    password = str(st.session_state.get("login_password") or "")
    if not normalized_account or not password:
        st.session_state.login_pending = False
        st.session_state.login_field_errors = {
            **({"account": "请输入账号。"} if not normalized_account else {}),
            **({"password": "请输入密码。"} if not password else {}),
        }
        st.rerun()

    login_result = login_user(normalized_account, password)
    st.session_state.login_pending = False
    raw_login_data = login_result.get("data")
    login_data = raw_login_data if isinstance(raw_login_data, dict) else {}
    token = str(login_data.get("token") or "").strip()

    if not login_result.ok:
        clear_current_user()
        notice, clear_password = _login_failure_notice(login_result)
        st.session_state.api_notice = notice
        if clear_password:
            st.session_state.clear_login_password = True
        st.rerun()

    if not token:
        clear_current_user()
        st.session_state.api_notice = (
            "登录响应无效，请刷新页面后重试；仍无法登录时，请联系系统管理员。"
        )
        st.session_state.clear_login_password = True
        st.rerun()

    try:
        set_current_user(
            {
                "id": login_data.get("userId"),
                "backend_id": login_data.get("userId"),
                "employee_id": login_data.get("username", normalized_account),
                "name": login_data.get("name", login_data.get("username", normalized_account)),
                "department": login_data.get("department", "-"),
                "role": login_data.get("role"),
            }
        )
    except ValueError:
        clear_current_user()
        st.session_state.api_notice = "当前账号角色暂不受支持，请联系系统管理员。"
        st.session_state.clear_login_password = True
        st.rerun()
    else:
        st.session_state.token = token
        st.session_state.demo_mode = False
        st.session_state.auth_mode = "real"
        st.session_state.api_notice = ""
        st.session_state.clear_login_password = True
        persist_current_user_auth(
            token,
            st.session_state.user,
            reload_parent=True,
        )
        st.caption("登录成功，正在进入工作台……")
        st.stop()
