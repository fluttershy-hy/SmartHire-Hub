from __future__ import annotations

import compileall
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import types
import unittest
import urllib.request
from datetime import date
from pathlib import Path
from unittest.mock import Mock, call, patch

import streamlit as st
from streamlit.testing.v1 import AppTest


REPO_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = REPO_ROOT / "frontend"
PAGE_CASES = [
    ("login", FRONTEND_DIR / "pages" / "1_Login.py"),
    ("ai_chat", FRONTEND_DIR / "pages" / "2_AI_Chat.py"),
    ("workflows", FRONTEND_DIR / "pages" / "3_Workflows.py"),
    ("file_upload", FRONTEND_DIR / "pages" / "4_File_Upload.py"),
    ("legacy_dashboard_redirect", FRONTEND_DIR / "pages" / "5_Dashboard.py"),
    ("system_status", FRONTEND_DIR / "pages" / "6_System_Status.py"),
    ("job_jd", FRONTEND_DIR / "pages" / "7_Job_JD.py"),
    ("talent_pool", FRONTEND_DIR / "pages" / "8_Talent_Pool.py"),
]


def _pythonpath() -> str:
    paths = [str(FRONTEND_DIR), str(REPO_ROOT)]
    existing = os.environ.get("PYTHONPATH")
    if existing:
        paths.append(existing)
    return os.pathsep.join(paths)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_for_http_ok(url: str, timeout: float = 30.0) -> None:
    deadline = time.time() + timeout
    last_error: Exception | None = None

    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return
        except Exception as exc:  # pragma: no cover - only used for diagnostics
            last_error = exc
        time.sleep(0.5)

    raise AssertionError(f"Streamlit did not respond with HTTP 200 at {url}: {last_error}")


class FrontendCITest(unittest.TestCase):
    def test_python_compileall_frontend(self) -> None:
        for path in [FRONTEND_DIR, FRONTEND_DIR / "pages", FRONTEND_DIR / "src"]:
            self.assertTrue(compileall.compile_dir(path, quiet=1), f"Python compile failed for {path}")

    def test_clean_html_removes_markdown_code_block_indentation(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src.styles import clean_html

        cleaned = clean_html(
            """
            <div class="dashboard-card">
                <div class="table-row">
                    <span>候选人</span>
                </div>
            </div>
            """
        )

        self.assertIn('<div class="table-row">', cleaned)
        self.assertNotIn("\n", cleaned)
        self.assertFalse(any(line.startswith("    ") for line in cleaned.splitlines()), cleaned)

    def test_recruitment_flow_marks_the_active_and_completed_steps(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import styles

        rendered: list[str] = []
        with patch.object(styles, "render_html", side_effect=rendered.append):
            styles.recruitment_flow("resume")

        markup = "".join(rendered)
        self.assertIn("岗位 JD", markup)
        self.assertIn("简历接收", markup)
        self.assertIn("评分与面试", markup)
        self.assertIn("is-complete", markup)
        self.assertIn('aria-current="step"', markup)
        self.assertIn('<ol class="recruitment-flow">', markup)
        self.assertIn('<li class="recruitment-flow-step', markup)
        with self.assertRaisesRegex(ValueError, "Unsupported recruitment flow step"):
            styles.recruitment_flow("unknown")

    def test_section_header_uses_explicit_hierarchy_and_escapes_content(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import styles

        rendered: list[str] = []
        with patch.object(styles, "render_html", side_effect=rendered.append):
            styles.section_header("<候选人列表>", "3 < 5")

        markup = "".join(rendered)
        self.assertIn('class="work-section-heading"', markup)
        self.assertIn("&lt;候选人列表&gt;", markup)
        self.assertIn("3 &lt; 5", markup)

    def test_login_helpers_render_focused_brand_workspace_and_service_states(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import styles

        rendered: list[str] = []
        with patch.object(styles, "render_html", side_effect=rendered.append):
            styles.login_brand_panel()
            styles.login_workspace_header()
            styles.login_field_error("<请输入账号>")
            styles.login_notice("<请先登录>", "info")
            styles.login_notice("账号或密码不正确", "danger")
            styles.login_support_hint()
            styles.login_pending_status()
            styles.login_service_status(True)
            styles.login_service_status(False)

        markup = "".join(rendered)
        self.assertIn("智企云枢", markup)
        self.assertIn("可检索、可筛选、可追踪的企业招聘工作台", markup)
        self.assertNotIn("完整招聘主线", markup)
        self.assertNotIn('class="login-brand-flow"', markup)
        self.assertIn('class="login-workspace-title">登录</h2>', markup)
        self.assertNotIn('class="login-mobile-brand"', markup)
        self.assertIn("&lt;请输入账号&gt;", markup)
        self.assertIn("&lt;请先登录&gt;", markup)
        self.assertIn('class="login-notice is-info"', markup)
        self.assertIn('class="login-notice is-danger"', markup)
        self.assertIn('role="alert"', markup)
        self.assertIn('role="status"', markup)
        self.assertIn("请联系系统管理员核对账号状态", markup)
        self.assertIn("正在验证账号，请稍候", markup)
        self.assertNotIn("真实业务数据 · 统一身份认证", markup)
        self.assertNotIn("login-brand-footer", markup)
        self.assertIn("is-available", markup)
        self.assertIn("is-unavailable", markup)
        self.assertIn('role="status"', markup)

    def test_button_css_does_not_force_global_secondary_buttons_to_icon_size(self) -> None:
        css_source = (FRONTEND_DIR / "src" / "styles.py").read_text(encoding="utf-8")

        self.assertFalse(
            any(
                line.strip().startswith('div[data-testid="stButton"] > button[kind="secondary"]')
                for line in css_source.splitlines()
            ),
            "Secondary button icon sizing must stay scoped to the topbar.",
        )

    def test_regular_buttons_keep_horizontal_text_layout(self) -> None:
        css_source = (FRONTEND_DIR / "src" / "styles.py").read_text(encoding="utf-8")
        match = re.search(r"\.stButton > button,\s*button\[kind=\"primary\"\]\s*\{(?P<body>[^}]*)\}", css_source)

        self.assertIsNotNone(match)
        button_block = match.group("body")
        self.assertIn("white-space: nowrap", button_block)
        self.assertIn("min-width: max-content", button_block)

    def test_streamlit_default_toolbar_controls_are_hidden(self) -> None:
        config_source = (FRONTEND_DIR / ".streamlit" / "config.toml").read_text(encoding="utf-8")
        css_source = (FRONTEND_DIR / "src" / "styles.py").read_text(encoding="utf-8")

        self.assertIn("[client]", config_source)
        self.assertIn('toolbarMode = "minimal"', config_source)
        self.assertIn('st.set_option("client.toolbarMode", "minimal")', css_source)
        self.assertIn('[data-testid="stDeployButton"]', css_source)

    def test_collapsed_sidebar_keeps_reopen_control_visible(self) -> None:
        css_source = (FRONTEND_DIR / "src" / "styles.py").read_text(encoding="utf-8")
        global_css_source = css_source.split("def apply_login_styles", 1)[0]
        hidden_selector_blocks = [
            selectors
            for selectors, declarations in re.findall(r"([^{}]+)\{([^{}]+)\}", global_css_source)
            if re.search(r"display:\s*none\s*!important", declarations)
        ]

        hidden_selectors = "\n".join(hidden_selector_blocks)
        for selector in [
            '[data-testid="stToolbar"]',
            '[data-testid="stExpandSidebarButton"]',
            '[data-testid="stSidebarCollapsedControl"]',
        ]:
            self.assertNotIn(
                selector,
                hidden_selectors,
                "The sidebar reopen control and its toolbar parent must remain visible.",
            )

    def test_global_app_uses_restrained_product_surface(self) -> None:
        config_source = (FRONTEND_DIR / ".streamlit" / "config.toml").read_text(encoding="utf-8")
        css_source = (FRONTEND_DIR / "src" / "styles.py").read_text(encoding="utf-8")

        self.assertIn('backgroundColor = "#ffffff"', config_source)
        self.assertIn("--app-bg: #f6f8fa", css_source)
        self.assertIn("background: var(--app-bg)", css_source)
        self.assertIn('[data-testid="stAppViewContainer"]', css_source)

    def test_global_design_tokens_use_compact_product_geometry(self) -> None:
        css_source = (FRONTEND_DIR / "src" / "styles.py").read_text(encoding="utf-8")

        self.assertIn("--radius-control: 8px", css_source)
        self.assertIn("--radius-panel: 8px", css_source)
        self.assertIn("--control-height: 40px", css_source)
        self.assertIn("--touch-target: 44px", css_source)
        self.assertIn("--text-body: 14px", css_source)
        self.assertIn("--text-heading: 34px", css_source)
        self.assertIn('font-family: "HarmonyOS Sans SC", "PingFang SC", "Microsoft YaHei", sans-serif', css_source)
        self.assertIn("--focus-ring:", css_source)
        self.assertIn("@media (prefers-reduced-motion: reduce)", css_source)
        self.assertNotIn("color: #ffffff", css_source)
        self.assertIn("color: var(--surface)", css_source)
        self.assertNotIn("TalentOS", css_source)

    def test_login_brand_surface_is_documented_and_tokenized(self) -> None:
        design_source = (REPO_ROOT / "DESIGN.md").read_text(encoding="utf-8")
        css_source = (FRONTEND_DIR / "src" / "styles.py").read_text(encoding="utf-8")
        login_css = css_source.split("def apply_login_styles", 1)[1].split("def _esc", 1)[0]

        self.assertIn('login-brand-surface: "#123c32"', design_source)
        self.assertIn("The Login Brand Surface Rule", design_source)
        self.assertIn("--login-brand-surface: #123c32", css_source)
        self.assertIn("background: var(--login-brand-surface)", login_css)
        self.assertNotIn("background: #123c32", login_css)

    def test_sidebar_and_upload_surfaces_use_documented_tokens(self) -> None:
        design_source = (REPO_ROOT / "DESIGN.md").read_text(encoding="utf-8")
        css_source = (FRONTEND_DIR / "src" / "styles.py").read_text(encoding="utf-8")
        uploader_rule = css_source.split('[data-testid="stFileUploaderDropzone"] {', 1)[1].split("}", 1)[0]

        self.assertIn('sidebar-surface: "#ffffff"', design_source)
        self.assertIn("--sidebar-surface: #ffffff", css_source)
        self.assertIn("background: var(--sidebar-surface)", css_source)
        self.assertNotIn("background: #ffffff", uploader_rule)
        self.assertIn("background: var(--surface)", uploader_rule)
        self.assertNotIn("#fbfcfb", css_source)

    def test_global_styles_cover_keyboard_and_narrow_screen_accessibility(self) -> None:
        css_source = (FRONTEND_DIR / "src" / "styles.py").read_text(encoding="utf-8")

        for expected_rule in (
            "input::placeholder",
            "opacity: 1",
            '[role="combobox"]:focus-visible',
            '[role="checkbox"]:focus-visible',
            '[role="switch"]:focus-visible',
            'div[data-baseweb="input"]:focus-within > div',
            '[data-testid="stFileUploaderDropzone"]:focus-within',
            '[data-testid="stChatInput"]:focus-within',
            "flex-wrap: wrap",
            "overflow-x: auto",
            "min-height: var(--touch-target)",
            "font-variant-numeric: tabular-nums",
            "@media (pointer: coarse)",
            "@media (forced-colors: active)",
        ):
            self.assertIn(expected_rule, css_source)

    def test_global_interaction_states_use_shared_tokens(self) -> None:
        css_source = (FRONTEND_DIR / "src" / "styles.py").read_text(encoding="utf-8")

        self.assertIn('.stTabs [data-baseweb="tab"]:hover', css_source)
        self.assertIn('[data-testid="stFileUploaderDropzone"]:hover', css_source)
        self.assertIn('div[data-baseweb="input"]:has(input:disabled) > div', css_source)
        self.assertIn('div[data-baseweb="textarea"]:has(textarea:disabled) > div', css_source)
        self.assertIn('div[data-baseweb="select"]:has([aria-disabled="true"]) > div', css_source)
        self.assertIn("background: var(--surface-subtle)", css_source)
        self.assertIn("border-color: var(--primary)", css_source)

    def test_global_business_columns_stack_on_narrow_screens(self) -> None:
        css_source = (FRONTEND_DIR / "src" / "styles.py").read_text(encoding="utf-8")
        narrow_screen_css = css_source.split("@media (max-width: 760px)", 1)[1].split(
            "@media (pointer: coarse)",
            1,
        )[0]

        business_row_selector = (
            '[data-testid="stHorizontalBlock"]'
            ":not(:has(.login-brand-panel))"
            ":not(:has(.login-service-status))"
        )
        self.assertIn(business_row_selector, narrow_screen_css)
        self.assertIn("flex-direction: column", narrow_screen_css)
        self.assertIn("gap: var(--space-lg) !important", narrow_screen_css)
        self.assertIn('> [data-testid="stColumn"]', narrow_screen_css)
        self.assertIn("width: 100% !important", narrow_screen_css)
        self.assertIn("flex: 1 1 auto !important", narrow_screen_css)

    def test_touch_tabs_meet_target_size_without_changing_desktop_density(self) -> None:
        css_source = (FRONTEND_DIR / "src" / "styles.py").read_text(encoding="utf-8")
        desktop_css, coarse_pointer_css = css_source.split("@media (pointer: coarse)", 1)

        self.assertIn('.stTabs [data-baseweb="tab"] {\n            height: 42px', desktop_css)
        self.assertIn('.stTabs [data-baseweb="tab"]', coarse_pointer_css)
        self.assertIn("min-height: var(--touch-target)", coarse_pointer_css)
        self.assertIn('div[data-baseweb="textarea"] > div', coarse_pointer_css)
        self.assertIn('[data-testid="stChatInput"]', coarse_pointer_css)

    def test_slider_thumb_values_keep_multi_digit_scores_on_one_line(self) -> None:
        css_source = (FRONTEND_DIR / "src" / "styles.py").read_text(encoding="utf-8")
        slider_value_rule = re.search(
            r'\[data-testid="stSlider"\]\s+\[data-testid="stSliderThumbValue"\],'
            r'\s*\[data-testid="stSlider"\]\s+\[data-testid="stSliderThumbValue"\]\s+\*\s*'
            r'\{(?P<body>[^}]+)\}',
            css_source,
            re.DOTALL,
        )

        self.assertIsNotNone(slider_value_rule)
        rule_body = slider_value_rule.group("body")
        self.assertIn("width: max-content !important", rule_body)
        self.assertIn("min-width: max-content", rule_body)
        self.assertIn("white-space: nowrap !important", rule_body)
        self.assertIn("word-break: keep-all !important", rule_body)
        self.assertIn("overflow-wrap: normal !important", rule_body)

    def test_config_uses_environment_backend_urls(self) -> None:
        with patch.dict(
            os.environ,
            {
                "FRONTEND_BACKEND_BASE_URL": "http://backend.example",
                "FRONTEND_AI_SERVICE_URL": "http://ai.example",
            },
        ):
            sys.modules.pop("src.config", None)
            if "src" in sys.modules:
                sys.modules["src"].__dict__.pop("config", None)
            sys.path.insert(0, str(FRONTEND_DIR))
            from src import config

            self.assertEqual(config.BACKEND_BASE_URL, "http://backend.example")
            self.assertEqual(config.AI_SERVICE_URL, "http://ai.example")
            self.assertEqual(config.APP_TITLE, "智企云枢")

        sys.modules.pop("src.config", None)
        if "src" in sys.modules:
            sys.modules["src"].__dict__.pop("config", None)

    def test_api_split_modules_and_compat_exports(self) -> None:
        import importlib

        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        api_client = importlib.import_module("src.api_client")
        agent_api = importlib.import_module("src.agent_api")
        api_types = importlib.import_module("src.api_types")
        business_modules = [
            importlib.import_module(f"src.{name}")
            for name in (
                "auth_api",
                "status_api",
                "dashboard_api",
                "leave_api",
                "jobs_api",
                "resume_api",
                "local_resume_api",
                "candidate_api",
                "interview_api",
            )
        ]
        cached_api = importlib.import_module("src.cached_api")
        demo_agent_adapter = importlib.import_module("src.demo_agent_adapter")
        local_storage = importlib.import_module("src.local_storage")
        normalizers = importlib.import_module("src.normalizers")

        for module in business_modules:
            self.assertIsNotNone(module)
        self.assertTrue(hasattr(api_types, "BackendJobView"))
        self.assertTrue(callable(normalizers.normalize_leave))
        self.assertTrue(callable(demo_agent_adapter.analyze_resume_match))
        self.assertIs(api.ApiResult, api_client.ApiResult)
        self.assertIs(api.BackendAPIError, api_client.BackendAPIError)
        self.assertIs(api._backend_unavailable_until_by_target, api_client._backend_unavailable_until_by_target)
        self.assertTrue(callable(api._request))
        self.assertTrue(callable(api._backend_request))
        self.assertTrue(callable(api._unwrap_result))
        self.assertTrue(callable(api.send_agent_message))
        self.assertTrue(callable(api.ask_agent))
        self.assertTrue(callable(api._format_agent_reply))
        self.assertTrue(callable(api._append_upload_metadata))
        self.assertTrue(callable(api._append_parsed_resume))
        self.assertTrue(callable(local_storage.append_jsonl_records))
        self.assertTrue(callable(local_storage.load_json_list))
        self.assertTrue(callable(agent_api.send_agent_message))
        self.assertTrue(callable(agent_api.ask_agent))
        self.assertTrue(callable(cached_api.cached_backend_jobs))
        self.assertTrue(callable(cached_api.cached_recruitment_dashboard))

    def test_api_facade_does_not_import_demo_agent_tools_directly(self) -> None:
        api_source = (FRONTEND_DIR / "src" / "api.py").read_text(encoding="utf-8")

        self.assertNotIn("backend.agent.tools", api_source)
        self.assertNotIn("AGENT_WORKFLOW_ROOT", api_source)
        self.assertNotIn("sys.path.insert", api_source)
        self.assertNotIn("def _request(", api_source)

    def test_business_api_modules_do_not_import_src_api(self) -> None:
        for path in (FRONTEND_DIR / "src").glob("*_api.py"):
            if path.name in {"api.py", "cached_api.py"}:
                continue
            source = path.read_text(encoding="utf-8")
            self.assertNotRegex(source, r"from\s+src\s+import\s+api\b|from\s+src\.api\s+import\b|import\s+src\.api\b", path.name)

    def test_cached_api_uses_token_scope_and_refresh_nonce(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import cached_api, jobs_api
        from src.api_client import ApiResult

        st.cache_data.clear()
        try:
            with patch.object(
                jobs_api,
                "list_backend_jobs",
                return_value=ApiResult({"ok": True, "message": "success", "data": []}),
            ) as list_jobs_mock:
                cached_api.cached_backend_jobs(cached_api.token_scope("token-a"), 0, _token="token-a")
                cached_api.cached_backend_jobs(cached_api.token_scope("token-a"), 0, _token="token-a")
                cached_api.cached_backend_jobs(cached_api.token_scope("token-a"), 1, _token="token-a")
                cached_api.cached_backend_jobs(cached_api.token_scope("token-b"), 0, _token="token-b")

            self.assertEqual(list_jobs_mock.call_count, 3)
        finally:
            st.cache_data.clear()

    def test_cached_talent_pool_aggregates_jobs_and_deduplicates_candidate_ids(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import cached_api, candidate_api
        from src.api_client import ApiResult

        def list_candidates(job_id, token):
            if job_id == 7:
                return ApiResult(
                    {"ok": True, "message": "success", "data": [{"候选人ID": 11}, {"候选人ID": 12}]}
                )
            return ApiResult({"ok": True, "message": "success", "data": [{"候选人ID": 11}]})

        st.cache_data.clear()
        try:
            with patch.object(
                candidate_api,
                "list_candidate_evaluations",
                side_effect=list_candidates,
            ) as list_candidates_mock:
                result = cached_api.cached_talent_pool_candidates(
                    (7, 8),
                    cached_api.token_scope("test-token"),
                    0,
                    _token="test-token",
                )

            self.assertTrue(result.ok)
            self.assertEqual([row["候选人ID"] for row in result["data"]], [11, 12])
            self.assertEqual(list_candidates_mock.call_count, 2)
            list_candidates_mock.assert_has_calls(
                [
                    call(7, token="test-token"),
                    call(8, token="test-token"),
                ],
                any_order=True,
            )
        finally:
            st.cache_data.clear()

    def test_cached_talent_pool_bounds_concurrency_and_keeps_partial_results(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from threading import Lock

        from src import cached_api, candidate_api
        from src.api_client import ApiResult

        active_count = 0
        maximum_active_count = 0
        active_lock = Lock()

        def list_candidates(job_id, token):
            nonlocal active_count, maximum_active_count
            with active_lock:
                active_count += 1
                maximum_active_count = max(maximum_active_count, active_count)
            time.sleep(0.03)
            with active_lock:
                active_count -= 1
            if job_id == 3:
                return ApiResult(
                    {
                        "ok": False,
                        "message": "岗位候选人加载失败",
                        "data": None,
                        "error_type": "backend_error",
                        "status_code": 500,
                    }
                )
            return ApiResult({"ok": True, "message": "success", "data": [{"候选人ID": job_id}]})

        st.cache_data.clear()
        try:
            with patch.object(candidate_api, "list_candidate_evaluations", side_effect=list_candidates):
                result = cached_api.cached_talent_pool_candidates(
                    (1, 2, 3, 4, 5, 6),
                    cached_api.token_scope("test-token"),
                    0,
                    _token="test-token",
                )

            self.assertTrue(result.ok)
            self.assertEqual([row["候选人ID"] for row in result["data"]], [1, 2, 4, 5, 6])
            self.assertGreaterEqual(maximum_active_count, 2)
            self.assertLessEqual(maximum_active_count, cached_api.MAX_CONCURRENT_TALENT_POOL_REQUESTS)
            self.assertEqual(result["loadedJobCount"], 5)
            self.assertEqual(result["requestedJobCount"], 6)
            self.assertEqual([item["jobId"] for item in result["partialFailures"]], [3])
        finally:
            st.cache_data.clear()

    def test_cached_talent_pool_stops_scheduling_after_authentication_failure(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import cached_api, candidate_api
        from src.api_client import ApiResult

        called_job_ids = []

        def list_candidates(job_id, token):
            called_job_ids.append(job_id)
            if job_id == 1:
                return ApiResult(
                    {
                        "ok": False,
                        "message": "登录状态已失效",
                        "data": None,
                        "error_type": "authentication_error",
                        "status_code": 401,
                    }
                )
            time.sleep(0.05)
            return ApiResult({"ok": True, "message": "success", "data": []})

        st.cache_data.clear()
        try:
            with patch.object(candidate_api, "list_candidate_evaluations", side_effect=list_candidates):
                result = cached_api.cached_talent_pool_candidates(
                    (1, 2, 3, 4, 5, 6),
                    cached_api.token_scope("expired-token"),
                    0,
                    _token="expired-token",
                )

            self.assertFalse(result.ok)
            self.assertEqual(result.get("error_type"), "authentication_error")
            self.assertIn(1, called_job_ids)
            self.assertTrue(set(called_job_ids).issubset({1, 2, 3, 4}))
            self.assertNotIn(5, called_job_ids)
        finally:
            st.cache_data.clear()

    def test_request_classifies_http_and_invalid_json_errors(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        api._backend_unavailable_until = 0.0
        api._backend_unavailable_until_by_target.clear()

        response = Mock()
        response.status_code = 503
        response.text = "Service unavailable"
        response.raise_for_status.side_effect = api.requests.exceptions.HTTPError(response=response)
        with patch.object(api.requests, "request", return_value=response):
            result = api._request("GET", "/health")
        self.assertFalse(result.ok)
        self.assertEqual(result.get("error_type"), "http_error")
        self.assertIn("503", result.get("message", ""))

        response = Mock()
        response.status_code = 401
        response.raise_for_status.side_effect = api.requests.exceptions.HTTPError(response=response)
        with patch.object(api.requests, "request", return_value=response):
            result = api._request("GET", "/health", token="expired-token")
        self.assertFalse(result.ok)
        self.assertEqual(result.get("error_type"), "authentication_error")
        self.assertEqual(result.get("status_code"), 401)
        self.assertNotIn("未写入数据库", result.get("message", ""))

        response = Mock()
        response.status_code = 401
        response.raise_for_status.side_effect = api.requests.exceptions.HTTPError(response=response)
        with patch.object(api.requests, "request", return_value=response):
            result = api._request("POST", "/api/leave/create", token="expired-token", json={})
        self.assertFalse(result.ok)
        self.assertEqual(result.get("error_type"), "authentication_error")
        self.assertIn("未写入数据库", result.get("message", ""))

        api._backend_unavailable_until = 0.0
        api._backend_unavailable_until_by_target.clear()
        response = Mock()
        response.status_code = 200
        response.raise_for_status.return_value = None
        response.json.side_effect = ValueError("bad json")
        with patch.object(api.requests, "request", return_value=response):
            result = api._request("GET", "/health")
        self.assertFalse(result.ok)
        self.assertEqual(result.get("error_type"), "invalid_json")

    def test_backend_cooldown_is_scoped_by_path(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        api._backend_unavailable_until = 0.0
        api._backend_unavailable_until_by_target.clear()

        response = Mock()
        response.status_code = 200
        response.raise_for_status.return_value = None
        response.json.return_value = {"code": 200, "message": "ok", "data": {"pong": True}}

        request_mock = Mock(side_effect=[api.requests.exceptions.Timeout(), response])
        with patch.object(api.requests, "request", request_mock):
            first = api._request("GET", "/api/a")
            second = api._request("GET", "/api/b")

        self.assertFalse(first.ok)
        self.assertEqual(first.get("error_type"), "timeout")
        self.assertTrue(second.ok)
        self.assertEqual(request_mock.call_count, 2)
        self.assertIn("/api/a", request_mock.call_args_list[0].args[1])
        self.assertIn("/api/b", request_mock.call_args_list[1].args[1])

    def test_agent_message_uses_unified_reply_shape(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        api._backend_unavailable_until = 0.0
        api._backend_unavailable_until_by_target.clear()
        with patch.object(
            api,
            "_request",
            return_value=api.ApiResult(
                {
                    "ok": True,
                    "message": "success",
                    "data": {"agent": "RecruitmentAgent", "reply": "已完成候选人筛选。"},
                }
            ),
        ) as request_mock:
            result = api.send_agent_message(1, "筛选候选人")

        self.assertTrue(result.ok)
        data = result["data"]
        self.assertEqual(data["agent"], "RecruitmentAgent")
        self.assertEqual(data["reply"], "已完成候选人筛选。")
        self.assertEqual(data["summary"], "已完成候选人筛选。")
        self.assertEqual(data["result"], "已完成候选人筛选。")
        self.assertEqual(data["steps"], [])
        self.assertEqual(data["payload"], {})
        self.assertEqual(request_mock.call_args.kwargs["timeout"], 30.0)

    def test_agent_message_failure_does_not_return_fallback_data(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        api._backend_unavailable_until = 0.0
        api._backend_unavailable_until_by_target.clear()
        with patch.object(
            api,
            "_request",
            return_value=api.ApiResult(
                {
                    "ok": False,
                    "message": "后端不可用",
                    "data": None,
                    "error_type": "connection_error",
                }
            ),
        ):
            result = api.send_agent_message(1, "安排李佳明天下午三点线上面试")

        self.assertFalse(result.ok)
        self.assertIsNone(result["data"])
        self.assertNotIn("fallback", result)

    def test_ask_agent_failure_returns_empty_business_result(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        failed = api.ApiResult({"ok": False, "message": "后端不可用", "data": None})
        with patch.object(api, "_request", return_value=failed):
            result = api.ask_agent("安排李佳明天下午三点线上面试", user_id=3)

        self.assertFalse(result["ok"])
        self.assertEqual(result["message"], "后端不可用")
        self.assertEqual(result["result"], "")
        self.assertEqual(result["payload"], {})

    def test_ai_chat_consumes_unified_agent_reply_shape(self) -> None:
        source = (FRONTEND_DIR / "pages" / "2_AI_Chat.py").read_text(encoding="utf-8")

        self.assertNotIn("src.mock_data", source)
        self.assertNotIn('data.get("fallback")', source)
        self.assertIn("st.error(error_message)", source)
        self.assertIn("RETRYABLE_AGENT_ERROR_TYPES", source)
        self.assertIn('"重新发送"', source)
        self.assertNotIn('get("intent_confidence", 0.94)', source)
        self.assertNotIn("unsafe_allow_html=True", source)
        self.assertIn("if result and result != summary", source)
        self.assertIn("history=previous_history", source)

    def test_ai_chat_submission_has_spinner_and_in_flight_guard(self) -> None:
        source = (FRONTEND_DIR / "pages" / "2_AI_Chat.py").read_text(encoding="utf-8")

        self.assertIn("agent_chat_in_flight", source)
        self.assertIn("st.chat_input(", source)
        self.assertIn("max_chars=2000", source)
        self.assertIn("disabled=st.session_state.get(\"agent_chat_in_flight\", False)", source)
        self.assertIn("with st.spinner", source)
        self.assertIn("try:", source)
        self.assertIn("finally:", source)
        self.assertIn("ensure_chat_messages", source)
        self.assertIn("pending_context_notice", source)
        self.assertIn("on_click=start_new_chat", source)
        self.assertIn('"新建对话"', source)
        self.assertIn("prompt_placeholder", source)
        self.assertNotIn('with st.form("recruitment_chat_input"', source)
        self.assertNotIn("submit_mode=", source)
        self.assertLess(source.rindex("for index, chat_message"), source.index("prompt = st.chat_input"))

    def test_frontend_readme_matches_current_brand_and_single_workbench(self) -> None:
        readme = (FRONTEND_DIR / "README.md").read_text(encoding="utf-8")

        self.assertTrue(readme.startswith("# 智企云枢前端"))
        self.assertNotIn("智企中枢", readme)
        self.assertIn("旧看板兼容入口", readme)
        self.assertIn("跳转到唯一的 `app.py` 招聘工作台", readme)
        self.assertIn("页面底部原生聊天输入框", readme)

    def test_page_icons_use_emoji_values(self) -> None:
        expected = {
            "1_Login.py": 'page_icon="🔐"',
            "2_AI_Chat.py": 'page_icon="💬"',
            "4_File_Upload.py": 'page_icon="📤"',
            "6_System_Status.py": 'page_icon="🩺"',
        }
        for file_name, expected_icon in expected.items():
            source = (FRONTEND_DIR / "pages" / file_name).read_text(encoding="utf-8")
            self.assertIn(expected_icon, source)

    def test_page_configs_keep_sidebar_expanded_consistently(self) -> None:
        for page_file in ["2_AI_Chat.py", "7_Job_JD.py"]:
            source = (FRONTEND_DIR / "pages" / page_file).read_text(encoding="utf-8")
            self.assertIn('initial_sidebar_state="expanded"', source)

    def test_login_page_requires_real_backend_authentication(self) -> None:
        source = (FRONTEND_DIR / "pages" / "1_Login.py").read_text(encoding="utf-8")

        self.assertIn("login_user", source)
        self.assertIn("apply_login_styles", source)
        self.assertIn('layout="wide"', source)
        self.assertIn("login_brand_panel()", source)
        self.assertIn("login_workspace_header()", source)
        self.assertIn("login_service_status(bool(health[\"ok\"]))", source)
        self.assertIn("st.columns([0.38, 0.62])", source)
        self.assertIn('st.container(key="login_workspace_shell")', source)
        self.assertIn('st.container(key="login_service_row")', source)
        self.assertIn('st.container(key="login_account_field")', source)
        self.assertIn('st.container(key="login_password_field")', source)
        self.assertIn('"刷新",', source)
        self.assertIn('placeholder="请输入企业账号"', source)
        self.assertIn('placeholder="请输入密码"', source)
        self.assertIn('icon=":material/person:"', source)
        self.assertIn('icon=":material/lock:"', source)
        self.assertIn("is_authenticated()", source)
        self.assertIn("st.switch_page(home_page_for_role", source)
        self.assertNotIn("sidebar_user_summary", source)
        self.assertNotIn("hero(", source)
        self.assertNotIn("可用功能", source)
        self.assertNotIn("demo123", source)
        self.assertNotIn("demo_mode = True", source)
        self.assertIn("login_notice(api_notice, _login_notice_tone(api_notice))", source)
        self.assertNotIn("notice_container = st.empty()", source)
        self.assertIn('else ":material/login:"', source)
        self.assertIn('icon=":material/progress_activity:" if login_pending', source)
        self.assertIn("disabled=login_pending", source)
        self.assertIn('"正在登录" if login_pending else "登录系统"', source)

    def test_login_styles_use_split_layout_and_mobile_stack(self) -> None:
        css_source = (FRONTEND_DIR / "src" / "styles.py").read_text(encoding="utf-8")
        login_css = css_source.split("def apply_login_styles", 1)[1].split("def _esc", 1)[0]

        self.assertIn('div[data-testid="stHorizontalBlock"]:has(.login-brand-panel)', login_css)
        self.assertIn('div[data-testid="stColumn"]:has(.login-workspace-header)', login_css)
        self.assertIn("background: var(--login-brand-surface)", login_css)
        self.assertIn("max-width: 1040px", login_css)
        self.assertIn("min-height: 540px", login_css)
        self.assertIn('[data-testid="stMainBlockContainer"]', login_css)
        self.assertIn("margin-block: auto", login_css)
        self.assertIn("margin-block: 0", login_css)
        self.assertNotIn("min-height: calc(100svh - 56px)", login_css)
        self.assertIn("justify-content: center", login_css)
        self.assertIn(".st-key-login_workspace_shell", login_css)
        self.assertIn('div[data-baseweb="input"]:focus-within > div', login_css)
        self.assertIn("box-shadow: var(--focus-ring) !important", login_css)
        self.assertIn('button[kind="primary"]', login_css)
        self.assertIn("background: var(--primary) !important", login_css)
        self.assertIn(".login-notice.is-warning", login_css)
        self.assertIn(".login-notice.is-danger", login_css)
        self.assertIn('[data-testid="stTextInput"]:has(input:disabled)', login_css)
        self.assertIn('.st-key-login_account_field:has(.login-field-error)', login_css)
        self.assertIn('.st-key-login_password_field:has(.login-field-error)', login_css)
        self.assertIn("border-color: var(--danger) !important", login_css)
        self.assertIn('button[kind="primary"]:active', login_css)
        self.assertIn('button[kind="primary"]:disabled', login_css)
        self.assertIn("overflow-wrap: anywhere", login_css)
        self.assertNotIn(".login-brand-footer", login_css)
        self.assertNotIn(".login-brand-flow", login_css)
        self.assertIn("flex-direction: column", login_css)
        self.assertIn('div[data-testid="stColumn"]:has(.login-brand-panel) {\n                order: 1;', login_css)
        self.assertIn('div[data-testid="stColumn"]:has(.login-workspace-header) {\n                order: 2;', login_css)
        self.assertIn("@media (max-width: 480px)", login_css)
        self.assertIn(
            ':has(.login-service-status):not(:has(.login-brand-panel))',
            login_css,
        )
        self.assertIn("width: fit-content", login_css)
        self.assertIn(".st-key-refresh_login_health button", login_css)
        self.assertIn("clip: rect(0, 0, 0, 0)", login_css)
        self.assertIn("width: var(--touch-target)", login_css)
        self.assertNotIn(".stButton > button p", login_css)
        self.assertNotIn(
            'div[data-testid="stHorizontalBlock"]:has(.login-service-status) {',
            login_css,
        )
        self.assertNotIn("gradient", login_css.lower())

    def test_login_api_does_not_create_demo_user_on_failure(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        failed = api.ApiResult(
            {
                "ok": False,
                "message": "用户名或密码错误",
                "data": None,
                "error_type": "business_error",
            }
        )
        with patch.object(api, "_request", return_value=failed):
            result = api.login_user("missing-user", "wrong-password")

        self.assertFalse(result.ok)
        self.assertIsNone(result.get("data"))
        self.assertNotIn("userId", result)

    def test_upload_and_interview_pages_call_backend_api_helpers(self) -> None:
        upload_source = (FRONTEND_DIR / "pages" / "4_File_Upload.py").read_text(encoding="utf-8")
        workflow_source = (FRONTEND_DIR / "pages" / "3_Workflows.py").read_text(encoding="utf-8")
        interview_source = (FRONTEND_DIR / "src" / "interview_api.py").read_text(encoding="utf-8")

        self.assertIn("upload_resume_batch", upload_source)
        self.assertIn("upload_resume_batch(", upload_source)
        self.assertIn("MAX_CONCURRENT_RESUME_UPLOADS", upload_source)
        self.assertIn("on_progress=update_upload_progress", upload_source)
        self.assertTrue("上传并解析" in upload_source or "提交到后端" in upload_source)
        self.assertNotIn("src.mock_data", upload_source)
        self.assertNotIn("本地演示", upload_source)
        self.assertIn("cached_backend_jobs", upload_source)

        self.assertIn(
            "from src.interview_api import generate_personalized_interview_questions, schedule_interview",
            workflow_source,
        )
        self.assertNotIn("src.leave_api", workflow_source)
        self.assertNotIn("question_focus", workflow_source)
        self.assertIn("schedule_interview(", workflow_source)
        self.assertIn("本次安排没有写入数据库", workflow_source)
        self.assertIn("expire_and_redirect", workflow_source)
        self.assertNotIn("src.mock_data", workflow_source)
        self.assertNotIn("INTERVIEW_ROWS", workflow_source)
        self.assertNotIn("datetime(2026, 7, 12).date()", workflow_source)
        self.assertNotIn("interview_time = st.time_input", workflow_source)
        self.assertNotIn("[\"张经理\", \"刘主管\", \"黄 HR\", \"技术负责人\"]", workflow_source)
        self.assertIn("agent_api.ask_agent", interview_source)
        self.assertNotIn("demo_agent_adapter", interview_source)
        self.assertNotIn("fallback_personalized", interview_source)

    def test_resume_upload_batch_limits_concurrency_and_preserves_file_order(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from threading import Lock

        from src.api_client import ApiResult
        from src.resume_api import upload_resume_batch

        active_count = 0
        maximum_active_count = 0
        active_lock = Lock()
        progress_updates = []

        def fake_upload(file_name, file_bytes, target_position, source_channel, receiver, **kwargs):
            nonlocal active_count, maximum_active_count
            with active_lock:
                active_count += 1
                maximum_active_count = max(maximum_active_count, active_count)
            time.sleep(0.03)
            with active_lock:
                active_count -= 1
            return ApiResult({"ok": True, "data": {"fileName": file_name}})

        files = [(f"resume-{index}.txt", f"candidate-{index}".encode()) for index in range(6)]
        results = upload_resume_batch(
            files,
            "前端开发实习生",
            "招聘网站",
            "测试 HR",
            token="real-token",
            job_id=17,
            max_workers=3,
            on_progress=lambda completed, total, file_name: progress_updates.append(
                (completed, total, file_name)
            ),
            upload_func=fake_upload,
        )

        self.assertEqual([item["file"] for item in results], [file_name for file_name, _ in files])
        self.assertGreaterEqual(maximum_active_count, 2)
        self.assertLessEqual(maximum_active_count, 3)
        self.assertEqual(len(progress_updates), len(files))
        self.assertEqual(progress_updates[-1][:2], (len(files), len(files)))

    def test_resume_upload_batch_stops_scheduling_after_authentication_failure(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src.api_client import ApiResult
        from src.resume_api import upload_resume_batch

        called_files = []

        def fake_upload(file_name, file_bytes, target_position, source_channel, receiver, **kwargs):
            called_files.append(file_name)
            if file_name == "resume-0.txt":
                return ApiResult(
                    {
                        "ok": False,
                        "message": "登录状态已失效",
                        "error_type": "authentication_error",
                        "status_code": 401,
                    }
                )
            time.sleep(0.05)
            return ApiResult({"ok": True, "data": {"fileName": file_name}})

        files = [(f"resume-{index}.txt", b"candidate") for index in range(5)]
        results = upload_resume_batch(
            files,
            "前端开发实习生",
            "招聘网站",
            "测试 HR",
            token="expired-token",
            job_id=17,
            max_workers=2,
            should_stop=lambda result: result.get("status_code") == 401,
            upload_func=fake_upload,
        )

        self.assertIn("resume-0.txt", called_files)
        self.assertTrue(set(called_files).issubset({"resume-0.txt", "resume-1.txt"}))
        self.assertNotIn("resume-2.txt", called_files)
        self.assertTrue(any(item["result"].get("status_code") == 401 for item in results))

    def test_upload_resume_uses_single_backend_pipeline(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        backend_data = {
            "candidateId": 42,
            "candidateName": "王然",
            "jobId": 17,
            "targetPosition": "AI 应用实习生",
            "status": "PARSED",
            "nextStep": "VIEW_RECOMMENDATION",
            "backendSteps": [{"step": "resume_profile_parsing", "ok": True}],
        }
        with patch.object(
            api,
            "_request",
            return_value=api.ApiResult({"ok": True, "message": "success", "data": backend_data}),
        ) as request_mock:
            result = api.upload_resume(
                "wangran_resume.txt",
                "姓名：王然\n邮箱：wangran@example.com\n电话：13800138000".encode("utf-8"),
                "AI 应用实习生",
                "招聘网站",
                "成员A",
                token="real-token",
                job_id=17,
            )

        self.assertTrue(result.ok)
        self.assertEqual(result["data"]["candidateId"], 42)
        self.assertEqual(request_mock.call_count, 1)
        self.assertEqual(request_mock.call_args.args[1], "/api/resume/upload")
        self.assertEqual(request_mock.call_args.kwargs["data"]["jobId"], "17")
        self.assertEqual(request_mock.call_args.kwargs["data"]["targetPosition"], "AI 应用实习生")
        self.assertEqual(request_mock.call_args.kwargs["files"]["file"][0], "wangran_resume.txt")

    def test_upload_page_renders_persisted_parse_and_recommendation_results(self) -> None:
        sys.path.insert(0, str(REPO_ROOT))
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import cached_api
        from src.api import ApiResult

        upload_result = ApiResult(
            {
                "ok": True,
                "message": "success",
                "data": {
                    "candidateId": 42,
                    "candidateName": "王然",
                    "jobId": 1,
                    "targetPosition": "AI 应用实习生",
                    "fileName": "wangran_resume.txt",
                    "matchScore": 91,
                    "status": "PARSED",
                    "backendSteps": [{"step": "resume_profile_parsing", "ok": True}],
                    "parsedResume": {
                        "candidateName": "王然",
                        "contact": {"phone": "13800000000", "email": "wangran@example.com"},
                        "education": [{"school": "武汉大学", "major": "人工智能", "degree": "硕士"}],
                        "skills": [{"name": "Python", "type": "programming", "evidence": "技能栏"}],
                        "projects": [],
                        "internships": [],
                        "certificates": [],
                        "awards": [],
                        "jdRelatedEvidence": ["Python"],
                    },
                    "scoreResult": {"finalScore": 91, "screeningStatus": "RECOMMENDED"},
                    "recommendationResult": {
                        "recommendationReason": "岗位技能匹配度较高。",
                        "riskNotes": ["核实项目职责。"],
                        "interviewSuggestions": ["追问项目中的技术选择。"],
                    },
                },
            }
        )
        original_page_link = type(st.sidebar).page_link
        original_top_page_link = st.page_link
        cached_jobs_patch = patch.object(
            cached_api,
            "cached_backend_jobs",
            return_value=ApiResult({"ok": True, "message": "success", "data": []}),
        )
        cached_jobs_patch.start()
        self.addCleanup(cached_jobs_patch.stop)
        try:
            type(st.sidebar).page_link = lambda self, *args, **kwargs: None
            st.page_link = lambda *args, **kwargs: None
            app = AppTest.from_file(str(FRONTEND_DIR / "pages" / "4_File_Upload.py"))
            app.session_state["user"] = {
                "id": 3,
                "backend_id": 3,
                "name": "HR",
                "employee_id": "3",
                "role": "hr",
            }
            app.session_state["auth_mode"] = "real"
            app.session_state["token"] = "test-token"
            app.session_state["last_resume_upload_results"] = [
                {"file": "wangran_resume.txt", "result": upload_result},
                {"file": "wangran_resume_copy.txt", "result": upload_result},
            ]
            app.run(timeout=30)
        finally:
            type(st.sidebar).page_link = original_page_link
            st.page_link = original_top_page_link

        self.assertEqual(len(app.exception), 0, f"Upload page raised exceptions: {app.exception}")
        rendered_markdown = "\n".join(str(element.value) for element in app.markdown)
        self.assertIn("候选人复核", rendered_markdown)
        self.assertIn("推荐理由", rendered_markdown)
        workspace_mode = next(
            element for element in app.segmented_control if element.label == "工作模式"
        )
        self.assertEqual(workspace_mode.options, ["接收简历", "处理结果"])
        self.assertEqual(workspace_mode.value, "处理结果")
        candidate_selector = next(element for element in app.selectbox if element.label == "查看候选人")
        previous_button = next(element for element in app.button if element.label == "上一个")
        next_button = next(element for element in app.button if element.label == "下一个")
        self.assertEqual(len(candidate_selector.options), 2)
        self.assertTrue(previous_button.disabled)
        self.assertFalse(next_button.disabled)
        self.assertEqual([element.label for element in app.tabs], ["基本概览", "能力与经历", "评分与建议"])
        result_table = next(element.value for element in app.dataframe if "目标岗位" in element.value.columns)
        self.assertIn("目标岗位", result_table.columns)
        self.assertIn("综合匹配评分", result_table.columns)
        self.assertNotIn("岗位ID", result_table.columns)
        self.assertEqual(result_table.iloc[0]["目标岗位"], "AI 应用实习生")
        self.assertEqual(result_table.iloc[0]["综合匹配评分"], 91.0)
        self.assertNotIn("后端执行步骤", rendered_markdown)

        next_button.click()
        app.run(timeout=30)
        self.assertEqual(len(app.exception), 0, f"Upload page raised after next navigation: {app.exception}")
        candidate_selector = next(element for element in app.selectbox if element.label == "查看候选人")
        previous_button = next(element for element in app.button if element.label == "上一个")
        next_button = next(element for element in app.button if element.label == "下一个")
        self.assertEqual(candidate_selector.value, candidate_selector.options[1])
        self.assertFalse(previous_button.disabled)
        self.assertTrue(next_button.disabled)

        previous_button.click()
        app.run(timeout=30)
        self.assertEqual(len(app.exception), 0, f"Upload page raised after previous navigation: {app.exception}")
        candidate_selector = next(element for element in app.selectbox if element.label == "查看候选人")
        self.assertEqual(candidate_selector.value, candidate_selector.options[0])

    def test_upload_page_refreshes_jobs_with_incremented_cache_nonce(self) -> None:
        sys.path.insert(0, str(REPO_ROOT))
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import cached_api
        from src.api import ApiResult

        job_result = ApiResult({
            "ok": True,
            "message": "success",
            "data": [{
                "id": "17",
                "backend_id": 17,
                "job_name": "数据工程师",
                "responsibilities": "负责数据处理链路建设",
                "required_skills": ["Python", "SQL"],
                "bonus_items": ["Airflow"],
            }],
        })
        original_page_link = type(st.sidebar).page_link
        original_top_page_link = st.page_link
        try:
            type(st.sidebar).page_link = lambda self, *args, **kwargs: None
            st.page_link = lambda *args, **kwargs: None
            with patch.object(
                cached_api,
                "cached_backend_jobs",
                side_effect=[job_result, job_result],
            ) as jobs_mock:
                app = AppTest.from_file(str(FRONTEND_DIR / "pages" / "4_File_Upload.py"))
                app.session_state["user"] = {
                    "id": 3,
                    "backend_id": 3,
                    "name": "HR",
                    "employee_id": "3",
                    "role": "hr",
                }
                app.session_state["auth_mode"] = "real"
                app.session_state["token"] = "test-token"
                app.run(timeout=30)
                next(item for item in app.button if item.label == "刷新岗位").click()
                app.run(timeout=30)
        finally:
            type(st.sidebar).page_link = original_page_link
            st.page_link = original_top_page_link

        self.assertEqual(len(app.exception), 0, f"Upload page raised exceptions: {app.exception}")
        self.assertEqual([item.args[1] for item in jobs_mock.call_args_list], [0, 1])
        self.assertEqual(len(app.file_uploader), 1)

    def test_upload_resume_rejects_missing_real_identity_without_backend_call(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        with patch.object(api, "_request") as request_mock:
            result = api.upload_resume(
                "wangran_resume.txt",
                "姓名：王然".encode("utf-8"),
                "AI 应用实习生",
                "招聘网站",
                "成员A",
                job_id=17,
            )

        self.assertFalse(result.ok)
        self.assertEqual(result["error_type"], "missing_authentication")
        request_mock.assert_not_called()

    def test_upload_resume_rejects_invalid_files_without_backend_call(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        cases = [
            ("resume.exe", b"binary", "unsupported_file_type"),
            ("resume.txt", b"", "empty_upload"),
            ("resume.pdf", b"x" * (api.MAX_UPLOAD_BYTES + 1), "file_too_large"),
        ]
        for file_name, content, error_type in cases:
            with self.subTest(error_type=error_type), patch.object(api, "_request") as request_mock:
                result = api.upload_resume(
                    file_name,
                    content,
                    "AI 应用实习生",
                    "招聘网站",
                    "成员A",
                    token="real-token",
                    job_id=17,
                )

            self.assertFalse(result.ok)
            self.assertIsNone(result["data"])
            self.assertEqual(result["error_type"], error_type)
            request_mock.assert_not_called()

    def test_upload_resume_failure_does_not_return_local_data(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        backend_failure = api.ApiResult(
            {"ok": False, "message": "简历解析失败", "data": None, "error_type": "business_error"}
        )
        with patch.object(api, "_request", return_value=backend_failure) as request_mock:
            result = api.upload_resume(
                "wangran_resume.txt",
                "姓名：王然".encode("utf-8"),
                "AI 应用实习生",
                "招聘网站",
                "成员A",
                token="real-token",
                job_id=17,
            )

        self.assertFalse(result.ok)
        self.assertIsNone(result["data"])
        self.assertEqual(request_mock.call_count, 1)

    def test_schedule_interview_uses_backend_auto_schedule_contract(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        backend_payload = {
            "id": 7,
            "candidateId": 3,
            "jobId": 1,
            "interviewerId": 1,
            "roomId": 1,
            "interviewDate": "2026-07-12",
            "startTime": "15:00",
            "endTime": "16:00",
            "durationMinutes": 60,
            "status": "SCHEDULED",
        }
        with patch.object(
            api,
            "_request",
            return_value=api.ApiResult({"ok": True, "message": "success", "data": backend_payload}),
        ) as request_mock:
            result = api.schedule_interview(
                "王然",
                "AI 应用实习生",
                date(2026, 7, 20),
                date(2026, 7, 25),
                90,
                2,
                3,
                candidate_id=3,
                job_id=1,
            )

        self.assertTrue(result.ok)
        self.assertEqual(request_mock.call_args.args[1], "/api/interview/schedule/auto")
        payload = request_mock.call_args.kwargs["json"]
        self.assertEqual(payload["candidateId"], 3)
        self.assertEqual(payload["jobId"], 1)
        self.assertEqual(payload["durationMinutes"], 90)
        self.assertEqual(payload["earliestDate"], "2026-07-20")
        self.assertEqual(payload["latestDate"], "2026-07-25")
        self.assertEqual(payload["interviewerIds"], [2])
        self.assertEqual(payload["roomIds"], [3])
        self.assertEqual(result["data"]["candidateName"], "王然")
        self.assertEqual(result["data"]["targetPosition"], "AI 应用实习生")
        self.assertEqual(result["data"]["interviewTime"], "2026-07-12 15:00")

    def test_create_interview_room_uses_backend_contract_and_validates_name(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import interview_api

        created_room = {"id": 8, "roomName": "A-301"}
        with patch.object(
            interview_api,
            "_request",
            return_value=interview_api.ApiResult(
                {"ok": True, "message": "success", "data": created_room}
            ),
        ) as request_mock:
            result = interview_api.create_interview_room("  A-301  ", token="test-token")

        self.assertTrue(result.ok)
        self.assertEqual(request_mock.call_args.args[:2], ("POST", "/api/interview/room/create"))
        self.assertEqual(request_mock.call_args.kwargs["token"], "test-token")
        self.assertEqual(request_mock.call_args.kwargs["json"], {"roomName": "A-301"})

        with patch.object(interview_api, "_request") as request_mock:
            empty_result = interview_api.create_interview_room("   ", token="test-token")
            long_result = interview_api.create_interview_room("A" * 101, token="test-token")
            anonymous_result = interview_api.create_interview_room("A-301")

        self.assertFalse(empty_result.ok)
        self.assertFalse(long_result.ok)
        self.assertFalse(anonymous_result.ok)
        request_mock.assert_not_called()

    def test_schedule_interview_preserves_uploaded_candidate_and_job_ids(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        with patch.object(
            api,
            "_request",
            return_value=api.ApiResult({"ok": True, "message": "success", "data": {}}),
        ) as request_mock:
            api.schedule_interview(
                "新上传候选人",
                "新建数据工程师",
                date(2026, 7, 20),
                date(2026, 7, 27),
                60,
                3,
                2,
                token="test-token",
                candidate_id=101,
                job_id=19,
            )

        payload = request_mock.call_args.kwargs["json"]
        self.assertEqual(payload["candidateId"], 101)
        self.assertEqual(payload["jobId"], 19)

    def test_schedule_interview_does_not_create_local_result_after_authentication_failure(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        with patch.object(
            api,
            "_request",
            return_value=api.ApiResult(
                {
                    "ok": False,
                    "message": "登录状态已失效，请重新登录后再提交。此次操作未写入数据库。",
                    "data": None,
                    "error_type": "authentication_error",
                    "status_code": 401,
                }
            ),
        ):
            result = api.schedule_interview(
                "王然", "Java 后端实习生", date(2026, 7, 20), date(2026, 7, 27),
                60, 2, 1, token="expired-token", candidate_id=1, job_id=1,
            )

        self.assertFalse(result.ok)
        self.assertIsNone(result["data"])
        self.assertEqual(result["error_type"], "authentication_error")

    def test_schedule_interview_rejects_reversed_date_range_before_request(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        with patch.object(api, "_request") as request_mock:
            result = api.schedule_interview(
                "王然",
                "Java 后端实习生",
                date(2026, 7, 27),
                date(2026, 7, 20),
                60,
                2,
                1,
                token="real-token",
                candidate_id=1,
                job_id=1,
            )

        self.assertFalse(result.ok)
        self.assertIn("最晚面试日期", result["message"])
        request_mock.assert_not_called()

    def test_leave_api_uses_backend_contracts_and_normalizes_results(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        responses = [
            api.ApiResult(
                {
                    "ok": True,
                    "message": "created",
                    "data": {
                        "id": 9,
                        "userId": 1,
                        "startTime": "2026-07-14",
                        "endTime": "2026-07-15",
                        "days": 2,
                        "reason": "家庭事务",
                        "status": "PENDING",
                    },
                }
            ),
            api.ApiResult(
                {
                    "ok": True,
                    "message": "listed",
                    "data": [
                        {
                            "id": 9,
                            "userId": 1,
                            "startTime": "2026-07-14",
                            "endTime": "2026-07-15",
                            "days": 2,
                            "reason": "家庭事务",
                            "status": "PENDING",
                        }
                    ],
                }
            ),
            api.ApiResult(
                {
                    "ok": True,
                    "message": "pending",
                    "data": [
                        {
                            "workflowId": 18,
                            "businessType": "LEAVE",
                            "businessId": 9,
                            "state": "APPROVING",
                            "currentApproverId": 2,
                            "applicantUserId": 1,
                            "startTime": "2026-07-14",
                            "endTime": "2026-07-15",
                            "days": 2,
                            "reason": "家庭事务",
                            "leaveStatus": "PENDING",
                        }
                    ],
                }
            ),
            api.ApiResult(
                {
                    "ok": True,
                    "message": "approved",
                    "data": {"id": 18, "state": "FINISHED", "businessType": "LEAVE", "businessId": 9},
                }
            ),
        ]

        with patch.object(api, "_request", side_effect=responses) as request_mock:
            created = api.create_leave_request(1, date(2026, 7, 14), 2, "家庭事务")
            listed = api.list_leave_requests(1)
            pending = api.list_pending_leave_workflows(2)
            approved = api.approve_workflow(18, True, "同意", approver_id=2)

        self.assertTrue(created.ok)
        self.assertEqual(created["data"]["leaveId"], 9)
        self.assertEqual(created["data"]["statusText"], "待审批")
        self.assertEqual(listed["data"][0]["dateRange"], "2026-07-14 至 2026-07-15")
        self.assertEqual(pending["data"][0]["workflowId"], 18)
        self.assertEqual(pending["data"][0]["statusText"], "待审批")
        self.assertEqual(approved["data"]["stateText"], "已通过")
        called_paths = [call.args[1] for call in request_mock.call_args_list]
        self.assertEqual(
            called_paths,
            [
                "/api/leave/create",
                "/api/leave/list/1",
                "/api/workflow/pending/2",
                "/api/workflow/approve",
            ],
        )
        self.assertEqual(request_mock.call_args_list[0].kwargs["json"]["endTime"], "2026-07-15")
        self.assertEqual(request_mock.call_args_list[3].kwargs["json"]["result"], "PASS")

    def test_leave_api_has_no_runtime_mock_or_pending_fallback(self) -> None:
        leave_source = (FRONTEND_DIR / "src" / "leave_api.py").read_text(encoding="utf-8")
        facade_source = (FRONTEND_DIR / "src" / "api.py").read_text(encoding="utf-8")

        self.assertNotIn("mock_data", leave_source)
        self.assertNotIn("LEAVE_REQUESTS", leave_source)
        self.assertNotIn("_fallback_pending_leave_workflows", leave_source)
        self.assertNotIn("_fallback_pending_leave_workflows", facade_source)

    def test_leave_api_rejects_missing_real_user_identity_without_backend_call(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        with patch.object(api, "_request") as request_mock:
            result = api.create_leave_request(None, date(2026, 7, 14), 1, "家庭事务")

        self.assertFalse(result.ok)
        self.assertEqual(result["error_type"], "missing_user_identity")
        self.assertIn("真实登录", result["message"])
        request_mock.assert_not_called()

    def test_leave_write_apis_preserve_authentication_errors(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        auth_error = api.ApiResult(
            {
                "ok": False,
                "message": "登录状态已失效，请重新登录后再提交。此次操作未写入数据库。",
                "data": None,
                "error_type": "authentication_error",
                "status_code": 401,
            }
        )
        with patch.object(api, "_request", return_value=auth_error):
            created = api.create_leave_request(1, date(2026, 7, 14), 1, "家庭事务")
            approved = api.approve_workflow(18, True, "同意", approver_id=2)
            listed = api.list_leave_requests(1)
            pending = api.list_pending_leave_workflows(2)

        for result in [created, approved, listed, pending]:
            self.assertFalse(result.ok)
            self.assertEqual(result["error_type"], "authentication_error")
            self.assertEqual(result["status_code"], 401)

    def test_leave_api_rejects_missing_approver_identity_without_backend_call(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        with patch.object(api, "_request") as request_mock:
            pending = api.list_pending_leave_workflows(None)
            implicit_approver = api.approve_workflow(18, True, "同意")
            approved = api.approve_workflow(18, True, "同意", approver_id=None)

        self.assertFalse(pending.ok)
        self.assertEqual(pending["error_type"], "missing_approver_identity")
        self.assertFalse(implicit_approver.ok)
        self.assertEqual(implicit_approver["error_type"], "missing_approver_identity")
        self.assertFalse(approved.ok)
        self.assertEqual(approved["error_type"], "missing_approver_identity")
        request_mock.assert_not_called()

    def test_leave_api_rejects_fractional_days_without_backend_call(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        with patch.object(api, "_request") as request_mock:
            result = api.create_leave_request(1, date(2026, 7, 14), 0.5, "半天事假")

        self.assertFalse(result.ok)
        self.assertEqual(result["error_type"], "invalid_leave_days")
        self.assertIn("整数天", result["message"])
        request_mock.assert_not_called()

    def test_list_pending_workflows_keeps_legacy_list_return_shape(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        with patch.object(
            api,
            "_backend_request",
            return_value={
                "code": 200,
                "message": "success",
                "data": [{"workflowId": 18, "businessType": "LEAVE", "state": "APPROVING"}],
            },
        ):
            result = api.list_pending_workflows(2)

        self.assertIsInstance(result, list)
        self.assertEqual(result[0]["workflowId"], 18)

    def test_workflows_page_does_not_expose_leave_integration(self) -> None:
        source = (FRONTEND_DIR / "pages" / "3_Workflows.py").read_text(encoding="utf-8")

        for removed_text in (
            "src.leave_api",
            "请假联调",
            "提交请假申请",
            "请假记录",
            "create_leave_request",
            "list_leave_requests",
            "list_pending_leave_workflows",
            "approve_workflow",
        ):
            self.assertNotIn(removed_text, source)

    def test_candidate_evaluation_api_uses_backend_contract_without_local_fallback(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        backend_rows = [
            {
                "candidateId": 42,
                "candidateName": "王然",
                "jobId": 1,
                "jobTitle": "AI 应用实习生",
                "finalScore": 91,
                "screeningStatus": "RECOMMENDED",
                "skillScore": 30,
                "projectScore": 25,
                "experienceScore": 18,
                "educationScore": 15,
                "recommendationSummary": "建议优先面试",
            },
            {
                "candidateId": 43,
                "candidateName": "李明",
                "jobId": 1,
                "jobTitle": "AI 应用实习生",
                "finalScore": None,
                "screeningStatus": "未评分",
                "skillScore": None,
                "projectScore": None,
                "experienceScore": None,
                "educationScore": None,
                "recommendationSummary": "暂无推荐理由",
            },
        ]
        with patch.object(
            api,
            "_request",
            return_value=api.ApiResult({"ok": True, "message": "success", "data": backend_rows}),
        ) as request_mock:
            result = api.list_candidate_evaluations(1, token="real-token")

        self.assertTrue(result.ok)
        self.assertEqual(request_mock.call_args.args[1], "/api/candidate/evaluation/job/1")
        self.assertEqual(request_mock.call_args.kwargs["token"], "real-token")
        row = result["data"][0]
        self.assertEqual(row["候选人"], "王然")
        self.assertEqual(row["综合评分"], 91)
        self.assertEqual(row["推荐结论"], "建议面试")
        self.assertEqual(row["推荐摘要"], "建议优先面试")
        unscored_row = result["data"][1]
        self.assertIsNone(unscored_row["综合评分"])
        self.assertEqual(unscored_row["匹配等级"], "未评分")
        self.assertEqual(unscored_row["推荐结论"], "未评分")

        with patch.object(
            api,
            "_request",
            return_value=api.ApiResult({"ok": False, "message": "后端不可用", "data": None}),
        ):
            failure = api.list_candidate_evaluations(1, token="real-token")

        self.assertFalse(failure.ok)
        self.assertEqual(failure["data"], [])
        self.assertNotIn("dataSource", failure)
        self.assertNotIn("本地", failure["message"])

    def test_candidate_evaluation_detail_uses_backend_contract_without_local_fallback(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        backend_detail = {
            "candidate": {
                "id": 42,
                "name": "王然",
                "phone": "13800000000",
                "email": "wangran@example.com",
            },
            "job": {
                "id": 1,
                "jobTitle": "AI 应用实习生",
                "requiredSkills": '["Python", "RAG"]',
                "preferredSkills": '["LangChain"]',
            },
            "resumeProfile": {
                "skillsJson": '["Python", "RAG"]',
                "educationJson": '[{"school": "武汉大学", "degree": "本科"}]',
                "projectsJson": '[{"name": "企业知识库", "role": "后端开发"}]',
                "internshipsJson": "[]",
            },
            "resumeScore": {
                "finalScore": 91,
                "screeningStatus": "RECOMMENDED",
                "skillScore": 30,
                "projectScore": 25,
                "experienceScore": 18,
                "educationScore": 15,
            },
            "recommendation": {
                "recommendationReason": "建议优先面试",
                "riskNotesJson": '["需要核实项目职责"]',
            },
        }
        with patch.object(
            api,
            "_request",
            return_value=api.ApiResult({"ok": True, "message": "success", "data": backend_detail}),
        ) as request_mock:
            result = api.get_candidate_evaluation_detail(42, token="real-token")

        self.assertTrue(result.ok)
        self.assertEqual(request_mock.call_args.args[1], "/api/candidate/evaluation/detail/42")
        self.assertEqual(result["data"]["candidateName"], "王然")
        self.assertEqual(result["data"]["jobRequiredSkills"], ["Python", "RAG"])
        self.assertEqual(result["data"]["jobPreferredSkills"], ["LangChain"])
        self.assertEqual(result["data"]["skills"], ["Python", "RAG"])
        self.assertEqual(result["data"]["education"], ["武汉大学 / 本科"])
        self.assertEqual(result["data"]["risks"], ["需要核实项目职责"])

        with patch.object(
            api,
            "_request",
            return_value=api.ApiResult({"ok": False, "message": "后端不可用", "data": None}),
        ):
            failure = api.get_candidate_evaluation_detail(42, token="real-token")

        self.assertFalse(failure.ok)
        self.assertIsNone(failure["data"])
        self.assertNotIn("dataSource", failure)
        self.assertNotIn("本地", failure["message"])

    def test_interview_questions_facade_uses_backend_agent_without_recursion(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        backend_reply = {
            "agent": "RecruitmentAgent",
            "intent": "interview_question",
            "status": "SUCCESS",
            "reply": "已为候选人王然生成面试题。",
            "summary": "面试题已生成。",
            "payload": {
                "candidateName": "王然",
                "targetPosition": "AI 应用实习生",
                "questions": ["请说明最相关项目中的个人职责。"],
            },
            "toolCalls": [],
            "toolResults": [],
        }
        with patch.object(
            api,
            "_request",
            return_value=api.ApiResult({"ok": True, "message": "success", "data": backend_reply}),
        ) as request_mock:
            result = api.generate_personalized_interview_questions(
                "王然",
                "AI 应用实习生",
                ["项目职责"],
                candidate_id=42,
                token="real-token",
                user_id=3,
                user_role="hr",
            )

        self.assertTrue(result.ok)
        self.assertTrue(result["data"]["questions"])
        request_mock.assert_called_once()
        self.assertEqual(request_mock.call_args.args[1], "/api/agent/chat")
        self.assertIn("王然", request_mock.call_args.kwargs["json"]["message"])

    def test_candidate_evaluation_dropdown_keeps_only_newest_resume_per_name(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        rows = [
            {"候选人ID": 4, "候选人": "殷嘉忆", "综合评分": 70},
            {"候选人ID": 10, "候选人": "殷嘉忆", "综合评分": 88},
            {"候选人ID": 1, "候选人": "候选人A", "综合评分": 80},
        ]

        deduplicated = api.deduplicate_candidate_evaluation_rows(rows)

        self.assertEqual(len(deduplicated), 2)
        latest = next(row for row in deduplicated if row["候选人"] == "殷嘉忆")
        self.assertEqual(latest["候选人ID"], 10)

    def test_backend_job_jd_api_uses_database_create_update_and_import_contracts(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        created_job = {
            "id": 18,
            "jobTitle": "数据工程师",
            "jobDescription": "维护数据处理链路",
            "requiredSkills": '["Python", "SQL"]',
            "preferredSkills": '["Airflow"]',
        }
        with patch.object(
            api,
            "_request",
            return_value=api.ApiResult({"ok": True, "message": "success", "data": created_job}),
        ) as request_mock:
            result = api.create_backend_job(
                {"job_name": "数据工程师", "responsibilities": "维护数据处理链路", "required_skills": "Python、SQL"},
                token="test-token",
            )

        self.assertTrue(result.ok)
        self.assertEqual(request_mock.call_args.args[:2], ("POST", "/api/recruit/create"))
        self.assertEqual(request_mock.call_args.kwargs["json"]["requiredSkills"], '["Python", "SQL"]')

        with patch.object(
            api,
            "_request",
            return_value=api.ApiResult({"ok": True, "message": "success", "data": created_job}),
        ) as request_mock:
            result = api.update_backend_job(18, {"job_name": "数据工程师", "responsibilities": "更新后的 JD"}, token="test-token")

        self.assertTrue(result.ok)
        self.assertEqual(request_mock.call_args.args[:2], ("PUT", "/api/recruit/18"))

        class FakeUpload:
            name = "data-engineer.txt"

            def getvalue(self) -> bytes:
                return b"job description"

        with patch.object(
            api,
            "_request",
            return_value=api.ApiResult({"ok": True, "message": "success", "data": created_job}),
        ) as request_mock:
            result = api.import_backend_job_jd(FakeUpload(), token="test-token")

        self.assertTrue(result.ok)
        self.assertEqual(request_mock.call_args.args[:2], ("POST", "/api/recruit/import"))
        self.assertEqual(request_mock.call_args.kwargs["files"]["file"][0], "data-engineer.txt")

    def test_job_jd_and_scoring_pages_use_database_jobs(self) -> None:
        job_jd_source = (FRONTEND_DIR / "pages" / "7_Job_JD.py").read_text(encoding="utf-8")
        workflow_source = (FRONTEND_DIR / "pages" / "3_Workflows.py").read_text(encoding="utf-8")

        self.assertIn("create_backend_job", job_jd_source)
        self.assertIn("update_backend_job", job_jd_source)
        self.assertIn("import_backend_job_jd", job_jd_source)
        self.assertNotIn("create_job_jd(", job_jd_source)
        self.assertIn("cached_backend_jobs", workflow_source)
        self.assertIn("selected_job[\"backend_id\"]", workflow_source)
        self.assertNotIn("list_candidate_evaluations(1", workflow_source)

    def test_workflows_page_queries_selected_database_job_candidates(self) -> None:
        workflow_source = (FRONTEND_DIR / "pages" / "3_Workflows.py").read_text(encoding="utf-8")
        self.assertNotIn("_safe_int", workflow_source)

        sys.path.insert(0, str(REPO_ROOT))
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api, candidate_api, interview_api, jobs_api

        st.cache_data.clear()
        jobs = [{
            "id": "19",
            "backend_id": 19,
            "job_name": "新建数据工程师",
            "responsibilities": "维护数据链路",
            "required_skills": ["Python", "SQL"],
            "bonus_items": [],
        }]
        evaluations = api.ApiResult({
            "ok": True,
            "message": "success",
            "data": [{
                "候选人ID": 101,
                "候选人": "新岗位候选人",
                "目标岗位": "新建数据工程师",
                "综合评分": 90,
                "匹配等级": "高匹配",
                "推荐结论": "建议面试",
                "推荐摘要": "已匹配岗位技能。",
            }],
            "dataSource": "backend",
        })
        original_page_link = type(st.sidebar).page_link
        original_top_page_link = st.page_link
        try:
            type(st.sidebar).page_link = lambda self, *args, **kwargs: None
            st.page_link = lambda *args, **kwargs: None
            with patch.object(
                jobs_api,
                "list_backend_jobs",
                return_value=api.ApiResult({"ok": True, "message": "success", "data": jobs}),
            ), patch.object(
                candidate_api, "list_candidate_evaluations", return_value=evaluations
            ), patch.object(
                interview_api,
                "list_interview_rooms",
                return_value=api.ApiResult({"ok": True, "message": "success", "data": []}),
            ), patch.object(
                interview_api,
                "list_interview_schedules",
                return_value=api.ApiResult({"ok": True, "message": "success", "data": []}),
            ) as evaluation_mock:
                app = AppTest.from_file(str(FRONTEND_DIR / "pages" / "3_Workflows.py"))
                app.session_state["user"] = {
                    "id": 3,
                    "backend_id": 3,
                    "name": "HR",
                    "employee_id": "3",
                    "role": "hr",
                }
                app.session_state["token"] = "test-token"
                app.session_state["auth_mode"] = "real"
                app.session_state["workflow_active_view"] = "面试安排"
                app.run(timeout=30)
        finally:
            type(st.sidebar).page_link = original_page_link
            st.page_link = original_top_page_link
            st.cache_data.clear()

        self.assertEqual(len(app.exception), 0, f"Workflows page raised exceptions: {app.exception}")
        self.assertIn("面试官用户 ID", [item.label for item in app.number_input])
        self.assertNotIn("会议室 ID", [item.label for item in app.number_input])
        self.assertIn("会议室名称", [item.label for item in app.text_input])
        self.assertTrue(next(item for item in app.button if item.label == "新增会议室").disabled)
        self.assertTrue(next(item for item in app.button if item.label == "确认安排面试").disabled)
        self.assertTrue(any("暂无可用会议室" in item.value for item in app.warning))
        evaluation_mock.assert_called_once_with(19, token="test-token")

    def test_workflows_successful_schedule_refreshes_persisted_rows_and_notice(self) -> None:
        sys.path.insert(0, str(REPO_ROOT))
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api, cached_api, interview_api

        jobs = api.ApiResult({
            "ok": True,
            "message": "success",
            "data": [{
                "id": "19",
                "backend_id": 19,
                "job_name": "数据工程师",
                "responsibilities": "维护数据链路",
                "required_skills": ["Python", "SQL"],
                "bonus_items": [],
            }],
        })
        evaluations = api.ApiResult({
            "ok": True,
            "message": "success",
            "data": [{
                "候选人ID": 101,
                "岗位ID": 19,
                "候选人": "候选人甲",
                "目标岗位": "数据工程师",
                "综合评分": 90,
                "匹配等级": "高匹配",
                "推荐结论": "建议面试",
            }],
        })
        interviewers = api.ApiResult({
            "ok": True,
            "message": "success",
            "data": [{"id": 3, "name": "技术面试官", "department": "研发部"}],
        })
        rooms = api.ApiResult({
            "ok": True,
            "message": "success",
            "data": [{"id": 2, "roomName": "A101"}],
        })
        empty_schedules = api.ApiResult({"ok": True, "message": "success", "data": []})
        persisted_schedules = api.ApiResult({
            "ok": True,
            "message": "success",
            "data": [{
                "candidateId": 101,
                "interviewDate": date.today().isoformat(),
                "startTime": "10:00:00",
                "interviewerId": 3,
                "status": "已安排",
            }],
        })
        scheduled = api.ApiResult({
            "ok": True,
            "message": "success",
            "data": {
                "interviewTime": f"{date.today().isoformat()} 10:00",
                "interviewerId": 3,
                "roomId": 2,
            },
        })
        original_page_link = type(st.sidebar).page_link
        original_top_page_link = st.page_link
        try:
            type(st.sidebar).page_link = lambda self, *args, **kwargs: None
            st.page_link = lambda *args, **kwargs: None
            with patch.object(cached_api, "cached_backend_jobs", return_value=jobs), patch.object(
                cached_api,
                "cached_candidate_evaluations",
                return_value=evaluations,
            ), patch.object(
                cached_api,
                "cached_interviewers",
                return_value=interviewers,
            ), patch.object(
                cached_api,
                "cached_interview_rooms",
                return_value=rooms,
            ), patch.object(
                cached_api,
                "cached_interview_schedules",
                side_effect=[empty_schedules, persisted_schedules],
            ) as schedules_mock, patch.object(
                interview_api,
                "schedule_interview",
                return_value=scheduled,
            ) as schedule_mock:
                app = AppTest.from_file(str(FRONTEND_DIR / "pages" / "3_Workflows.py"))
                app.session_state["user"] = {
                    "id": 3,
                    "backend_id": 3,
                    "name": "HR",
                    "employee_id": "3",
                    "role": "hr",
                }
                app.session_state["token"] = "test-token"
                app.session_state["auth_mode"] = "real"
                app.session_state["workflow_active_view"] = "面试安排"
                app.run(timeout=30)
                next(item for item in app.button if item.label == "确认安排面试").click()
                app.run(timeout=30)
        finally:
            type(st.sidebar).page_link = original_page_link
            st.page_link = original_top_page_link

        self.assertEqual(len(app.exception), 0, f"Workflows page raised exceptions: {app.exception}")
        schedule_mock.assert_called_once()
        self.assertEqual(schedules_mock.call_count, 2)
        self.assertEqual(app.session_state["last_interview_schedule"]["candidate"], "候选人甲")
        self.assertTrue(any("面试已安排在" in item.value for item in app.success))

    def test_workflows_score_tab_uses_backend_jobs_and_candidate_details(self) -> None:
        workflow_source = (FRONTEND_DIR / "pages" / "3_Workflows.py").read_text(encoding="utf-8")

        self.assertIn("cached_candidate_evaluations", workflow_source)
        self.assertIn("cached_candidate_evaluation_detail", workflow_source)
        self.assertIn("workflow_active_view", workflow_source)
        self.assertIn("selected_backend_job_id", workflow_source)
        self.assertIn('WORKFLOW_JOB_KEY = "workflow_selected_job"', workflow_source)
        self.assertIn("dataframe_height", workflow_source)
        self.assertIn('with st.expander("查看候选人画像")', workflow_source)
        self.assertIn('st.caption("当前没有已记录的风险提示。")', workflow_source)
        self.assertIn('st.spinner("正在加载招聘岗位……")', workflow_source)
        self.assertIn('st.spinner("正在加载候选人评分……")', workflow_source)
        self.assertNotIn("st.tabs(", workflow_source)

    def test_workflows_hide_redundant_job_columns_and_only_disambiguate_duplicate_jobs(self) -> None:
        source = (FRONTEND_DIR / "pages" / "3_Workflows.py").read_text(encoding="utf-8")
        score_table_source = source.split("table_rows = [", 1)[1].split("st.dataframe(", 1)[0]
        schedule_table_source = source.split("schedule_rows.append(", 1)[1].split("if schedule_rows:", 1)[0]
        pending_table_source = source.split("pending_rows = [", 1)[1].split("st.dataframe(", 1)[0]

        self.assertIn("name_counts", source)
        self.assertIn("if name_counts[job_name] > 1", source)
        self.assertNotIn('"目标岗位":', score_table_source)
        self.assertNotIn('"岗位":', schedule_table_source)
        self.assertNotIn('"岗位":', pending_table_source)

    def test_workflows_view_gating_and_manual_question_generation(self) -> None:
        source = (FRONTEND_DIR / "pages" / "3_Workflows.py").read_text(encoding="utf-8")

        self.assertIn("workflow_active_view", source)
        self.assertIn("ROLE_WORKFLOW_VIEWS", source)
        self.assertNotIn('"employee": [', source)
        self.assertIn('"hr": ["岗位匹配评分", "面试问题建议", "面试安排"]', source)
        self.assertNotIn('"manager": [', source)
        self.assertIn('"admin": ["岗位匹配评分"]', source)
        self.assertIn("ROLE_WORKFLOW_VIEWS.get(current_role, [])", source)
        self.assertIn("当前账号无权访问流程中心", source)
        self.assertIn("st.segmented_control(", source)
        self.assertIn('"流程环节"', source)
        self.assertNotIn("st.radio(", source)
        self.assertNotIn("接口权限仍以后端校验为准", source)
        self.assertNotIn("st.tabs(", source)
        self.assertIn("当前选择已变化，请点击生成面试问题", source)
        self.assertIn("candidate_keyword", source)
        self.assertIn("column_config", source)
        self.assertIn("height=dataframe_height", source)
        self.assertIn('recruitment_flow("workflow")', source)
        self.assertIn("if not schedules_result.ok", source)
        self.assertIn("schedule_failure_message", source)
        self.assertIn("可尝试扩大日期范围", source)
        self.assertIn("set_workflow_notice", source)
        self.assertIn('st.toast("流程数据已更新。")', source)
        self.assertIn("duplicate_candidate_name_keys(question_candidates)", source)
        self.assertIn("disabled=question_generation_blocked", source)
        self.assertIn("面试问题服务暂时只能按姓名匹配", source)
        self.assertNotIn('if st.session_state.get("generated_interview_signature") != signature:\n            generated = generate_personalized_interview_questions', source)

    def test_workflows_disable_question_generation_for_duplicate_candidate_names(self) -> None:
        sys.path.insert(0, str(REPO_ROOT))
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api, cached_api

        jobs = api.ApiResult({
            "ok": True,
            "message": "success",
            "data": [{
                "id": "19",
                "backend_id": 19,
                "job_name": "数据工程师",
                "responsibilities": "维护数据链路",
                "required_skills": ["Python", "SQL"],
                "bonus_items": [],
            }],
        })
        evaluations = api.ApiResult({
            "ok": True,
            "message": "success",
            "data": [
                {
                    "候选人ID": 101,
                    "岗位ID": 19,
                    "候选人": "陈亦安",
                    "目标岗位": "数据工程师",
                    "综合评分": 90,
                    "匹配等级": "高匹配",
                    "推荐结论": "建议面试",
                },
                {
                    "候选人ID": 102,
                    "岗位ID": 19,
                    "候选人": "陈亦安",
                    "目标岗位": "数据工程师",
                    "综合评分": 86,
                    "匹配等级": "高匹配",
                    "推荐结论": "建议面试",
                },
            ],
        })
        original_page_link = type(st.sidebar).page_link
        original_top_page_link = st.page_link
        try:
            type(st.sidebar).page_link = lambda self, *args, **kwargs: None
            st.page_link = lambda *args, **kwargs: None
            with patch.object(cached_api, "cached_backend_jobs", return_value=jobs), patch.object(
                cached_api,
                "cached_candidate_evaluations",
                return_value=evaluations,
            ):
                app = AppTest.from_file(str(FRONTEND_DIR / "pages" / "3_Workflows.py"))
                app.session_state["user"] = {
                    "id": 3,
                    "backend_id": 3,
                    "name": "HR",
                    "employee_id": "3",
                    "role": "hr",
                }
                app.session_state["token"] = "test-token"
                app.session_state["auth_mode"] = "real"
                app.session_state["workflow_active_view"] = "面试问题建议"
                app.run(timeout=30)
        finally:
            type(st.sidebar).page_link = original_page_link
            st.page_link = original_top_page_link

        self.assertEqual(len(app.exception), 0, f"Workflows page raised exceptions: {app.exception}")
        generate_button = next(item for item in app.button if item.label == "生成面试问题")
        self.assertTrue(generate_button.disabled)
        self.assertTrue(any("多名同名候选人" in item.value for item in app.warning))

    def test_workflows_page_handles_backend_candidate_not_in_local_demo_data(self) -> None:
        sys.path.insert(0, str(REPO_ROOT))
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api, candidate_api, jobs_api

        jobs = api.ApiResult({
            "ok": True,
            "message": "success",
            "data": [{
                "id": "1",
                "backend_id": 1,
                "job_name": "AI 应用实习生",
                "responsibilities": "参与 AI 应用开发",
                "required_skills": ["Python"],
                "bonus_items": [],
            }],
        })
        backend_result = api.ApiResult(
            {
                "ok": True,
                "message": "success",
                "data": [
                    {
                        "候选人ID": 99,
                        "候选人": "后端候选人",
                        "目标岗位": "AI 应用实习生",
                        "综合评分": 91,
                        "匹配等级": "高匹配",
                        "推荐结论": "建议面试",
                        "推荐摘要": "岗位技能匹配度较高。",
                    }
                ],
                "dataSource": "backend",
            }
        )
        detail_result = api.ApiResult(
            {
                "ok": True,
                "message": "success",
                "data": {
                    "candidateName": "后端候选人",
                    "jobTitle": "AI 应用实习生",
                    "phone": "-",
                    "email": "-",
                    "skills": ["Python"],
                    "education": [],
                    "projects": [],
                    "internships": [],
                    "finalScore": 91,
                    "matchLevel": "高匹配",
                    "screeningStatus": "建议面试",
                    "recommendationSummary": "岗位技能匹配度较高。",
                    "risks": [],
                    "scoreItems": [],
                },
            }
        )
        st.cache_data.clear()
        original_page_link = type(st.sidebar).page_link
        original_top_page_link = st.page_link
        try:
            type(st.sidebar).page_link = lambda self, *args, **kwargs: None
            st.page_link = lambda *args, **kwargs: None
            with patch.object(jobs_api, "list_backend_jobs", return_value=jobs), patch.object(
                candidate_api,
                "list_candidate_evaluations",
                return_value=backend_result,
            ), patch.object(
                candidate_api,
                "get_candidate_evaluation_detail",
                return_value=detail_result,
            ):
                app = AppTest.from_file(str(FRONTEND_DIR / "pages" / "3_Workflows.py"))
                app.session_state["user"] = {"name": "HR", "employee_id": "3", "role": "hr"}
                app.session_state["token"] = "test-token"
                app.session_state["auth_mode"] = "real"
                app.run(timeout=30)
        finally:
            type(st.sidebar).page_link = original_page_link
            st.page_link = original_top_page_link
            st.cache_data.clear()

        self.assertEqual(len(app.exception), 0, f"Workflows page raised exceptions: {app.exception}")

    def test_workflows_page_handles_backend_job_failure_with_empty_candidate_state(self) -> None:
        sys.path.insert(0, str(REPO_ROOT))
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api, jobs_api

        job_failure = api.ApiResult({
            "ok": False,
            "message": "招聘岗位加载失败",
            "data": None,
            "error_type": "connection_error",
        })
        original_page_link = type(st.sidebar).page_link
        original_top_page_link = st.page_link
        try:
            type(st.sidebar).page_link = lambda self, *args, **kwargs: None
            st.page_link = lambda *args, **kwargs: None
            with patch.object(jobs_api, "list_backend_jobs", return_value=job_failure):
                app = AppTest.from_file(str(FRONTEND_DIR / "pages" / "3_Workflows.py"))
                app.session_state["user"] = {"name": "HR", "employee_id": "3", "role": "hr"}
                app.session_state["token"] = "test-token"
                app.session_state["auth_mode"] = "real"
                app.run(timeout=30)
        finally:
            type(st.sidebar).page_link = original_page_link
            st.page_link = original_top_page_link

        self.assertEqual(len(app.exception), 0, f"Workflows page raised exceptions: {app.exception}")

    def test_status_and_workbench_pages_show_integration_truth(self) -> None:
        status_source = (FRONTEND_DIR / "pages" / "6_System_Status.py").read_text(encoding="utf-8")
        workbench_source = (FRONTEND_DIR / "app.py").read_text(encoding="utf-8")

        self.assertIn("cached_integration_status", status_source)
        self.assertIn("get_cache_nonce(\"integration_status\")", status_source)
        self.assertIn("display_rows", status_source)
        self.assertIn('cols[2].metric("需要处理"', status_source)
        self.assertIn("status_table_height", status_source)
        self.assertIn('section_header("服务概览"', status_source)
        self.assertIn("if not integration_rows", status_source)
        self.assertIn("attention_services", status_source)
        self.assertIn("status_snapshot", status_source)
        self.assertIn('st.toast("服务状态已更新。")', status_source)
        self.assertIn('else ("-", "-", "-")', status_source)
        self.assertIn("检查于 {checked_at}", status_source)
        self.assertIn('st.container(key="system_status_metrics")', status_source)
        self.assertIn('else "未返回检查项"', status_source)
        self.assertNotIn('"url": row.get', status_source)
        self.assertNotIn('TextColumn("地址")', status_source)
        self.assertNotIn("招聘主线接口说明", status_source)
        for stale_text in ("本地演示数据", "本地兜底", '"36"', '"24"', '"18"', '"1.8s"'):
            self.assertNotIn(stale_text, status_source)
        self.assertIn("cached_recruitment_dashboard", workbench_source)
        self.assertNotIn("src.mock_data", workbench_source)
        self.assertNotIn("本地演示数据", workbench_source)
        self.assertNotIn("fallback", workbench_source.lower())

    def test_system_status_page_distinguishes_healthy_attention_and_empty_states(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import cached_api

        states = [
            (
                [
                    {
                        "service": "Spring Boot 后端",
                        "status": "正常",
                        "summary": "后端健康接口返回正常。",
                        "next_step": "无需处理。",
                    },
                    {
                        "service": "AI Agent 工作流",
                        "status": "正常",
                        "summary": "Agent 健康接口返回正常。",
                        "next_step": "无需处理。",
                    },
                ],
                "success",
                "后端与 AI Agent 均可用。",
                1,
                ["2", "2", "0"],
            ),
            (
                [
                    {
                        "service": "Spring Boot 后端",
                        "status": "正常",
                        "summary": "后端健康接口返回正常。",
                        "next_step": "无需处理。",
                    },
                    {
                        "service": "AI Agent 工作流",
                        "status": "不可用",
                        "summary": "服务端口当前不可连接。",
                        "next_step": "确认服务进程、端口和本机网络。",
                    },
                ],
                "warning",
                "1 项服务需要处理：AI Agent 工作流。请按表中建议处理后重新检查。",
                1,
                ["2", "1", "1"],
            ),
            (
                [],
                "info",
                "未取得服务状态。本次检查没有返回结果，请重新检查。",
                0,
                ["-", "-", "-"],
            ),
        ]

        original_page_link = type(st.sidebar).page_link
        original_top_page_link = st.page_link
        st.cache_data.clear()
        try:
            type(st.sidebar).page_link = lambda self, *args, **kwargs: None
            st.page_link = lambda *args, **kwargs: None
            for rows, element_type, expected_message, expected_table_count, expected_metrics in states:
                with self.subTest(element_type=element_type), patch.object(
                    cached_api,
                    "cached_integration_status",
                    return_value={
                        "rows": rows,
                        "checked_at": "2026-07-17 11:30:00",
                    },
                ):
                    app = AppTest.from_file(str(FRONTEND_DIR / "pages" / "6_System_Status.py"))
                    app.session_state["user"] = {
                        "id": 1,
                        "backend_id": 1,
                        "name": "张三",
                        "employee_id": "1",
                        "role": "employee",
                    }
                    app.session_state["token"] = "test-token"
                    app.session_state["auth_mode"] = "real"
                    app.run(timeout=30)

                    self.assertEqual(len(app.exception), 0, f"System status page raised: {app.exception}")
                    messages = [element.value for element in getattr(app, element_type)]
                    self.assertIn(expected_message, messages)
                    self.assertEqual(len(app.dataframe), expected_table_count)
                    self.assertEqual(
                        [metric.label for metric in app.metric],
                        ["检查项", "运行正常", "需要处理"],
                    )
                    self.assertEqual([metric.value for metric in app.metric], expected_metrics)
                    if element_type == "success":
                        refresh_button = next(
                            element for element in app.button if element.label == "刷新状态"
                        )
                        refresh_button.click()
                        app.run(timeout=30)
                        self.assertIn(
                            "服务状态已更新。",
                            [element.value for element in app.toast],
                        )
                    if not rows:
                        retry_button = next(
                            element for element in app.button if element.label == "重新检查"
                        )
                        self.assertFalse(retry_button.disabled)
        finally:
            type(st.sidebar).page_link = original_page_link
            st.page_link = original_top_page_link

    def test_legacy_dashboard_route_redirects_to_the_workbench(self) -> None:
        source = (FRONTEND_DIR / "pages" / "5_Dashboard.py").read_text(encoding="utf-8")

        self.assertIn('require_authenticated_user({"hr", "manager", "admin"})', source)
        self.assertIn('st.switch_page("app.py")', source)
        self.assertNotIn("cached_recruitment_dashboard", source)
        self.assertNotIn("st.metric", source)

    def test_status_api_reads_real_backend_and_agent_health(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import status_api

        backend_response = Mock()
        backend_response.raise_for_status.return_value = None
        backend_response.json.return_value = {
            "code": 200,
            "message": "success",
            "data": {"status": "UP", "service": "hr-agent-backend"},
        }
        agent_response = Mock()
        agent_response.raise_for_status.return_value = None
        agent_response.json.return_value = {"status": "ok"}

        with patch.object(status_api, "BACKEND_BASE_URL", "http://backend.example:8081"), patch.object(
            status_api, "AI_SERVICE_URL", "http://agent.example:8000"
        ), patch.object(status_api.requests, "request", side_effect=[backend_response, agent_response]) as request_mock:
            rows = status_api.get_integration_status()

        self.assertEqual([row["status"] for row in rows], ["正常", "正常"])
        self.assertEqual(request_mock.call_args_list[0].args[:2], ("GET", "http://backend.example:8081/api/system/health"))
        self.assertEqual(request_mock.call_args_list[1].args[:2], ("GET", "http://agent.example:8000/health"))

    def test_status_api_classifies_health_failures_without_raw_details(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import status_api

        http_response = Mock()
        http_response.status_code = 503
        invalid_json_response = Mock()
        invalid_json_response.raise_for_status.return_value = None
        invalid_json_response.json.side_effect = ValueError("Traceback: token=secret")
        invalid_payload_response = Mock()
        invalid_payload_response.raise_for_status.return_value = None
        invalid_payload_response.json.return_value = {"unexpected": "shape"}

        cases = [
            (status_api.requests.exceptions.ConnectionError("password=secret"), "不可用"),
            (status_api.requests.exceptions.Timeout("Traceback timeout"), "超时"),
            (status_api.requests.exceptions.HTTPError(response=http_response), "返回异常"),
            (invalid_json_response, "返回异常"),
            (invalid_payload_response, "返回异常"),
        ]
        for side_effect, expected_status in cases:
            with self.subTest(expected_status=expected_status, side_effect=type(side_effect).__name__), patch.object(
                status_api, "BACKEND_BASE_URL", "http://user:secret@backend.example:8081/private?token=abc"
            ), patch.object(
                status_api.requests,
                "request",
                side_effect=side_effect if isinstance(side_effect, Exception) else None,
                return_value=None if isinstance(side_effect, Exception) else side_effect,
            ):
                row = status_api._health_row(
                    service="Spring Boot 后端",
                    base_url=status_api.BACKEND_BASE_URL,
                    path="/api/system/health",
                    validate=status_api._validate_backend_health,
                )

            self.assertEqual(row["status"], expected_status)
            rendered = " ".join(str(value) for value in row.values())
            self.assertNotIn("secret", rendered)
            self.assertNotIn("token=abc", rendered)
            self.assertNotIn("Traceback", rendered)
            self.assertNotIn("password", rendered)

    def test_recruitment_dashboard_uses_only_valid_backend_data(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        backend_data = {
            "jobCount": 3,
            "candidateCount": 12,
            "recommendedCount": 5,
            "pendingReviewCount": 4,
            "notRecommendedCount": 3,
            "interviewCount": 2,
            "averageScore": 78.26,
            "scoreDistribution": {"high": 4, "middle": 5, "low": 3},
        }
        with patch.object(
            api,
            "_request",
            return_value=api.ApiResult({"ok": True, "message": "success", "data": backend_data}),
        ) as request_mock:
            result = api.get_recruitment_dashboard("real-token")

        self.assertTrue(result.ok)
        self.assertEqual(result["dataSource"], "backend")
        self.assertEqual(result["data"]["candidateCount"], 12)
        self.assertEqual(result["data"]["averageScore"], 78.3)
        self.assertEqual(result["data"]["scoreDistribution"]["high"], 4)
        self.assertNotIn("jobs", result["data"])
        self.assertNotIn("candidates", result["data"])
        self.assertEqual(request_mock.call_args.args[1], "/api/dashboard/recruitment")

    def test_recruitment_dashboard_failure_has_no_local_data(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        backend_failure = api.ApiResult(
            {
                "ok": False,
                "message": "后端服务不可用，请确认服务已启动后刷新重试。",
                "data": None,
                "error_type": "connection_error",
            }
        )
        with patch.object(api, "_request", return_value=backend_failure):
            result = api.get_recruitment_dashboard("real-token")

        self.assertFalse(result.ok)
        self.assertIsNone(result["data"])
        self.assertEqual(result["error_type"], "connection_error")
        self.assertNotIn("本地", result["message"])

    def test_upload_page_requires_real_backend_job(self) -> None:
        upload_source = (FRONTEND_DIR / "pages" / "4_File_Upload.py").read_text(encoding="utf-8")
        selected_rows_source = upload_source.split("def build_selected_file_rows", 1)[1].split(
            "def build_result_rows",
            1,
        )[0]

        self.assertIn("cached_backend_jobs", upload_source)
        self.assertIn('require_authenticated_user({"hr"})', upload_source)
        self.assertIn("登录状态已失效", upload_source)
        self.assertIn("当前 HR 账号无权读取招聘岗位", upload_source)
        self.assertIn("数据库暂无招聘岗位", upload_source)
        self.assertIn("ALLOWED_UPLOAD_EXTENSIONS", upload_source)
        self.assertIn("MAX_UPLOAD_BYTES", upload_source)
        self.assertIn("MAX_RESUME_UPLOAD_COUNT", upload_source)
        self.assertIn("result_table_height", upload_source)
        self.assertIn("validate_selected_resume_files", upload_source)
        self.assertIn("build_parsed_result_options", upload_source)
        self.assertIn('st.container(key="resume_result_metrics")', upload_source)
        self.assertIn('st.container(key="resume_score_metrics")', upload_source)
        self.assertIn('st.spinner("正在加载可用岗位……")', upload_source)
        self.assertIn('st.toast("可用岗位已更新。")', upload_source)
        self.assertIn('请点击“刷新岗位”重试', upload_source)
        self.assertIn("当前 HR 账号无权读取招聘岗位", upload_source)
        self.assertIn('["基本概览", "能力与经历", "评分与建议"]', upload_source)
        self.assertIn('section_header("接收设置", "岗位与来源")', upload_source)
        self.assertIn('section_header("上传队列", upload_limit_text())', upload_source)
        self.assertIn('section_header("处理结果", result_meta)', upload_source)
        self.assertIn("WORKSPACE_NEXT_MODE_KEY", upload_source)
        self.assertIn('st.segmented_control(', upload_source)
        self.assertIn('workspace_mode == "处理结果"', upload_source)
        self.assertIn("disabled=current_result_index == 0", upload_source)
        self.assertIn("disabled=current_result_index == len(option_labels) - 1", upload_source)
        self.assertNotIn("for item in parsed_results:", upload_source)
        self.assertNotIn('st.markdown("#### 最近一次处理结果")', upload_source)
        self.assertNotIn('"岗位ID":', upload_source)
        self.assertNotIn('"候选人ID":', upload_source)
        self.assertIn('st.column_config.NumberColumn(', upload_source)
        self.assertNotIn('gap="large"', upload_source)
        self.assertIn("column_config", upload_source)
        self.assertIn("height=", upload_source)
        self.assertEqual(
            [column for column in ("文件名", "文件类型", "文件大小", "状态") if f'"{column}":' in selected_rows_source],
            ["文件名", "文件类型", "文件大小", "状态"],
        )
        for repeated_column in ("序号", "目标岗位", "来源", "大小KB"):
            self.assertNotIn(f'"{repeated_column}":', selected_rows_source)
        self.assertNotIn("list_job_jds", upload_source)
        self.assertNotIn("RESUME_QUEUE", upload_source)

    def test_resume_metrics_use_compact_mobile_layout(self) -> None:
        css_source = (FRONTEND_DIR / "src" / "styles.py").read_text(encoding="utf-8")

        self.assertIn('.st-key-resume_result_metrics [data-testid="stHorizontalBlock"]', css_source)
        self.assertIn('.st-key-resume_score_metrics [data-testid="stHorizontalBlock"]', css_source)
        self.assertIn("flex-wrap: wrap", css_source)
        self.assertIn("width: calc(50% - var(--space-xs)) !important", css_source)

    def test_recruitment_pages_share_flow_context_and_next_actions(self) -> None:
        styles_source = (FRONTEND_DIR / "src" / "styles.py").read_text(encoding="utf-8")
        job_source = (FRONTEND_DIR / "pages" / "7_Job_JD.py").read_text(encoding="utf-8")
        upload_source = (FRONTEND_DIR / "pages" / "4_File_Upload.py").read_text(encoding="utf-8")
        workflow_source = (FRONTEND_DIR / "pages" / "3_Workflows.py").read_text(encoding="utf-8")

        self.assertIn("def recruitment_flow", styles_source)
        self.assertIn(".recruitment-flow", styles_source)
        self.assertIn('recruitment_flow("job")', job_source)
        self.assertIn('recruitment_flow("resume")', upload_source)
        self.assertIn('recruitment_flow("workflow")', workflow_source)
        self.assertIn("selected_backend_job_id", job_source)
        self.assertIn("selected_backend_job_id", upload_source)
        self.assertIn("selected_backend_job_id", workflow_source)
        self.assertIn('st.switch_page("pages/4_File_Upload.py")', job_source)
        self.assertIn('st.switch_page("pages/3_Workflows.py")', upload_source)
        self.assertIn('st.switch_page("pages/4_File_Upload.py")', workflow_source)
        self.assertNotIn("数据来源：后端", job_source)
        self.assertNotIn("本次真实接口结果", upload_source)
        self.assertNotIn("提交到真实后端", upload_source)
        self.assertNotIn("src.mock_data", workflow_source)

    def test_job_jd_page_uses_cached_refresh_and_table_filters(self) -> None:
        source = (FRONTEND_DIR / "pages" / "7_Job_JD.py").read_text(encoding="utf-8")

        self.assertIn("cached_backend_jobs", source)
        self.assertIn("bump_cache_nonce(\"backend_jobs\")", source)
        self.assertIn("bump_cache_nonce(\"backend_jobs\", \"recruitment_dashboard\")", source)
        self.assertIn("backend_job_search", source)
        self.assertIn("backend_job_jd_import_results", source)
        self.assertIn("backend_job_jd_import_result_rows", source)
        self.assertIn("最近一次导入结果", source)
        self.assertIn("导入失败，未写入数据库", source)
        self.assertIn("column_config", source)
        self.assertIn('section_header("岗位概览", "岗位职责与技能配置")', source)
        self.assertIn('section_header("岗位列表",', source)
        self.assertIn('st.segmented_control(', source)
        self.assertIn('on_select="rerun"', source)
        self.assertIn('selection_mode="single-row"', source)
        self.assertIn("_job_validation_errors", source)
        self.assertIn("job_workspace_next_mode", source)
        self.assertIn('st.container(key="job_summary_metrics")', source)
        self.assertIn('st.spinner("正在加载岗位列表……")', source)
        self.assertIn('st.toast("岗位列表已更新。")', source)
        self.assertIn('请点击“刷新岗位”重试', source)
        self.assertIn("height=400", source)
        self.assertIn('st.text_input(\n            "必备技能"', source)
        self.assertIn('st.text_input(\n            "加分技能"', source)
        self.assertIn('st.caption(f"当前选择：{selected_job[\'job_name\']}")', source)
        self.assertNotIn('"岗位 ID":', source)
        self.assertNotIn('"岗位职责": item["responsibilities"]', source)
        self.assertNotIn('section_header("岗位详情", f"岗位 ID', source)
        self.assertNotIn('当前还没有岗位 JD，请在右侧', source)
        self.assertNotIn("st.tabs(", source)
        self.assertNotIn("选择要查看或修改的岗位", source)
        self.assertNotIn("if refresh_clicked:\n    st.rerun()", source)

    def test_job_jd_mobile_metrics_use_compact_two_column_layout(self) -> None:
        css_source = (FRONTEND_DIR / "src" / "styles.py").read_text(encoding="utf-8")

        self.assertIn('.st-key-job_summary_metrics [data-testid="stHorizontalBlock"]', css_source)
        self.assertIn("flex-wrap: wrap", css_source)
        self.assertIn("width: calc(50% - var(--space-xs)) !important", css_source)
        self.assertIn("flex-basis: 100% !important", css_source)

    def test_backend_job_list_preserves_unauthorized_result(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        unauthorized = api.ApiResult({
            "ok": False,
            "message": "后端接口返回 HTTP 401",
            "data": None,
            "error_type": "http_error",
            "status_code": 401,
        })
        with patch.object(api, "_request", return_value=unauthorized):
            result = api.list_backend_jobs("expired-token")

        self.assertFalse(result.ok)
        self.assertEqual(result["status_code"], 401)

    def test_backend_job_list_preserves_forbidden_result(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        forbidden = api.ApiResult({
            "ok": False,
            "message": "后端接口返回 HTTP 403",
            "data": None,
            "error_type": "http_error",
            "status_code": 403,
        })
        with patch.object(api, "_request", return_value=forbidden):
            result = api.list_backend_jobs("employee-token")

        self.assertFalse(result.ok)
        self.assertEqual(result["status_code"], 403)

    def test_backend_job_list_returns_successful_empty_list(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        with patch.object(
            api,
            "_request",
            return_value=api.ApiResult({"ok": True, "message": "success", "data": [], "error_type": ""}),
        ):
            result = api.list_backend_jobs("hr-token")

        self.assertTrue(result.ok)
        self.assertEqual(result["data"], [])

    def test_backend_job_list_normalizes_successful_rows(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        backend_jobs = [{
            "id": 17,
            "jobTitle": "Java 后端实习生",
            "jobDescription": "负责 Spring Boot 接口开发",
            "requiredSkills": ["Java", "Spring Boot"],
            "preferredSkills": ["Docker"],
        }]
        with patch.object(
            api,
            "_request",
            return_value=api.ApiResult({"ok": True, "message": "success", "data": backend_jobs, "error_type": ""}),
        ):
            result = api.list_backend_jobs("hr-token")

        self.assertTrue(result.ok)
        self.assertEqual(result["data"][0]["backend_id"], 17)
        self.assertEqual(result["data"][0]["job_name"], "Java 后端实习生")
        self.assertEqual(result["data"][0]["required_skills"], ["Java", "Spring Boot"])

    def test_job_jd_page_handles_structured_backend_job_results(self) -> None:
        sys.path.insert(0, str(REPO_ROOT))
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api, cached_api

        results = (
            api.ApiResult({"ok": True, "message": "success", "data": []}),
            api.ApiResult({
                "ok": True,
                "message": "success",
                "data": [{
                    "id": "17",
                    "backend_id": 17,
                    "job_name": "数据工程师",
                    "responsibilities": "负责数据处理链路建设",
                    "required_skills": ["Python", "SQL"],
                    "bonus_items": ["Airflow"],
                }],
            }),
            api.ApiResult({
                "ok": False,
                "message": "当前账号没有执行此操作的权限。",
                "data": None,
                "error_type": "authorization_error",
                "status_code": 403,
            }),
        )
        original_page_link = type(st.sidebar).page_link
        original_top_page_link = st.page_link
        try:
            type(st.sidebar).page_link = lambda self, *args, **kwargs: None
            st.page_link = lambda *args, **kwargs: None
            for result in results:
                with patch.object(cached_api, "cached_backend_jobs", return_value=result):
                    app = AppTest.from_file(str(FRONTEND_DIR / "pages" / "7_Job_JD.py"))
                    app.session_state["user"] = {"name": "HR", "employee_id": "3", "role": "hr"}
                    app.session_state["token"] = "test-token"
                    app.session_state["auth_mode"] = "real"
                    app.run(timeout=30)
                self.assertEqual(len(app.exception), 0, f"Job JD page raised exceptions: {app.exception}")
        finally:
            type(st.sidebar).page_link = original_page_link
            st.page_link = original_top_page_link

    def test_job_jd_table_is_compact_and_refreshes_with_new_cache_nonce(self) -> None:
        sys.path.insert(0, str(REPO_ROOT))
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api, cached_api

        job_result = api.ApiResult({
            "ok": True,
            "message": "success",
            "data": [{
                "id": "17",
                "backend_id": 17,
                "job_name": "数据工程师",
                "responsibilities": "负责数据处理链路建设",
                "required_skills": ["Python", "SQL"],
                "bonus_items": ["Airflow"],
            }],
        })
        original_page_link = type(st.sidebar).page_link
        original_top_page_link = st.page_link
        try:
            type(st.sidebar).page_link = lambda self, *args, **kwargs: None
            st.page_link = lambda *args, **kwargs: None
            with patch.object(
                cached_api,
                "cached_backend_jobs",
                side_effect=[job_result, job_result],
            ) as jobs_mock:
                app = AppTest.from_file(str(FRONTEND_DIR / "pages" / "7_Job_JD.py"))
                app.session_state["user"] = {"name": "HR", "employee_id": "3", "role": "hr"}
                app.session_state["token"] = "test-token"
                app.session_state["auth_mode"] = "real"
                app.run(timeout=30)
                next(item for item in app.button if item.label == "刷新岗位").click()
                app.run(timeout=30)
        finally:
            type(st.sidebar).page_link = original_page_link
            st.page_link = original_top_page_link

        self.assertEqual(len(app.exception), 0, f"Job JD page raised exceptions: {app.exception}")
        self.assertEqual(
            list(app.dataframe[0].value.columns),
            ["岗位名称", "必备技能", "加分技能"],
        )
        self.assertEqual([item.args[1] for item in jobs_mock.call_args_list], [0, 1])

    def test_local_metadata_write_failure_returns_structured_error(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        with tempfile.TemporaryDirectory() as tmpdir:
            metadata_path = Path(tmpdir) / "metadata.jsonl"
            with patch.object(Path, "open", side_effect=OSError("disk full")):
                errors = api._append_upload_metadata(metadata_path, [{"file_name": "resume.txt"}])

        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0]["file_name"], "metadata.jsonl")
        self.assertEqual(errors[0]["error"], "metadata_write_failed")

    def test_parsed_resume_write_failure_returns_structured_error(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        with tempfile.TemporaryDirectory() as tmpdir:
            parsed_path = Path(tmpdir) / "parsed_resumes.json"
            with patch.object(api, "PARSED_RESUME_DATA_PATH", parsed_path):
                with patch.object(Path, "write_text", side_effect=OSError("disk full")):
                    result = api._append_parsed_resume({"id": "resume-1", "name": "张三"})

        self.assertFalse(result["ok"])
        self.assertEqual(result["file_name"], "parsed_resumes.json")
        self.assertEqual(result["error"], "parsed_resume_write_failed")

    def test_upload_files_continues_when_file_write_fails(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        class FakeUpload:
            name = "resume.txt"
            size = 12

            def getvalue(self) -> bytes:
                return b"resume text"

        with tempfile.TemporaryDirectory() as tmpdir:
            with patch.object(Path, "write_bytes", side_effect=OSError("disk full")):
                result = api.upload_files([FakeUpload()], "候选人简历", storage_root=Path(tmpdir))

        self.assertFalse(result["ok"])
        self.assertEqual(result["files"], [])
        self.assertEqual(result["errors"][0]["file_name"], "resume.txt")
        self.assertEqual(result["errors"][0]["error"], "file_save_failed")

    def test_upload_files_keeps_success_when_one_file_parse_fails(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        class FakeUpload:
            def __init__(self, name: str, content: bytes) -> None:
                self.name = name
                self._content = content

            def getvalue(self) -> bytes:
                return self._content

        def parse_or_fail(file_name: str, content: bytes, target_position: str = "") -> dict:
            if file_name == "bad.txt":
                raise ValueError("parse exploded")
            return {
                "id": "RES-good",
                "file_name": file_name,
                "name": "张三",
                "target_position": target_position,
                "skills": [],
                "projects": [],
                "internships": [],
                "education": "本科",
                "major": "",
                "school": "",
                "contact": {},
            }

        uploads = [FakeUpload("bad.txt", b"bad"), FakeUpload("good.txt", b"good")]
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch.object(api, "parse_candidate_resume", side_effect=parse_or_fail):
                with patch.object(api, "_analyze_uploaded_resume", return_value={"status": "analyzed"}):
                    with patch.object(api, "_append_parsed_resume", return_value={"ok": True}):
                        result = api.upload_files(uploads, "候选人简历", storage_root=Path(tmpdir))

        self.assertFalse(result["ok"])
        self.assertEqual([item["file_name"] for item in result["files"]], ["good.txt"])
        self.assertEqual(len(result["errors"]), 1)
        self.assertEqual(result["errors"][0]["file_name"], "bad.txt")
        self.assertEqual(result["errors"][0]["error"], "file_parse_failed")

    def test_create_job_jd_survives_local_save_failure(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api

        with tempfile.TemporaryDirectory() as tmpdir:
            job_path = Path(tmpdir) / "job_jds.json"
            with patch.object(api, "JOB_JD_DATA_PATH", job_path):
                with patch.object(Path, "write_text", side_effect=OSError("disk full")):
                    job = api.create_job_jd({"job_name": "测试岗位"})

        self.assertEqual(job["job_name"], "测试岗位")
        self.assertEqual(job["storage_error"]["error"], "job_jd_write_failed")

    def test_global_styles_remove_unused_dashboard_shell_helpers(self) -> None:
        source = (FRONTEND_DIR / "src" / "styles.py").read_text(encoding="utf-8")

        for obsolete_helper in ("dashboard_topbar", "dashboard_heading", "card_header", "def panel("):
            self.assertNotIn(obsolete_helper, source)
        for obsolete_class in (".brand-lockup", ".dashboard-heading", ".action-chip", ".card-head", ".panel-title"):
            self.assertNotIn(obsolete_class, source)

    def test_sidebar_uses_account_block_before_business_navigation(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import styles

        native_sidebar: list[str] = []
        nav_buttons: list[str] = []
        sidebar_type = type(styles.st.sidebar)
        originals = {
            "markdown": sidebar_type.markdown,
            "divider": sidebar_type.divider,
            "write": sidebar_type.write,
            "caption": sidebar_type.caption,
            "button": sidebar_type.button,
            "switch_page": styles.st.switch_page,
        }

        try:
            sidebar_type.markdown = lambda self, text, *args, **kwargs: native_sidebar.append(text)
            sidebar_type.divider = lambda self, *args, **kwargs: None
            sidebar_type.write = lambda self, *args, **kwargs: None
            sidebar_type.caption = lambda self, *args, **kwargs: None
            sidebar_type.button = lambda self, label, *args, **kwargs: nav_buttons.append(label) or False
            styles.st.switch_page = lambda page: None
            styles.st.session_state["auth_mode"] = "real"
            styles.st.session_state["token"] = "real-token"
            styles.st.session_state["role"] = "hr"
            styles.st.session_state["role_label"] = "HR"
            styles.st.session_state["user"] = {"name": "黄 HR", "department": "人力资源部", "role": "hr"}

            styles.sidebar_user_summary()
        finally:
            for name, original in originals.items():
                if name == "switch_page":
                    styles.st.switch_page = original
                else:
                    setattr(sidebar_type, name, original)
            for key in ("auth_mode", "token", "role", "role_label", "user"):
                styles.st.session_state.pop(key, None)

        native_markup = "".join(native_sidebar)
        self.assertEqual(
            nav_buttons,
            [
                "招聘工作台",
                "AI 招聘助手",
                "岗位 JD 管理",
                "简历接收中心",
                "人才储备池",
                "流程中心",
                "系统状态",
                "退出登录",
            ],
        )
        self.assertIn("当前身份", native_markup)
        self.assertIn("工作区", native_markup)
        self.assertIn("招聘流程", native_markup)
        self.assertIn("系统", native_markup)
        self.assertIn('role="heading"', native_markup)
        self.assertIn('aria-level="2"', native_markup)
        self.assertNotIn("导航菜单", native_markup)
        self.assertEqual(nav_buttons.count("招聘工作台"), 1)
        self.assertNotIn("招聘工作台 / 数据看板", nav_buttons)
        self.assertNotIn("招聘数据看板", nav_buttons)

    def test_sidebar_active_navigation_has_explicit_current_page_label(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import styles

        nav_buttons = []
        sidebar_type = type(styles.st.sidebar)
        originals = {
            "markdown": sidebar_type.markdown,
            "divider": sidebar_type.divider,
            "button": sidebar_type.button,
            "switch_page": styles.st.switch_page,
        }

        try:
            sidebar_type.markdown = lambda self, *args, **kwargs: None
            sidebar_type.divider = lambda self, *args, **kwargs: None
            sidebar_type.button = (
                lambda self, label, *args, **kwargs: nav_buttons.append((label, kwargs)) or False
            )
            styles.st.switch_page = lambda page: None
            styles.st.session_state["auth_mode"] = "real"
            styles.st.session_state["token"] = "real-token"
            styles.st.session_state["role"] = "hr"
            styles.st.session_state["role_label"] = "HR"
            styles.st.session_state["user"] = {
                "name": "黄 HR",
                "department": "人力资源部",
                "role": "hr",
            }

            styles.sidebar_user_summary("pages/8_Talent_Pool.py")
        finally:
            for name, original in originals.items():
                if name == "switch_page":
                    styles.st.switch_page = original
                else:
                    setattr(sidebar_type, name, original)
            for key in ("auth_mode", "token", "role", "role_label", "user"):
                styles.st.session_state.pop(key, None)

        current_buttons = [item for item in nav_buttons if "（当前页面）" in item[0]]
        self.assertEqual(len(current_buttons), 1)
        self.assertEqual(current_buttons[0][0], "人才储备池（当前页面）")
        self.assertEqual(current_buttons[0][1]["type"], "primary")
        workbench_button = next(item for item in nav_buttons if item[0] == "招聘工作台")
        self.assertEqual(workbench_button[1]["type"], "secondary")

    def test_sidebar_page_links_fall_back_when_registry_is_missing(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import styles

        native_sidebar: list[str] = []
        nav_buttons: list[str] = []
        sidebar_type = type(styles.st.sidebar)
        originals = {
            "markdown": sidebar_type.markdown,
            "divider": sidebar_type.divider,
            "write": sidebar_type.write,
            "caption": sidebar_type.caption,
            "button": sidebar_type.button,
            "switch_page": styles.st.switch_page,
        }

        try:
            sidebar_type.markdown = lambda self, text, *args, **kwargs: native_sidebar.append(text)
            sidebar_type.divider = lambda self, *args, **kwargs: None
            sidebar_type.write = lambda self, *args, **kwargs: None
            sidebar_type.caption = lambda self, *args, **kwargs: None
            sidebar_type.button = lambda self, label, *args, **kwargs: nav_buttons.append(label) or False
            styles.st.switch_page = lambda page: None

            styles.sidebar_user_summary()
        finally:
            for name, original in originals.items():
                if name == "switch_page":
                    styles.st.switch_page = original
                else:
                    setattr(sidebar_type, name, original)

        self.assertEqual(nav_buttons, [])
        self.assertEqual(native_sidebar, [])

    def test_sidebar_filters_navigation_by_role(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import styles

        employee_labels = [label for _, label, _ in styles.sidebar_items_for_role("employee")]
        hr_labels = [label for _, label, _ in styles.sidebar_items_for_role("hr")]
        manager_labels = [label for _, label, _ in styles.sidebar_items_for_role("manager")]
        admin_labels = [label for _, label, _ in styles.sidebar_items_for_role("admin")]
        anonymous_labels = [label for _, label, _ in styles.sidebar_items_for_role("anonymous")]
        hr_sections = [label for label, _ in styles.sidebar_sections_for_role("hr")]
        employee_sections = [label for label, _ in styles.sidebar_sections_for_role("employee")]

        self.assertNotIn("简历接收中心", employee_labels)
        self.assertNotIn("岗位 JD 管理", employee_labels)
        self.assertNotIn("招聘工作台", employee_labels)
        self.assertNotIn("人才储备池", employee_labels)
        self.assertNotIn("流程中心", employee_labels)
        self.assertIn("简历接收中心", hr_labels)
        self.assertIn("岗位 JD 管理", hr_labels)
        self.assertIn("招聘工作台", hr_labels)
        self.assertIn("人才储备池", hr_labels)
        self.assertIn("招聘工作台", manager_labels)
        self.assertNotIn("简历接收中心", manager_labels)
        self.assertNotIn("岗位 JD 管理", manager_labels)
        self.assertNotIn("人才储备池", manager_labels)
        self.assertIn("岗位 JD 管理", admin_labels)
        self.assertNotIn("简历接收中心", admin_labels)
        self.assertIn("人才储备池", admin_labels)
        self.assertEqual(anonymous_labels, [])
        self.assertEqual(hr_sections, ["工作区", "招聘流程", "系统"])
        self.assertEqual(employee_sections, ["工作区", "系统"])

    def test_fixed_sidebar_includes_job_jd_route(self) -> None:
        source = (FRONTEND_DIR / "src" / "styles.py").read_text(encoding="utf-8")

        self.assertIn(
            '("pages/7_Job_JD.py", "岗位 JD 管理", ":material/work:", {"hr", "admin"})',
            source,
        )
        self.assertIn("st.switch_page(page)", source)

    def test_fixed_sidebar_includes_talent_pool_route(self) -> None:
        source = (FRONTEND_DIR / "src" / "styles.py").read_text(encoding="utf-8")

        self.assertIn(
            '("pages/8_Talent_Pool.py", "人才储备池", ":material/person_search:", {"hr", "admin"})',
            source,
        )

    def test_business_pages_identify_active_sidebar_route(self) -> None:
        expected_routes = {
            FRONTEND_DIR / "app.py": 'sidebar_user_summary("app.py")',
            FRONTEND_DIR / "pages" / "2_AI_Chat.py": 'sidebar_user_summary("pages/2_AI_Chat.py")',
            FRONTEND_DIR / "pages" / "3_Workflows.py": 'sidebar_user_summary("pages/3_Workflows.py")',
            FRONTEND_DIR / "pages" / "4_File_Upload.py": 'sidebar_user_summary("pages/4_File_Upload.py")',
            FRONTEND_DIR / "pages" / "6_System_Status.py": 'sidebar_user_summary("pages/6_System_Status.py")',
            FRONTEND_DIR / "pages" / "7_Job_JD.py": 'sidebar_user_summary("pages/7_Job_JD.py")',
            FRONTEND_DIR / "pages" / "8_Talent_Pool.py": 'sidebar_user_summary("pages/8_Talent_Pool.py")',
        }

        for page_file, sidebar_call in expected_routes.items():
            self.assertIn(sidebar_call, page_file.read_text(encoding="utf-8"))

    def test_sidebar_navigation_does_not_use_full_page_links(self) -> None:
        source = (FRONTEND_DIR / "src" / "styles.py").read_text(encoding="utf-8")

        self.assertNotIn('target="_self"', source)
        self.assertNotIn("def _page_href", source)
        self.assertIn("st.switch_page(page)", source)

    def test_authenticated_user_survives_stale_role_query_param(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import state

        class SessionState(dict):
            __getattr__ = dict.__getitem__
            __setattr__ = dict.__setitem__

        real_user = {
            "id": 19,
            "backend_id": 19,
            "employee_id": "new_employee",
            "name": "新员工",
            "department": "测试部",
            "role": "employee",
        }
        fake_streamlit = types.SimpleNamespace(
            session_state=SessionState(
                role="employee",
                role_label="员工",
                user=real_user.copy(),
                auth_mode="real",
            ),
            query_params={"role": "hr"},
        )
        with patch.object(state, "st", fake_streamlit):
            state.restore_role_from_query_params()

        self.assertEqual(fake_streamlit.session_state.user, real_user)
        self.assertEqual(fake_streamlit.session_state.role, "employee")
        self.assertNotIn("role", fake_streamlit.query_params)

    def test_anonymous_guard_redirects_to_login_and_discards_role_query(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import state

        class SessionState(dict):
            __getattr__ = dict.__getitem__
            __setattr__ = dict.__setitem__

        switched_pages: list[str] = []

        def stop() -> None:
            raise RuntimeError("stopped")

        fake_streamlit = types.SimpleNamespace(
            session_state=SessionState(
                role="employee",
                role_label="员工",
                user={},
                token="",
                demo_mode=False,
                auth_mode="anonymous",
                api_notice="",
            ),
            query_params={"role": "admin"},
            switch_page=switched_pages.append,
            stop=stop,
        )

        with patch.object(state, "st", fake_streamlit), self.assertRaisesRegex(RuntimeError, "stopped"):
            state.require_authenticated_user()

        self.assertEqual(switched_pages, [state.LOGIN_PAGE])
        self.assertEqual(fake_streamlit.session_state.auth_mode, "anonymous")
        self.assertEqual(fake_streamlit.session_state.user, {})
        self.assertNotIn("role", fake_streamlit.query_params)

    def test_role_guard_redirects_unauthorized_user_to_role_home(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import state

        class SessionState(dict):
            __getattr__ = dict.__getitem__
            __setattr__ = dict.__setitem__

        switched_pages: list[str] = []

        def stop() -> None:
            raise RuntimeError("stopped")

        user = {"id": 1, "name": "张三", "role": "employee"}
        fake_streamlit = types.SimpleNamespace(
            session_state=SessionState(
                role="employee",
                role_label="员工",
                user=user.copy(),
                token="real-token",
                auth_mode="real",
                api_notice="",
            ),
            query_params={},
            switch_page=switched_pages.append,
            stop=stop,
        )

        with patch.object(state, "st", fake_streamlit), self.assertRaisesRegex(RuntimeError, "stopped"):
            state.require_authenticated_user({"hr"})

        self.assertEqual(switched_pages, ["pages/2_AI_Chat.py"])
        self.assertEqual(fake_streamlit.session_state.user, user)
        self.assertEqual(fake_streamlit.session_state.auth_mode, "real")

    def test_authenticated_guard_returns_backend_user(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import state

        class SessionState(dict):
            __getattr__ = dict.__getitem__
            __setattr__ = dict.__setitem__

        user = {"id": 3, "name": "李 HR", "role": "hr"}
        fake_streamlit = types.SimpleNamespace(
            session_state=SessionState(user=user, token="real-token", auth_mode="real"),
            query_params={},
        )

        with patch.object(state, "st", fake_streamlit):
            result = state.require_authenticated_user({"hr"})

        self.assertEqual(result, user)

    def test_every_business_page_guards_before_rendering(self) -> None:
        expected_guards = {
            FRONTEND_DIR / "app.py": 'require_authenticated_user({"hr", "manager", "admin"})',
            FRONTEND_DIR / "pages" / "2_AI_Chat.py": "require_authenticated_user()",
            FRONTEND_DIR / "pages" / "3_Workflows.py": 'require_authenticated_user({"hr", "admin"})',
            FRONTEND_DIR / "pages" / "4_File_Upload.py": 'require_authenticated_user({"hr"})',
            FRONTEND_DIR / "pages" / "5_Dashboard.py": 'require_authenticated_user({"hr", "manager", "admin"})',
            FRONTEND_DIR / "pages" / "6_System_Status.py": "require_authenticated_user()",
            FRONTEND_DIR / "pages" / "7_Job_JD.py": 'require_authenticated_user({"hr", "admin"})',
            FRONTEND_DIR / "pages" / "8_Talent_Pool.py": 'require_authenticated_user({"hr", "admin"})',
        }

        for page_file, guard_call in expected_guards.items():
            source = page_file.read_text(encoding="utf-8")
            self.assertIn(guard_call, source)
            first_render_call = 'st.switch_page("app.py")' if page_file.name == "5_Dashboard.py" else "apply_global_styles()"
            self.assertLess(source.index(guard_call), source.index(first_render_call))

    def test_logout_redirect_clears_authenticated_session(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import state

        class SessionState(dict):
            __getattr__ = dict.__getitem__
            __setattr__ = dict.__setitem__

        switched_pages: list[str] = []

        def stop() -> None:
            raise RuntimeError("stopped")

        fake_streamlit = types.SimpleNamespace(
            session_state=SessionState(
                role="hr",
                role_label="HR",
                user={"id": 3, "name": "李 HR", "role": "hr"},
                token="real-token",
                demo_mode=False,
                auth_mode="real",
                api_notice="",
                chat_messages=[{"role": "user", "content": "上一会话"}],
            ),
            query_params={},
            switch_page=switched_pages.append,
            stop=stop,
        )

        with patch.object(state, "st", fake_streamlit), self.assertRaisesRegex(RuntimeError, "stopped"):
            state.logout_and_redirect()

        self.assertEqual(switched_pages, [state.LOGIN_PAGE])
        self.assertEqual(fake_streamlit.session_state.auth_mode, "anonymous")
        self.assertEqual(fake_streamlit.session_state.token, "")
        self.assertEqual(fake_streamlit.session_state.user, {})
        self.assertNotIn("chat_messages", fake_streamlit.session_state)

    def test_anonymous_session_discards_legacy_demo_user(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import state

        class SessionState(dict):
            __getattr__ = dict.__getitem__
            __setattr__ = dict.__setitem__

        fake_streamlit = types.SimpleNamespace(
            session_state=SessionState(
                role="employee",
                role_label="员工",
                user={"id": 1, "name": "张三", "role": "employee"},
                token="",
                demo_mode=True,
                auth_mode="anonymous",
            ),
            query_params={},
        )
        with patch.object(state, "st", fake_streamlit):
            state.init_session_state()

        self.assertEqual(fake_streamlit.session_state.user, {})
        self.assertEqual(fake_streamlit.session_state.auth_mode, "anonymous")

    def test_browser_refresh_restores_signed_auth_session(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import state

        class SessionState(dict):
            __getattr__ = dict.__getitem__
            __setattr__ = dict.__setitem__

        class Cookies:
            def __init__(self, values: dict[str, str]) -> None:
                self.values = values

            def to_dict(self) -> dict[str, str]:
                return self.values.copy()

        user = {
            "id": 3,
            "backend_id": 3,
            "employee_id": "hr",
            "name": "李 HR",
            "department": "人事部",
            "role": "hr",
        }
        cookie = state._encode_auth_cookie("signed-token", user)
        fake_streamlit = types.SimpleNamespace(
            session_state=SessionState(),
            query_params={},
            context=types.SimpleNamespace(
                cookies=Cookies({state.AUTH_COOKIE_NAME: cookie}),
                url="http://localhost:8501/",
            ),
        )

        with patch.object(state, "st", fake_streamlit):
            state.init_session_state()

        self.assertTrue(state._decode_auth_cookie(cookie))
        self.assertEqual(fake_streamlit.session_state.auth_mode, "real")
        self.assertEqual(fake_streamlit.session_state.token, "signed-token")
        self.assertEqual(fake_streamlit.session_state.user["role"], "hr")
        self.assertEqual(fake_streamlit.session_state.role, "hr")
        self.assertEqual(fake_streamlit.session_state.role_label, "HR")

    def test_clearing_user_expires_persisted_auth_cookie(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import state

        class SessionState(dict):
            __getattr__ = dict.__getitem__
            __setattr__ = dict.__setitem__

        class Cookies:
            def to_dict(self) -> dict[str, str]:
                return {state.AUTH_COOKIE_NAME: "existing-cookie"}

        rendered_components: list[str] = []
        fake_streamlit = types.SimpleNamespace(
            session_state=SessionState(
                role="hr",
                role_label="HR",
                user={"id": 3, "name": "李 HR", "role": "hr"},
                token="signed-token",
                demo_mode=False,
                auth_mode="real",
                api_notice="",
            ),
            query_params={},
            context=types.SimpleNamespace(
                cookies=Cookies(),
                url="http://localhost:8501/",
            ),
        )

        with patch.object(state, "st", fake_streamlit), patch.object(
            state,
            "component_html",
            side_effect=lambda markup, **_: rendered_components.append(markup),
        ):
            state.clear_current_user()

        self.assertEqual(len(rendered_components), 1)
        self.assertIn(f"{state.AUTH_COOKIE_NAME}=", rendered_components[0])
        self.assertIn("Max-Age=0", rendered_components[0])
        self.assertEqual(fake_streamlit.session_state.auth_mode, "anonymous")
        self.assertEqual(fake_streamlit.session_state.token, "")

    def test_switching_users_clears_previous_user_business_state(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import state

        class SessionState(dict):
            __getattr__ = dict.__getitem__
            __setattr__ = dict.__setitem__

        fake_streamlit = types.SimpleNamespace(
            session_state=SessionState(
                role="employee",
                role_label="员工",
                user={"id": 1, "name": "旧用户", "role": "employee"},
                auth_mode="real",
                token="old-token",
                chat_messages=[{"role": "user", "content": "上一账号的对话"}],
                last_resume_upload_results=[{"candidate": "上一账号候选人"}],
                last_interview_schedule={"candidate": "上一账号候选人"},
                generated_interview_questions=[{"问题": "上一账号题目"}],
                leave_records_result={"data": [{"reason": "上一账号请假记录"}]},
                selected_backend_job_id="19",
                selected_job_jd_id="JD-OLD",
                talent_pool_query="上一账号候选人",
                talent_pool_selected_candidate_id="42",
                talent_pool_candidate_table_signature=("42",),
                workflow_selected_job="旧岗位（ID 19）",
                workflow_selected_job_synced_id="19",
                unrelated_preference="keep-me",
            ),
            query_params={"role": "employee"},
        )

        with patch.object(state, "st", fake_streamlit):
            state.set_current_user(
                {
                    "id": 3,
                    "name": "新 HR",
                    "department": "人力资源部",
                    "role": "hr",
                }
            )

        for key in (
            "chat_messages",
            "last_resume_upload_results",
            "last_interview_schedule",
            "generated_interview_questions",
            "leave_records_result",
            "selected_backend_job_id",
            "selected_job_jd_id",
            "talent_pool_query",
            "talent_pool_selected_candidate_id",
            "talent_pool_candidate_table_signature",
            "workflow_selected_job",
            "workflow_selected_job_synced_id",
        ):
            self.assertNotIn(key, fake_streamlit.session_state)
        self.assertEqual(fake_streamlit.session_state.user["id"], 3)
        self.assertEqual(fake_streamlit.session_state.user["backend_id"], 3)
        self.assertEqual(fake_streamlit.session_state.role, "hr")
        self.assertNotIn("role", fake_streamlit.query_params)
        self.assertEqual(fake_streamlit.session_state.unrelated_preference, "keep-me")

    def test_logout_clears_user_state_and_stale_role_query(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import state

        class SessionState(dict):
            __getattr__ = dict.__getitem__
            __setattr__ = dict.__setitem__

        fake_streamlit = types.SimpleNamespace(
            session_state=SessionState(
                role="hr",
                role_label="HR",
                user={"id": 3, "name": "旧 HR", "role": "hr"},
                token="old-token",
                demo_mode=False,
                auth_mode="real",
                api_notice="登录成功",
                chat_messages=[{"role": "assistant", "content": "上一账号的对话"}],
                last_resume_upload_at="10:30:00",
                agent_pending_context={"candidateId": 42},
                selected_backend_job_id="19",
                selected_job_jd_id="JD-OLD",
                talent_pool_query="上一账号候选人",
                talent_pool_selected_candidate_id="42",
                workflow_active_view="面试安排",
            ),
            query_params={"role": "hr"},
        )

        with patch.object(state, "st", fake_streamlit):
            state.clear_current_user()

        self.assertEqual(fake_streamlit.session_state.user, {})
        self.assertEqual(fake_streamlit.session_state.token, "")
        self.assertEqual(fake_streamlit.session_state.auth_mode, "anonymous")
        self.assertEqual(fake_streamlit.session_state.role, "employee")
        self.assertEqual(fake_streamlit.session_state.role_label, "员工")
        self.assertNotIn("role", fake_streamlit.query_params)
        self.assertNotIn("chat_messages", fake_streamlit.session_state)
        self.assertNotIn("last_resume_upload_at", fake_streamlit.session_state)
        self.assertNotIn("agent_pending_context", fake_streamlit.session_state)
        self.assertNotIn("selected_backend_job_id", fake_streamlit.session_state)
        self.assertNotIn("selected_job_jd_id", fake_streamlit.session_state)
        self.assertNotIn("talent_pool_query", fake_streamlit.session_state)
        self.assertNotIn("talent_pool_selected_candidate_id", fake_streamlit.session_state)
        self.assertNotIn("workflow_active_view", fake_streamlit.session_state)

    def test_expiring_user_clears_selected_backend_job_id(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import state

        class SessionState(dict):
            __getattr__ = dict.__getitem__
            __setattr__ = dict.__setitem__

        fake_streamlit = types.SimpleNamespace(
            session_state=SessionState(
                role="hr",
                role_label="HR",
                user={"id": 3, "name": "旧 HR", "role": "hr"},
                token="expired-token",
                auth_mode="real",
                selected_backend_job_id="19",
                selected_job_jd_id="JD-OLD",
                talent_pool_selected_candidate_id="42",
            ),
            query_params={"role": "hr"},
        )

        with patch.object(state, "st", fake_streamlit):
            state.expire_current_user()

        self.assertNotIn("selected_backend_job_id", fake_streamlit.session_state)
        self.assertNotIn("selected_job_jd_id", fake_streamlit.session_state)
        self.assertNotIn("talent_pool_selected_candidate_id", fake_streamlit.session_state)
        self.assertEqual(fake_streamlit.session_state.auth_mode, "anonymous")
        self.assertIn("登录状态已失效", fake_streamlit.session_state.api_notice)

    def test_streamlit_start_script_has_port_fallback(self) -> None:
        source = (REPO_ROOT / "scripts" / "start_streamlit.cmd").read_text(encoding="utf-8")

        self.assertIn("START_PORT", source)
        self.assertIn("MAX_PORT", source)
        self.assertIn("netstat -ano", source)
        self.assertIn("--server.port %PORT%", source)

    def test_login_page_recovers_from_unknown_legacy_role(self) -> None:
        page_file = FRONTEND_DIR / "pages" / "1_Login.py"
        sys.path.insert(0, str(REPO_ROOT))
        sys.path.insert(0, str(FRONTEND_DIR))

        original_page_link = type(st.sidebar).page_link
        original_top_page_link = st.page_link
        try:
            type(st.sidebar).page_link = lambda self, *args, **kwargs: None
            st.page_link = lambda *args, **kwargs: None
            app = AppTest.from_file(str(page_file))
            app.session_state["role"] = "legacy_role"
            app.session_state["user"] = {"name": "旧用户", "department": "旧部门", "employee_id": "legacy"}
            app.run(timeout=30)
        finally:
            type(st.sidebar).page_link = original_page_link
            st.page_link = original_top_page_link

        self.assertEqual(len(app.exception), 0, f"{page_file.name} raised Streamlit exceptions: {app.exception}")
        self.assertEqual(app.session_state["role"], "employee")

    def test_login_success_routes_hr_to_workbench(self) -> None:
        page_file = FRONTEND_DIR / "pages" / "1_Login.py"
        sys.path.insert(0, str(REPO_ROOT))
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api, auth_api, cached_api
        from src import state

        login_result = api.ApiResult(
            {
                "ok": True,
                "message": "success",
                "data": {
                    "userId": 3,
                    "username": "hr",
                    "name": "李 HR",
                    "department": "人事部",
                    "role": "hr",
                    "token": "real-token",
                },
            }
        )
        switched_pages: list[str] = []
        original_switch_page = st.switch_page
        try:
            st.switch_page = switched_pages.append
            with patch.object(auth_api, "login_user", return_value=login_result), patch.object(
                cached_api,
                "cached_backend_health",
                return_value={"ok": True, "error": ""},
            ), patch.object(state, "component_html") as cookie_component:
                app = AppTest.from_file(str(page_file))
                app.run(timeout=30)
                account_input = next(item for item in app.text_input if item.label == "账号")
                password_input = next(item for item in app.text_input if item.label == "密码")
                login_button = next(item for item in app.button if item.label == "登录系统")
                account_input.set_value("hr")
                password_input.set_value("123456")
                login_button.click()
                app.run(timeout=30)
                app.run(timeout=30)
        finally:
            st.switch_page = original_switch_page

        self.assertEqual(len(app.exception), 0, f"{page_file.name} raised Streamlit exceptions: {app.exception}")
        self.assertEqual(switched_pages, ["app.py"])
        self.assertEqual(app.session_state["auth_mode"], "real")
        self.assertEqual(app.session_state["token"], "real-token")
        self.assertEqual(app.session_state["user"]["role"], "hr")
        cookie_component.assert_called_once()
        self.assertTrue(cookie_component.call_args.kwargs.get("height") == 0)

    def test_login_validation_marks_missing_password_and_preserves_account(self) -> None:
        page_file = FRONTEND_DIR / "pages" / "1_Login.py"
        sys.path.insert(0, str(REPO_ROOT))
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import auth_api, cached_api

        with patch.object(auth_api, "login_user") as login_mock, patch.object(
            cached_api,
            "cached_backend_health",
            return_value={"ok": True, "error": ""},
        ):
            app = AppTest.from_file(str(page_file))
            app.run(timeout=30)
            account_input = next(item for item in app.text_input if item.label == "账号")
            login_button = next(item for item in app.button if item.label == "登录系统")
            account_input.set_value("hr")
            login_button.click()
            app.run(timeout=30)

        self.assertEqual(len(app.exception), 0, f"{page_file.name} raised Streamlit exceptions: {app.exception}")
        rendered_markdown = "\n".join(str(element.value) for element in app.markdown)
        self.assertIn("请输入密码。", rendered_markdown)
        self.assertNotIn("请输入账号。", rendered_markdown)
        self.assertEqual(
            [item.label for item in app.text_input],
            ["账号", "密码（错误：请输入密码）"],
        )
        self.assertEqual(app.session_state["login_account"], "hr")
        login_mock.assert_not_called()

    def test_login_validation_exposes_all_field_errors_in_input_labels(self) -> None:
        page_file = FRONTEND_DIR / "pages" / "1_Login.py"
        sys.path.insert(0, str(REPO_ROOT))
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import auth_api, cached_api

        with patch.object(auth_api, "login_user") as login_mock, patch.object(
            cached_api,
            "cached_backend_health",
            return_value={"ok": True, "error": ""},
        ):
            app = AppTest.from_file(str(page_file))
            app.run(timeout=30)
            next(item for item in app.button if item.label == "登录系统").click()
            app.run(timeout=30)

        self.assertEqual(len(app.exception), 0, f"{page_file.name} raised Streamlit exceptions: {app.exception}")
        self.assertEqual(
            [item.label for item in app.text_input],
            ["账号（错误：请输入账号）", "密码（错误：请输入密码）"],
        )
        rendered_markdown = "\n".join(str(element.value) for element in app.markdown)
        self.assertIn("请输入账号。", rendered_markdown)
        self.assertIn("请输入密码。", rendered_markdown)
        login_mock.assert_not_called()

    def test_login_business_failure_preserves_account_and_clears_password(self) -> None:
        page_file = FRONTEND_DIR / "pages" / "1_Login.py"
        sys.path.insert(0, str(REPO_ROOT))
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api, auth_api, cached_api

        failed = api.ApiResult(
            {
                "ok": False,
                "message": "用户名或密码错误",
                "data": None,
                "error_type": "business_error",
            }
        )
        with patch.object(auth_api, "login_user", return_value=failed) as login_mock, patch.object(
            cached_api,
            "cached_backend_health",
            return_value={"ok": True, "error": ""},
        ):
            app = AppTest.from_file(str(page_file))
            app.run(timeout=30)
            next(item for item in app.text_input if item.label == "账号").set_value("hr")
            next(item for item in app.text_input if item.label == "密码").set_value("wrong-password")
            next(item for item in app.button if item.label == "登录系统").click()
            app.run(timeout=30)

        self.assertEqual(len(app.exception), 0, f"{page_file.name} raised Streamlit exceptions: {app.exception}")
        self.assertEqual(app.session_state["login_account"], "hr")
        self.assertEqual(app.session_state["login_password"], "")
        self.assertIn("账号或密码不正确", app.session_state["api_notice"])
        self.assertIn("联系系统管理员", app.session_state["api_notice"])
        login_mock.assert_called_once_with("hr", "wrong-password")

    def test_login_service_failure_preserves_credentials_for_retry(self) -> None:
        page_file = FRONTEND_DIR / "pages" / "1_Login.py"
        sys.path.insert(0, str(REPO_ROOT))
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api, auth_api, cached_api

        failed = api.ApiResult(
            {
                "ok": False,
                "message": "后端服务不可用",
                "data": None,
                "error_type": "connection_error",
            }
        )
        with patch.object(auth_api, "login_user", return_value=failed), patch.object(
            cached_api,
            "cached_backend_health",
            return_value={"ok": False, "error": "connection failed"},
        ):
            app = AppTest.from_file(str(page_file))
            app.run(timeout=30)
            next(item for item in app.text_input if item.label == "账号").set_value("hr")
            next(item for item in app.text_input if item.label == "密码").set_value("123456")
            next(item for item in app.button if item.label == "登录系统").click()
            app.run(timeout=30)

        self.assertEqual(len(app.exception), 0, f"{page_file.name} raised Streamlit exceptions: {app.exception}")
        self.assertEqual(app.session_state["login_account"], "hr")
        self.assertEqual(app.session_state["login_password"], "123456")
        self.assertIn("刷新服务状态后重试", app.session_state["api_notice"])
        self.assertIn("联系系统管理员", app.session_state["api_notice"])

    def test_login_health_refresh_uses_the_incremented_cache_nonce(self) -> None:
        page_file = FRONTEND_DIR / "pages" / "1_Login.py"
        sys.path.insert(0, str(REPO_ROOT))
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import cached_api

        with patch.object(
            cached_api,
            "cached_backend_health",
            side_effect=[
                {"ok": False, "error": "connection failed"},
                {"ok": True, "error": ""},
            ],
        ) as health_mock:
            app = AppTest.from_file(str(page_file))
            app.run(timeout=30)
            next(item for item in app.button if item.label == "刷新").click()
            app.run(timeout=30)

        self.assertEqual(len(app.exception), 0, f"{page_file.name} raised Streamlit exceptions: {app.exception}")
        self.assertEqual(health_mock.call_args_list, [call(0), call(1)])
        rendered_markdown = "\n".join(str(element.value) for element in app.markdown)
        self.assertIn("登录服务正常", rendered_markdown)

    def test_workbench_auxiliary_card_labels_are_removed(self) -> None:
        source = (FRONTEND_DIR / "app.py").read_text(encoding="utf-8")
        forbidden_labels = {
            "简历接收目标",
            "近期候选人动态",
            "岗位匹配</span><span>智能筛选",
            "截至 09/26",
            "本周简历",
            "处理队列",
            "待安排面试",
            "推进趋势",
            "月度",
            "年度",
            "候选人总量",
            "推荐人选",
            "待确认面试",
            "Target inbound goal",
            "Recent candidate history",
            "Welcome Back",
            "JD Match",
            "Weekly resumes",
            "Action queue",
            "Interview pending",
            "Monthly",
            "Annually",
        }

        for label in forbidden_labels:
            self.assertNotIn(label, source)

    def test_workbench_uses_real_recruitment_dashboard(self) -> None:
        source = (FRONTEND_DIR / "app.py").read_text(encoding="utf-8")

        self.assertIn("from src.cached_api import cached_recruitment_dashboard", source)
        self.assertIn('require_authenticated_user({"hr", "manager", "admin"})', source)
        self.assertIn("cached_recruitment_dashboard(", source)
        self.assertIn('"查看岗位、候选人、简历筛选及面试安排的整体情况"', source)
        self.assertIn('section_header("招聘流程推进",', source)
        self.assertIn('section_header("候选人评分分布",', source)
        self.assertIn('section_header("候选人处理状态",', source)
        self.assertIn('bump_cache_nonce("recruitment_dashboard")', source)
        self.assertIn('st.container(key="workbench_metrics")', source)
        self.assertIn('st.spinner("正在加载招聘概览……")', source)
        self.assertIn('st.toast("招聘概览已更新。")', source)
        self.assertIn('请点击“刷新数据”重试', source)
        self.assertIn('st.column_config.ProgressColumn(', source)
        self.assertIn('if not dashboard["candidateCount"]:', source)
        self.assertIn('st.page_link(', source)
        self.assertIn('"pages/4_File_Upload.py"', source)
        self.assertNotIn("src.mock_data", source)
        self.assertNotIn("filter_candidates", source)
        self.assertNotIn("secondary_cols", source)
        self.assertNotIn("st.divider()", source)
        self.assertNotIn("fallback", source.lower())

    def test_workbench_chart_labels_and_mobile_metrics_remain_readable(self) -> None:
        app_source = (FRONTEND_DIR / "app.py").read_text(encoding="utf-8")
        css_source = (FRONTEND_DIR / "src" / "styles.py").read_text(encoding="utf-8")

        self.assertIn('labels = ["候选人总数", "完成解析", "进入推荐", "进入面试"]', app_source)
        self.assertIn('labels = ["高分<br>80～100", "中分<br>60～79", "低分<br>0～59"]', app_source)
        self.assertIn('orientation="h"', app_source)
        self.assertIn("cliponaxis=False", app_source)
        self.assertIn('rangemode="tozero"', app_source)
        self.assertIn('tickformat="d"', app_source)
        self.assertIn('dragmode=False', app_source)
        self.assertIn('"staticPlot": True', app_source)
        self.assertEqual(app_source.count("config=_CHART_CONFIG"), 2)
        self.assertIn('.st-key-workbench_metrics [data-testid="stHorizontalBlock"]', css_source)
        self.assertIn("flex-wrap: wrap", css_source)
        self.assertIn("width: calc(50% - var(--space-xs)) !important", css_source)

    def test_workbench_chart_colors_follow_design_system(self) -> None:
        source = (FRONTEND_DIR / "app.py").read_text(encoding="utf-8")
        design_source = (REPO_ROOT / "DESIGN.md").read_text(encoding="utf-8")
        expected_colors = {
            "ink_secondary": ("ink-muted", "#6b7280"),
            "primary": ("action-green", "#2f7d5a"),
            "line": ("line", "#e5e7eb"),
        }

        for chart_key, (design_token, color) in expected_colors.items():
            self.assertIn(f'{design_token}: "{color}"', design_source)
            self.assertIn(f'"{chart_key}": "{color}"', source)
            if chart_key != "line":
                self.assertIn(f'_CHART_COLORS["{chart_key}"]', source)

        for chart_color in ("#5ca47d", "#8ac3a4", "#b9ddc8", "#e3a23b", "#c96a6a"):
            self.assertIn(chart_color, source)

        for legacy_color in ("#46534c", "#16734d", "#a96612", "#dce3df", "#eef2f0"):
            self.assertNotIn(legacy_color, source)

    def test_workbench_renders_dashboard_summary_without_streamlit_exceptions(self) -> None:
        sys.path.insert(0, str(REPO_ROOT))
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api, cached_api

        dashboard_result = api.ApiResult(
            {
                "ok": True,
                "message": "success",
                "dataSource": "backend",
                "data": {
                    "jobCount": 4,
                    "candidateCount": 10,
                    "recommendedCount": 4,
                    "pendingReviewCount": 3,
                    "notRecommendedCount": 3,
                    "interviewCount": 2,
                    "averageScore": 78.6,
                    "scoreDistribution": {"high": 3, "middle": 5, "low": 2},
                },
            }
        )
        with patch.object(cached_api, "cached_recruitment_dashboard", return_value=dashboard_result):
            app = AppTest.from_file(str(FRONTEND_DIR / "app.py"))
            app.session_state["user"] = {
                "id": 3,
                "backend_id": 3,
                "name": "测试 HR",
                "department": "人力资源部",
                "role": "hr",
            }
            app.session_state["role"] = "hr"
            app.session_state["role_label"] = "HR"
            app.session_state["token"] = "real-token"
            app.session_state["auth_mode"] = "real"
            app.run(timeout=30)

        self.assertEqual(len(app.exception), 0, f"Workbench raised exceptions: {app.exception}")
        self.assertEqual(
            [metric.label for metric in app.metric],
            ["岗位数量", "候选人数", "推荐人数", "面试人数"],
        )
        self.assertEqual(len(app.dataframe), 1)

    def test_workbench_refresh_uses_incremented_cache_nonce(self) -> None:
        sys.path.insert(0, str(REPO_ROOT))
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import api, cached_api

        dashboard_result = api.ApiResult(
            {
                "ok": True,
                "message": "success",
                "dataSource": "backend",
                "data": {
                    "jobCount": 2,
                    "candidateCount": 3,
                    "recommendedCount": 1,
                    "pendingReviewCount": 1,
                    "notRecommendedCount": 1,
                    "interviewCount": 1,
                    "averageScore": 76.0,
                    "scoreDistribution": {"high": 1, "middle": 2, "low": 0},
                },
            }
        )
        with patch.object(
            cached_api,
            "cached_recruitment_dashboard",
            side_effect=[dashboard_result, dashboard_result],
        ) as dashboard_mock:
            app = AppTest.from_file(str(FRONTEND_DIR / "app.py"))
            app.session_state["user"] = {
                "id": 3,
                "backend_id": 3,
                "name": "测试 HR",
                "department": "人力资源部",
                "role": "hr",
            }
            app.session_state["role"] = "hr"
            app.session_state["role_label"] = "HR"
            app.session_state["token"] = "real-token"
            app.session_state["auth_mode"] = "real"
            app.run(timeout=30)
            next(item for item in app.button if item.label == "刷新数据").click()
            app.run(timeout=30)

        self.assertEqual(len(app.exception), 0, f"Workbench raised exceptions: {app.exception}")
        self.assertEqual([item.args[1] for item in dashboard_mock.call_args_list], [0, 1])

    def test_workbench_does_not_render_quick_actions(self) -> None:
        source = (FRONTEND_DIR / "app.py").read_text(encoding="utf-8")

        self.assertNotIn("WORKBENCH_ACTIONS", source)
        self.assertNotIn('st.switch_page(action["page"])', source)
        for label in ("接收简历", "评分与面试", "岗位管理"):
            self.assertNotIn(label, source)

    def test_filter_candidates_combines_search_position_and_status(self) -> None:
        sys.path.insert(0, str(REPO_ROOT))
        sys.path.insert(0, str(FRONTEND_DIR))

        from src.workbench import filter_candidates

        rows = filter_candidates(
            [
                {"name": "张明", "position": "Java 后端实习生", "school": "武汉大学", "skills": "Spring Boot", "status": "待面试"},
                {"name": "李佳", "position": "前端开发实习生", "school": "华科", "skills": "Vue3", "status": "待 HR 确认"},
            ],
            query="spring",
            position="Java 后端实习生",
            status="待面试",
        )

        self.assertEqual([item["name"] for item in rows], ["张明"])
        self.assertEqual(
            filter_candidates(rows, query="", position="全部岗位", status="全部状态"),
            rows,
        )

    def test_talent_pool_filters_and_sorts_real_candidate_rows(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src.workbench import filter_talent_pool_candidates

        rows = [
            {
                "候选人": "张明",
                "目标岗位": "Java 后端实习生",
                "综合评分": 88.0,
                "匹配等级": "高匹配",
                "推荐结论": "建议面试",
                "推荐摘要": "Spring Boot 项目经验完整",
            },
            {
                "候选人": "李佳",
                "目标岗位": "前端开发实习生",
                "综合评分": 72.0,
                "匹配等级": "中匹配",
                "推荐结论": "待人工复核",
                "推荐摘要": "Vue 项目经验",
            },
            {
                "候选人": "王晨",
                "目标岗位": "Java 后端实习生",
                "综合评分": None,
                "匹配等级": "未评分",
                "推荐结论": "未评分",
                "推荐摘要": "等待评分",
            },
        ]

        filtered = filter_talent_pool_candidates(
            rows,
            query="spring",
            position="Java 后端实习生",
            score_range=(80, 100),
            match_level="高匹配",
            recommendation="建议面试",
        )
        self.assertEqual([row["候选人"] for row in filtered], ["张明"])
        self.assertEqual(
            [row["候选人"] for row in filter_talent_pool_candidates(rows, sort_by="评分从低到高")],
            ["李佳", "张明", "王晨"],
        )

    def test_talent_pool_labels_disambiguate_only_duplicate_names(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src.workbench import talent_pool_candidate_labels

        rows = [
            {"候选人ID": 7, "候选人": "陈亦安"},
            {"候选人ID": 12, "候选人": "陈亦安"},
            {"候选人ID": 9, "候选人": "许知远"},
        ]

        self.assertEqual(
            talent_pool_candidate_labels(rows),
            ["陈亦安（ID 7）", "陈亦安（ID 12）", "许知远"],
        )

    def test_duplicate_candidate_name_keys_are_case_insensitive(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src.workbench import duplicate_candidate_name_keys

        rows = [
            {"候选人ID": 7, "候选人": "Chen Yi"},
            {"候选人ID": 12, "候选人": " chen yi "},
            {"候选人ID": 9, "候选人": "许知远"},
            {"候选人ID": 10, "候选人": ""},
        ]

        self.assertEqual(duplicate_candidate_name_keys(rows), {"chen yi"})

    def test_talent_pool_page_uses_real_cross_job_data_and_row_selection(self) -> None:
        source = (FRONTEND_DIR / "pages" / "8_Talent_Pool.py").read_text(encoding="utf-8")

        self.assertIn('require_authenticated_user({"hr", "admin"})', source)
        self.assertIn("cached_backend_jobs", source)
        self.assertIn("cached_talent_pool_candidates", source)
        self.assertIn("cached_candidate_evaluation_detail", source)
        self.assertIn('pool_result.get("partialFailures")', source)
        self.assertIn('pool_result.get("loadedJobCount")', source)
        self.assertIn("当前目录已展示其余", source)
        self.assertIn("filter_talent_pool_candidates", source)
        self.assertIn("talent_pool_candidate_labels(candidate_rows)", source)
        self.assertIn('score_range = st.slider(\n    "评分区间"', source)
        self.assertIn("min_value=0", source)
        self.assertIn("max_value=100", source)
        self.assertIn("step=5", source)
        self.assertIn("recommendation_col, sort_col, clear_col = st.columns", source)
        self.assertNotIn("score_col, recommendation_col, sort_col, clear_col", source)
        self.assertNotIn("with st.container(border=True):", source)
        self.assertIn(
            'bump_cache_nonce("backend_jobs", "talent_pool", "candidate_evaluation_detail")',
            source,
        )
        self.assertIn('SELECTED_CANDIDATE_KEY = "talent_pool_selected_candidate_id"', source)
        self.assertIn("selected_candidate_from(filtered_rows)", source)
        self.assertIn("sync_candidate_table_selection(filtered_rows, selected_candidate)", source)
        self.assertIn("on_select=partial(remember_candidate_selection, filtered_rows)", source)
        self.assertIn("height=candidate_table_height(len(table_rows))", source)
        self.assertIn('section_header("候选人详情", detail_meta)', source)
        self.assertIn('with st.spinner("正在汇总候选人……"):', source)
        self.assertIn('"重新加载详情"', source)
        self.assertIn('st.caption("暂无评分维度明细。")', source)
        self.assertNotIn("st.divider()", source)
        self.assertIn('selection_mode="single-row"', source)
        self.assertNotIn("src.mock_data", source)
        self.assertNotIn("fallback", source.lower())

    def test_talent_pool_page_preserves_selection_by_candidate_id(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import cached_api
        from src.api_client import ApiResult

        jobs_result = ApiResult({
            "ok": True,
            "message": "success",
            "data": [{"backend_id": 17, "job_name": "前端开发实习生"}],
        })
        candidate_rows = [
            {
                "候选人ID": 1,
                "候选人": "张明",
                "目标岗位": "Java 后端实习生",
                "综合评分": 88.0,
                "匹配等级": "高匹配",
                "推荐结论": "建议面试",
                "推荐摘要": "Spring Boot 项目经验完整",
            },
            {
                "候选人ID": 2,
                "候选人": "李佳",
                "目标岗位": "前端开发实习生",
                "综合评分": 82.0,
                "匹配等级": "高匹配",
                "推荐结论": "建议面试",
                "推荐摘要": "Vue 项目经验完整",
            },
        ]
        pool_result = ApiResult({"ok": True, "message": "success", "data": candidate_rows})
        detail_result = ApiResult({
            "ok": True,
            "message": "success",
            "data": {
                "candidateName": "李佳",
                "jobTitle": "前端开发实习生",
                "phone": "-",
                "email": "-",
                "skills": ["Vue"],
                "education": [],
                "projects": [],
                "internships": [],
                "finalScore": 82.0,
                "matchLevel": "高匹配",
                "screeningStatus": "建议面试",
                "recommendationSummary": "Vue 项目经验完整",
                "risks": [],
                "scoreItems": [],
            },
        })

        original_page_link = type(st.sidebar).page_link
        original_top_page_link = st.page_link
        detail_mock = Mock(return_value=detail_result)
        st.cache_data.clear()
        try:
            type(st.sidebar).page_link = lambda self, *args, **kwargs: None
            st.page_link = lambda *args, **kwargs: None
            with patch.object(cached_api, "cached_backend_jobs", return_value=jobs_result), patch.object(
                cached_api,
                "cached_talent_pool_candidates",
                return_value=pool_result,
            ), patch.object(
                cached_api,
                "cached_candidate_evaluation_detail",
                detail_mock,
            ):
                app = AppTest.from_file(str(FRONTEND_DIR / "pages" / "8_Talent_Pool.py"))
                app.session_state["user"] = {
                    "id": 3,
                    "backend_id": 3,
                    "name": "HR",
                    "employee_id": "3",
                    "role": "hr",
                }
                app.session_state["auth_mode"] = "real"
                app.session_state["token"] = "test-token"
                app.session_state["talent_pool_selected_candidate_id"] = "2"
                app.run(timeout=30)

                self.assertEqual(len(app.exception), 0, f"Talent pool page raised exceptions: {app.exception}")
                self.assertEqual(app.session_state["talent_pool_selected_candidate_id"], "2")
                self.assertEqual(next(element.value for element in app.subheader), "李佳")
                self.assertEqual(detail_mock.call_args.args[0], 2)
                captions = [element.value for element in app.caption]
                self.assertIn("当前无已记录的风险提示。", captions)
                self.assertIn("暂无评分维度明细。", captions)

                search_input = next(element for element in app.text_input if element.label == "搜索候选人")
                search_input.set_value("张明")
                app.run(timeout=30)

                self.assertEqual(len(app.exception), 0, f"Talent pool filter raised exceptions: {app.exception}")
                self.assertNotIn("talent_pool_selected_candidate_id", app.session_state)
                self.assertIn(
                    "在候选人列表中选择一名候选人，即可查看完整画像和评分依据。",
                    [element.value for element in app.info],
                )
        finally:
            type(st.sidebar).page_link = original_page_link
            st.page_link = original_top_page_link

    def test_talent_pool_page_distinguishes_empty_and_api_error_states(self) -> None:
        sys.path.insert(0, str(FRONTEND_DIR))
        from src import cached_api
        from src.api_client import ApiResult

        jobs_result = ApiResult({
            "ok": True,
            "message": "success",
            "data": [
                {"backend_id": 17, "job_name": "前端开发实习生"},
                {"backend_id": 18, "job_name": "后端开发实习生"},
            ],
        })
        states = [
            (
                ApiResult({"ok": True, "message": "success", "data": []}),
                "info",
                "人才储备池中暂无候选人。上传并解析简历后，候选人会自动进入这里。",
            ),
            (
                ApiResult({
                    "ok": False,
                    "message": "人才储备池接口暂不可用。",
                    "data": None,
                    "error_type": "backend_error",
                }),
                "error",
                "人才储备池接口暂不可用。",
            ),
            (
                ApiResult({
                    "ok": True,
                    "message": "人才储备池部分加载成功",
                    "data": [],
                    "loadedJobCount": 1,
                    "requestedJobCount": 2,
                    "partialFailures": [
                        {
                            "jobId": 18,
                            "message": "岗位候选人加载失败",
                            "statusCode": 500,
                        }
                    ],
                }),
                "warning",
                "1 个岗位候选人加载失败：后端开发实习生。当前目录已展示其余 1 个岗位的真实数据，请刷新重试。",
            ),
        ]

        original_page_link = type(st.sidebar).page_link
        original_top_page_link = st.page_link
        st.cache_data.clear()
        try:
            type(st.sidebar).page_link = lambda self, *args, **kwargs: None
            st.page_link = lambda *args, **kwargs: None
            for pool_result, element_type, expected_message in states:
                with self.subTest(element_type=element_type), patch.object(
                    cached_api,
                    "cached_backend_jobs",
                    return_value=jobs_result,
                ), patch.object(
                    cached_api,
                    "cached_talent_pool_candidates",
                    return_value=pool_result,
                ):
                    app = AppTest.from_file(str(FRONTEND_DIR / "pages" / "8_Talent_Pool.py"))
                    app.session_state["user"] = {
                        "id": 3,
                        "backend_id": 3,
                        "name": "HR",
                        "employee_id": "3",
                        "role": "hr",
                    }
                    app.session_state["auth_mode"] = "real"
                    app.session_state["token"] = "test-token"
                    app.run(timeout=30)

                    self.assertEqual(len(app.exception), 0, f"Talent pool state raised: {app.exception}")
                    messages = [element.value for element in getattr(app, element_type)]
                    self.assertIn(expected_message, messages)
                    if element_type == "warning":
                        self.assertIn(
                            "已成功加载的岗位中暂无候选人；仍有岗位数据未加载，请刷新后再确认人才储备池。",
                            [element.value for element in app.info],
                        )
        finally:
            type(st.sidebar).page_link = original_page_link
            st.page_link = original_top_page_link

    def test_streamlit_app_starts(self) -> None:
        port = _free_port()
        env = {**os.environ, "PYTHONPATH": _pythonpath()}
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                str(FRONTEND_DIR / "app.py"),
                "--server.address",
                "127.0.0.1",
                "--server.port",
                str(port),
                "--server.headless",
                "true",
                "--browser.gatherUsageStats",
                "false",
            ],
            cwd=REPO_ROOT,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

        try:
            _wait_for_http_ok(f"http://127.0.0.1:{port}/")
            self.assertIsNone(process.poll(), "Streamlit process exited during startup")
        finally:
            process.terminate()
            try:
                stdout, stderr = process.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                stdout, stderr = process.communicate(timeout=10)

        self.assertIn(
            process.returncode,
            (0, -15, 1),
            "Unexpected Streamlit shutdown status.\n"
            f"stdout:\n{stdout[-1000:]}\n"
            f"stderr:\n{stderr[-1000:]}",
        )

    def _assert_page_smoke(self, page_file: Path) -> None:
        self.assertTrue(page_file.exists(), f"Missing expected Streamlit page: {page_file}")
        sys.path.insert(0, str(REPO_ROOT))
        sys.path.insert(0, str(FRONTEND_DIR))

        original_page_link = type(st.sidebar).page_link
        original_top_page_link = st.page_link
        original_switch_page = st.switch_page
        try:
            # AppTest executes a page without Streamlit's multipage registry. The real app
            # still uses switch_page; these shims keep CI focused on import/runtime errors.
            type(st.sidebar).page_link = lambda self, *args, **kwargs: None
            st.page_link = lambda *args, **kwargs: None
            st.switch_page = lambda *args, **kwargs: None
            app = AppTest.from_file(str(page_file))
            app.run(timeout=30)
        finally:
            type(st.sidebar).page_link = original_page_link
            st.page_link = original_top_page_link
            st.cache_data.clear()
            st.switch_page = original_switch_page

        self.assertEqual(len(app.exception), 0, f"{page_file.name} raised Streamlit exceptions: {app.exception}")


def _build_page_smoke_test(page_file: Path):
    def test(self: FrontendCITest) -> None:
        self._assert_page_smoke(page_file)

    return test


for page_id, page_path in PAGE_CASES:
    setattr(FrontendCITest, f"test_page_smoke_{page_id}", _build_page_smoke_test(page_path))
