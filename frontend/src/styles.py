from __future__ import annotations

import html
from textwrap import dedent

import streamlit as st

from src.config import APP_TITLE


def apply_global_styles() -> None:
    st.set_option("client.toolbarMode", "minimal")
    st.markdown(
        """
        <style>
        :root {
            --app-bg: #f6f8fa;
            --surface: #ffffff;
            --surface-subtle: #f3f4f6;
            --surface-selected: #eaf5ef;
            --sidebar-surface: #ffffff;
            --login-brand-surface: #123c32;
            --ink: #1f2937;
            --ink-secondary: #374151;
            --muted: #6b7280;
            --line: #e5e7eb;
            --line-strong: #d1d5db;
            --primary: #2f7d5a;
            --primary-hover: #256b4d;
            --primary-soft: #eaf5ef;
            --info: #2f6fad;
            --warning: #d97706;
            --danger: #dc2626;
            --success: #2f7d5a;
            --radius-control: 8px;
            --radius-panel: 8px;
            --radius-pill: 999px;
            --control-height: 40px;
            --touch-target: 44px;
            --space-xs: 6px;
            --space-sm: 8px;
            --space-md: 12px;
            --space-lg: 18px;
            --space-xl: 24px;
            --text-meta: 11px;
            --text-label: 12px;
            --text-navigation: 14px;
            --text-body: 14px;
            --text-subheading: 18px;
            --text-heading-mobile: 28px;
            --text-heading: 34px;
            --focus-ring: 0 0 0 3px rgba(47, 125, 90, .2);
            --shadow-floating: 0 4px 8px rgba(24, 33, 29, .09);
        }

        html,
        body,
        [class*="css"] {
            color: var(--ink);
            font-family: "HarmonyOS Sans SC", "PingFang SC", "Microsoft YaHei", sans-serif;
            font-size: var(--text-body);
            line-height: 1.6;
            letter-spacing: 0;
        }

        .stApp,
        .stApp p,
        .stApp h1,
        .stApp h2,
        .stApp h3,
        .stApp h4,
        .stApp h5,
        .stApp h6,
        .stApp label,
        .stApp button,
        .stApp input,
        .stApp textarea,
        .stApp select {
            font-family: "HarmonyOS Sans SC", "PingFang SC", "Microsoft YaHei", sans-serif;
            letter-spacing: 0;
        }

        body,
        .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"] {
            background: var(--app-bg);
        }

        .block-container {
            max-width: 1440px;
            padding: 28px 32px 48px;
        }

        [data-testid="stDecoration"],
        [data-testid="stStatusWidget"],
        [data-testid="stDeployButton"],
        #MainMenu {
            display: none !important;
            visibility: hidden !important;
        }

        div[data-testid="stSidebarNav"] {
            display: none !important;
            visibility: hidden !important;
        }

        [data-testid="stSidebar"] {
            width: 248px !important;
            min-width: 248px !important;
            background: var(--sidebar-surface);
            border-right: 1px solid var(--line);
        }

        [data-testid="stSidebar"] > div:first-child {
            width: 248px !important;
            padding-top: 16px;
        }

        [data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
            gap: 0 !important;
        }

        .sidebar-brand {
            display: flex;
            min-width: 0;
            align-items: center;
            gap: var(--space-sm);
            margin: 0 2px var(--space-lg);
        }

        .sidebar-brand-mark {
            display: inline-flex;
            width: 30px;
            height: 30px;
            align-items: center;
            justify-content: center;
            border-radius: var(--radius-control);
            background: var(--primary);
            color: var(--surface);
            font-size: var(--text-body);
            font-weight: 800;
        }

        .sidebar-brand-name {
            color: var(--ink);
            font-size: var(--text-subheading);
            font-weight: 750;
            line-height: 1.2;
            overflow-wrap: anywhere;
        }

        .sidebar-brand-meta {
            margin-top: 2px;
            color: var(--muted);
            font-size: var(--text-meta);
            line-height: 1.3;
        }

        .sidebar-account {
            margin-bottom: var(--space-md);
            padding: 10px 12px;
            border: 1px solid var(--line);
            border-radius: var(--radius-panel);
            background: var(--surface);
        }

        .sidebar-kicker,
        .sidebar-section-label {
            color: var(--muted);
            font-size: var(--text-label);
            font-weight: 700;
        }

        .sidebar-section-label {
            margin: 0 2px;
            padding: var(--space-md) 0 4px;
        }

        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"]:has(.sidebar-section-label) {
            margin-bottom: 0 !important;
        }

        .sidebar-account-name {
            margin-top: 4px;
            color: var(--ink);
            font-size: var(--text-body);
            font-weight: 750;
            line-height: 1.35;
            overflow-wrap: anywhere;
        }

        .sidebar-account-meta {
            margin-top: 2px;
            color: var(--muted);
            font-size: var(--text-label);
            line-height: 1.45;
            overflow-wrap: anywhere;
        }

        [data-testid="stSidebar"] .stButton > button {
            position: relative;
            min-height: 42px;
            justify-content: flex-start;
            border-color: transparent;
            border-radius: var(--radius-control);
            background: transparent;
            color: var(--ink-secondary);
            font-size: var(--text-navigation);
            font-weight: 600;
        }

        [data-testid="stSidebar"] .stButton {
            margin-bottom: 4px;
        }

        [data-testid="stSidebar"] .stButton > button:hover {
            border-color: transparent;
            background: var(--surface-subtle);
            color: var(--ink);
        }

        [data-testid="stSidebar"] .stButton > button[kind="primary"] {
            border-color: transparent;
            background: var(--surface-selected);
            color: var(--primary-hover);
            font-weight: 700;
            box-shadow: none;
        }

        [data-testid="stSidebar"] .stButton > button[kind="primary"]::before {
            position: absolute;
            top: 8px;
            bottom: 8px;
            left: 0;
            width: 3px;
            border-radius: 0 3px 3px 0;
            background: var(--primary);
            content: "";
        }

        .st-key-sidebar_logout button:hover {
            border-color: rgba(189, 64, 56, .28) !important;
            background: rgba(189, 64, 56, .08) !important;
            color: var(--danger) !important;
        }

        h1,
        h2,
        h3,
        h4,
        h5,
        h6,
        p {
            letter-spacing: 0;
        }

        h1,
        h2,
        h3 {
            color: var(--ink);
            text-wrap: balance;
        }

        p {
            text-wrap: pretty;
        }

        .page-header {
            margin: 0 0 var(--space-lg);
            padding: 0 0 14px;
            border-bottom: 1px solid var(--line);
        }

        h1.page-title {
            margin: 0;
            color: var(--ink);
            font-size: var(--text-heading) !important;
            font-weight: 700 !important;
            line-height: 1.25 !important;
        }

        p.page-subtitle {
            max-width: 72ch;
            margin: var(--space-xs) 0 0;
            color: var(--muted);
            font-size: var(--text-body) !important;
            line-height: 1.6 !important;
            overflow-wrap: anywhere;
        }

        .recruitment-flow {
            display: grid;
            grid-template-columns: repeat(3, minmax(150px, 1fr));
            gap: var(--space-lg);
            margin: calc(-1 * var(--space-xs)) 0 var(--space-xl);
            padding: 0;
            overflow-x: auto;
            border-bottom: 1px solid var(--line);
            list-style: none;
        }

        .recruitment-flow-step {
            display: flex;
            min-width: 150px;
            align-items: center;
            gap: var(--space-sm);
            padding: 0 0 var(--space-md);
            border-bottom: 2px solid transparent;
            color: var(--muted);
            font-size: var(--text-navigation);
            font-weight: 700;
            white-space: nowrap;
        }

        .recruitment-flow-index {
            display: inline-flex;
            width: 24px;
            height: 24px;
            flex: 0 0 24px;
            align-items: center;
            justify-content: center;
            border: 1px solid var(--line-strong);
            border-radius: 50%;
            background: var(--surface);
            color: var(--muted);
            font-size: var(--text-label);
        }

        .recruitment-flow-step.is-complete {
            color: var(--ink-secondary);
        }

        .recruitment-flow-step.is-complete .recruitment-flow-index {
            border-color: var(--line-strong);
            background: var(--primary-soft);
            color: var(--primary-hover);
        }

        .recruitment-flow-step.is-active {
            border-bottom-color: var(--primary);
            color: var(--primary-hover);
        }

        .recruitment-flow-step.is-active .recruitment-flow-index {
            border-color: var(--primary);
            background: var(--primary);
            color: var(--surface);
        }

        .step-row {
            margin-bottom: var(--space-sm);
            padding: var(--space-sm) var(--space-md);
            border: 1px solid var(--line);
            border-radius: var(--radius-control);
            background: var(--surface-subtle);
            color: var(--ink-secondary);
            font-size: var(--text-navigation);
            overflow-wrap: anywhere;
        }

        div[data-testid="stMetric"] {
            min-height: 108px;
            padding: 14px 16px;
            border: 1px solid var(--line);
            border-radius: var(--radius-panel);
            background: var(--surface);
            box-shadow: none;
        }

        div[data-testid="stMetric"] label {
            color: var(--muted);
            font-size: var(--text-body);
            font-weight: 650;
        }

        div[data-testid="stMetricValue"] {
            color: var(--ink);
            font-weight: 750;
            font-variant-numeric: tabular-nums;
        }

        div[data-testid="stMetricDelta"] {
            color: var(--muted);
            font-size: var(--text-label);
            font-weight: 500;
        }

        .st-key-workbench_metrics {
            margin-bottom: var(--space-sm);
        }

        .st-key-workbench_metrics div[data-testid="stMetricValue"] {
            color: var(--primary);
            font-size: 28px;
        }

        .st-key-workbench_metrics div[data-testid="stMetricDelta"] svg {
            display: none;
        }

        .st-key-workbench_metrics div[data-testid="stMetricDelta"] {
            padding: 0 !important;
            border-radius: 0 !important;
            background: transparent !important;
        }

        .stTabs [data-baseweb="tab-list"] {
            width: 100%;
            gap: var(--space-xl);
            padding: 0;
            overflow-x: auto;
            border-bottom: 1px solid var(--line);
            background: transparent;
            scrollbar-width: thin;
        }

        .stTabs [data-baseweb="tab"] {
            height: 42px;
            padding: 0 2px;
            border-radius: 0;
            color: var(--muted);
            font-weight: 650;
            transition: color 160ms ease-out, box-shadow 160ms ease-out;
        }

        .stTabs [data-baseweb="tab"]:hover {
            color: var(--ink);
        }

        .stTabs [aria-selected="true"] {
            color: var(--primary-hover);
            box-shadow: inset 0 -2px 0 var(--primary);
        }

        div[data-testid="stDataFrame"] {
            overflow: hidden;
            border: 1px solid var(--line);
            border-radius: var(--radius-panel);
            background: var(--surface);
            box-shadow: none;
            font-variant-numeric: tabular-nums;
        }

        div[data-testid="stPlotlyChart"] {
            box-sizing: border-box;
            padding: 8px 10px 4px;
            border: 1px solid var(--line);
            border-radius: var(--radius-panel);
            background: var(--surface);
            box-shadow: none;
        }

        [data-testid="stForm"],
        [data-testid="stVerticalBlockBorderWrapper"] {
            border-color: var(--line) !important;
            border-radius: var(--radius-panel) !important;
            background: var(--surface);
            box-shadow: none;
        }

        [data-testid="stExpander"] {
            overflow: hidden;
            border-color: var(--line) !important;
            border-radius: var(--radius-panel) !important;
            background: var(--surface);
        }

        [data-testid="stFileUploaderDropzone"] {
            border-color: var(--line-strong);
            border-radius: var(--radius-panel);
            background: var(--surface);
            transition: background-color 160ms ease-out, border-color 160ms ease-out, box-shadow 160ms ease-out;
        }

        [data-testid="stFileUploaderDropzone"]:hover {
            border-color: var(--primary);
            background: var(--surface-subtle);
        }

        [data-testid="stAlert"] {
            border-radius: var(--radius-panel);
            box-shadow: none;
        }

        div[data-baseweb="input"] > div,
        div[data-baseweb="select"] > div,
        div[data-baseweb="textarea"] > div {
            min-height: var(--control-height);
            border: 1px solid var(--line-strong) !important;
            border-radius: var(--radius-control) !important;
            background: var(--surface) !important;
            color: var(--ink) !important;
            transition: border-color 160ms ease-out, box-shadow 160ms ease-out;
        }

        div[data-baseweb="input"]:hover > div,
        div[data-baseweb="select"]:hover > div,
        div[data-baseweb="textarea"]:hover > div {
            border-color: var(--muted) !important;
        }

        div[data-baseweb="input"] input,
        div[data-baseweb="textarea"] textarea {
            color: var(--ink) !important;
            caret-color: var(--primary);
        }

        div[data-baseweb="input"]:has(input:disabled) > div,
        div[data-baseweb="textarea"]:has(textarea:disabled) > div,
        div[data-baseweb="select"]:has([aria-disabled="true"]) > div {
            border-color: var(--line) !important;
            background: var(--surface-subtle) !important;
            color: var(--muted) !important;
        }

        input:disabled,
        textarea:disabled {
            cursor: not-allowed;
            opacity: 1;
            color: var(--ink-secondary) !important;
            -webkit-text-fill-color: var(--ink-secondary);
        }

        input,
        textarea {
            border-radius: var(--radius-control) !important;
        }

        input::placeholder,
        textarea::placeholder {
            color: var(--muted) !important;
            opacity: 1;
        }

        [data-testid="stSlider"] [data-testid="stSliderThumbValue"],
        [data-testid="stSlider"] [data-testid="stSliderThumbValue"] * {
            width: max-content !important;
            min-width: max-content;
            white-space: nowrap !important;
            word-break: keep-all !important;
            overflow-wrap: normal !important;
        }

        [data-testid="stRadio"] [role="radiogroup"] {
            flex-wrap: wrap;
        }

        .stButton > button,
        button[kind="primary"] {
            min-width: max-content;
            min-height: var(--control-height);
            border: 1px solid var(--line-strong);
            border-radius: var(--radius-control);
            background: var(--surface);
            color: var(--ink-secondary);
            font-weight: 700;
            white-space: nowrap;
            box-shadow: none;
            transition: background-color 160ms ease-out, border-color 160ms ease-out, color 160ms ease-out;
        }

        .stButton > button:hover {
            border-color: var(--primary);
            background: var(--primary-soft);
            color: var(--primary-hover);
        }

        .stButton > button:active {
            border-color: var(--primary-hover);
            background: var(--surface-selected);
            color: var(--primary-hover);
        }

        .stButton > button[kind="primary"],
        button[kind="primary"] {
            border-color: var(--primary);
            background: var(--primary);
            color: var(--surface);
        }

        .stButton > button[kind="primary"]:hover,
        button[kind="primary"]:hover {
            border-color: var(--primary-hover);
            background: var(--primary-hover);
            color: var(--surface);
        }

        .stButton > button[kind="primary"]:active,
        button[kind="primary"]:active {
            border-color: var(--primary-hover);
            background: var(--primary-hover);
            color: var(--surface);
        }

        button:focus-visible,
        input:focus-visible,
        textarea:focus-visible,
        [role="combobox"]:focus-visible,
        [role="tab"]:focus-visible,
        [role="radio"]:focus-visible,
        [role="checkbox"]:focus-visible,
        [role="switch"]:focus-visible {
            outline: 2px solid transparent;
            box-shadow: var(--focus-ring) !important;
        }

        div[data-baseweb="input"]:focus-within > div,
        div[data-baseweb="select"]:focus-within > div,
        div[data-baseweb="textarea"]:focus-within > div,
        [data-testid="stFileUploaderDropzone"]:focus-within,
        [data-testid="stChatInput"]:focus-within {
            border-color: var(--primary) !important;
            box-shadow: var(--focus-ring) !important;
        }

        button:disabled,
        [aria-disabled="true"] {
            cursor: not-allowed !important;
            opacity: .58;
        }

        [data-testid="stChatMessage"] {
            padding: 14px 0;
            border-bottom: 1px solid var(--line);
            background: transparent;
        }

        [data-testid="stChatMessage"]:last-child {
            border-bottom: 0;
        }

        [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] > p {
            max-width: 72ch;
            overflow-wrap: anywhere;
        }

        .work-section-header {
            display: flex;
            align-items: baseline;
            justify-content: space-between;
            gap: var(--space-md);
            margin: 0 0 var(--space-md);
        }

        h2.work-section-heading {
            margin: 0;
            color: var(--ink);
            font-size: var(--text-subheading) !important;
            font-weight: 700 !important;
            line-height: 1.35 !important;
        }

        p.work-section-meta {
            margin: 0;
            color: var(--muted);
            font-size: var(--text-label) !important;
            font-weight: 650 !important;
            line-height: 1.45 !important;
            text-align: right;
            overflow-wrap: anywhere;
        }

        [data-testid="stColumn"],
        [data-testid="stVerticalBlock"],
        [data-testid="stHorizontalBlock"] {
            min-width: 0;
        }

        @media (max-width: 1100px) {
            .block-container {
                padding: 24px 24px 40px;
            }

        }

        @media (max-width: 760px) {
            .block-container {
                padding: 18px 16px 32px;
            }

            [data-testid="stHorizontalBlock"]:not(:has(.login-brand-panel)):not(:has(.login-service-status)) {
                flex-direction: column;
                gap: var(--space-lg) !important;
            }

            [data-testid="stHorizontalBlock"]:not(:has(.login-brand-panel)):not(:has(.login-service-status))
                > [data-testid="stColumn"] {
                width: 100% !important;
                min-width: 0;
                flex: 1 1 auto !important;
            }

            [data-testid="stVerticalBlock"].st-key-workbench_metrics [data-testid="stHorizontalBlock"] {
                flex-direction: row !important;
                flex-wrap: wrap;
                gap: var(--space-md) !important;
            }

            [data-testid="stVerticalBlock"].st-key-workbench_metrics [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
                width: calc(50% - var(--space-xs)) !important;
                flex: 1 1 calc(50% - var(--space-xs)) !important;
            }

            .st-key-job_summary_metrics [data-testid="stHorizontalBlock"] {
                flex-direction: row !important;
                flex-wrap: wrap;
                gap: var(--space-md) !important;
            }

            .st-key-job_summary_metrics [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
                width: calc(50% - var(--space-xs)) !important;
                flex: 1 1 calc(50% - var(--space-xs)) !important;
            }

    .st-key-job_summary_metrics [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:last-child {
        width: 100% !important;
        flex-basis: 100% !important;
    }

    .st-key-system_status_metrics [data-testid="stHorizontalBlock"] {
        flex-direction: row !important;
        flex-wrap: wrap;
        gap: var(--space-md) !important;
    }

    .st-key-system_status_metrics [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
        width: calc(50% - var(--space-xs)) !important;
        flex: 1 1 calc(50% - var(--space-xs)) !important;
    }

    .st-key-system_status_metrics [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:last-child {
        width: 100% !important;
        flex-basis: 100% !important;
    }

    .st-key-resume_result_metrics [data-testid="stHorizontalBlock"],
            .st-key-resume_score_metrics [data-testid="stHorizontalBlock"] {
                flex-direction: row !important;
                flex-wrap: wrap;
                gap: var(--space-md) !important;
            }

            .st-key-resume_result_metrics [data-testid="stHorizontalBlock"] > [data-testid="stColumn"],
            .st-key-resume_score_metrics [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
                width: calc(50% - var(--space-xs)) !important;
                flex: 1 1 calc(50% - var(--space-xs)) !important;
            }

            .page-header {
                margin-bottom: var(--space-lg);
                padding-bottom: 14px;
            }

            h1.page-title {
                font-size: var(--text-heading-mobile) !important;
            }

            .recruitment-flow {
                gap: var(--space-md);
                margin-bottom: var(--space-xl);
            }

            .stButton > button,
            button[kind="primary"],
            [data-testid="stSidebar"] .stButton > button {
                min-width: 0;
                min-height: var(--touch-target);
                white-space: normal;
            }

            .stTabs [data-baseweb="tab-list"] {
                gap: var(--space-lg);
            }

            .work-section-header {
                align-items: flex-start;
                flex-direction: column;
                gap: var(--space-xs);
            }

            .work-section-meta {
                text-align: left;
            }
        }

        @media (pointer: coarse) {
            .stTabs [data-baseweb="tab"],
            .stButton > button,
            button[kind="primary"],
            [data-testid="stSidebar"] .stButton > button,
            div[data-baseweb="input"] > div,
            div[data-baseweb="select"] > div,
            div[data-baseweb="textarea"] > div,
            [data-testid="stChatInput"],
            [data-testid="stFileUploaderDropzone"] {
                min-height: var(--touch-target);
            }
        }

        @media (forced-colors: active) {
            [data-testid="stSidebar"] .stButton > button[kind="primary"] {
                border: 2px solid Highlight;
            }

            button:focus-visible,
            input:focus-visible,
            textarea:focus-visible,
            [role="combobox"]:focus-visible,
            [role="tab"]:focus-visible,
            [role="radio"]:focus-visible,
            [role="checkbox"]:focus-visible,
            [role="switch"]:focus-visible {
                outline: 2px solid Highlight;
                outline-offset: 2px;
            }
        }

        @media (prefers-reduced-motion: reduce) {
            *,
            *::before,
            *::after {
                scroll-behavior: auto !important;
                transition-duration: .01ms !important;
                animation-duration: .01ms !important;
                animation-iteration-count: 1 !important;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def apply_login_styles() -> None:
    apply_global_styles()
    st.markdown(
        """
        <style>
        [data-testid="stSidebar"],
        [data-testid="stSidebarCollapsedControl"],
        [data-testid="stExpandSidebarButton"] {
            display: none !important;
            visibility: hidden !important;
        }

        .block-container {
            width: 100%;
            max-width: 1040px;
            box-sizing: border-box;
            padding: 28px 24px;
        }

        [data-testid="stMainBlockContainer"] {
            margin-block: auto;
        }

        div[data-testid="stHorizontalBlock"]:has(.login-brand-panel) {
            width: 100%;
            min-height: 540px;
            align-items: stretch;
            gap: 0;
            overflow: hidden;
            border: 1px solid var(--line-strong);
            border-radius: var(--radius-panel);
            background: var(--surface);
        }

        div[data-testid="stColumn"]:has(.login-brand-panel) {
            min-width: 0;
            padding: 40px;
            background: var(--login-brand-surface);
        }

        div[data-testid="stColumn"]:has(.login-workspace-header) {
            display: flex;
            min-width: 0;
            align-items: center;
            justify-content: center;
            padding: 40px 48px;
            background: var(--surface);
        }

        .login-brand-panel {
            display: flex;
            min-height: 458px;
            flex-direction: column;
            justify-content: center;
        }

        .login-brand-lockup {
            display: flex;
            align-items: center;
            gap: 12px;
        }

        .login-brand-mark {
            display: inline-flex;
            width: 44px;
            height: 44px;
            flex: 0 0 44px;
            align-items: center;
            justify-content: center;
            border-radius: var(--radius-control);
            background: var(--surface);
            color: var(--login-brand-surface);
            font-size: var(--text-subheading);
            font-weight: 800;
        }

        .login-brand-title {
            margin: 0;
            color: var(--surface) !important;
            font-size: var(--text-heading);
            font-weight: 750;
            line-height: 1.2;
        }

        .login-brand-positioning {
            max-width: 26ch;
            margin: var(--space-xl) 0 0;
            color: var(--line-strong);
            font-size: var(--text-body);
            font-weight: 650;
            line-height: 1.7;
            overflow-wrap: anywhere;
        }

        .st-key-login_workspace_shell {
            width: 100%;
            max-width: 432px;
            min-width: 0;
            margin: 0 auto;
        }

        .login-workspace-header {
            margin-bottom: 20px;
        }

        .login-workspace-title {
            margin: 0;
            color: var(--ink);
            font-size: var(--text-heading);
            font-weight: 750;
            line-height: 1.25;
        }

        .login-workspace-copy {
            margin: var(--space-sm) 0 0;
            color: var(--muted);
            font-size: var(--text-body);
            line-height: 1.6;
            overflow-wrap: anywhere;
        }

        div[data-testid="stHorizontalBlock"]:has(.login-service-status):not(:has(.login-brand-panel)) {
            width: fit-content;
            max-width: 100%;
            align-items: center;
            gap: 8px;
            margin-bottom: 14px;
        }

        div[data-testid="stHorizontalBlock"]:has(.login-service-status):not(:has(.login-brand-panel))
            > div[data-testid="stColumn"]:has(.login-service-status) {
            width: auto !important;
            flex: 0 1 auto !important;
        }

        div[data-testid="stHorizontalBlock"]:has(.login-service-status):not(:has(.login-brand-panel))
            > div[data-testid="stColumn"]:has(.login-service-status) + div[data-testid="stColumn"] {
            width: auto !important;
            flex: 0 0 auto !important;
        }

        .login-service-status {
            display: flex;
            min-height: 36px;
            align-items: center;
            gap: 8px;
            padding: 4px 0;
            border: 1px solid transparent;
            border-radius: var(--radius-control);
            background: transparent;
            color: var(--muted);
            font-size: var(--text-navigation);
            font-weight: 650;
            line-height: 1.4;
            overflow-wrap: anywhere;
        }

        .login-service-status.is-available {
            border-color: transparent;
            background: transparent;
            color: var(--ink-secondary);
        }

        .login-service-status.is-unavailable {
            border-color: var(--line-strong);
            background: var(--surface-subtle);
            color: var(--warning);
            padding: 6px 10px;
        }

        .login-service-indicator {
            width: 9px;
            height: 9px;
            flex: 0 0 9px;
            border-radius: 50%;
            background: var(--warning);
        }

        .login-service-status.is-available .login-service-indicator {
            background: var(--success);
        }

        div[data-testid="stHorizontalBlock"]:has(.login-service-status):not(:has(.login-brand-panel)) .stButton > button {
            min-height: 36px;
            padding: 0 10px;
            white-space: nowrap;
        }

        .st-key-refresh_login_health button {
            width: 36px;
            min-width: 36px;
            padding: 0;
            justify-content: center;
        }

        .st-key-refresh_login_health button p {
            position: absolute;
            width: 1px;
            height: 1px;
            margin: -1px;
            padding: 0;
            overflow: hidden;
            clip: rect(0, 0, 0, 0);
            white-space: nowrap;
            border: 0;
        }

        .login-notice {
            margin: 0 0 16px;
            padding: 10px 12px;
            border: 1px solid var(--line);
            border-radius: var(--radius-control);
            background: var(--surface-subtle);
            color: var(--ink-secondary);
            font-size: var(--text-navigation);
            font-weight: 650;
            line-height: 1.5;
            overflow-wrap: anywhere;
        }

        .login-notice.is-warning {
            border-color: rgba(169, 102, 18, .28);
            background: rgba(169, 102, 18, .08);
            color: var(--ink);
        }

        .login-notice.is-danger {
            border-color: rgba(189, 64, 56, .28);
            background: rgba(189, 64, 56, .08);
            color: var(--danger);
        }

        .st-key-login_workspace_shell [data-testid="stForm"] {
            padding: 0;
            border: 0 !important;
            border-radius: 0 !important;
            background: transparent;
        }

        .st-key-login_workspace_shell [data-testid="stForm"] [data-testid="stVerticalBlock"] {
            gap: 14px;
        }

        .st-key-login_account_field [data-testid="stVerticalBlock"],
        .st-key-login_password_field [data-testid="stVerticalBlock"] {
            gap: var(--space-xs);
        }

        .st-key-login_workspace_shell [data-testid="stTextInput"] label {
            color: var(--ink);
            font-size: var(--text-navigation);
            font-weight: 700;
        }

        .st-key-login_workspace_shell div[data-baseweb="input"] > div {
            min-height: var(--touch-target);
            border: 1px solid var(--line-strong) !important;
            border-radius: var(--radius-control) !important;
            background: var(--surface) !important;
            transition: border-color 160ms ease-out, box-shadow 160ms ease-out;
        }

        .st-key-login_workspace_shell div[data-baseweb="input"]:hover > div {
            border-color: var(--muted) !important;
        }

        .st-key-login_workspace_shell div[data-baseweb="input"]:focus-within > div {
            border-color: var(--primary) !important;
            box-shadow: var(--focus-ring) !important;
        }

        .st-key-login_account_field:has(.login-field-error) div[data-baseweb="input"] > div,
        .st-key-login_password_field:has(.login-field-error) div[data-baseweb="input"] > div {
            border-color: var(--danger) !important;
        }

        .st-key-login_workspace_shell div[data-baseweb="input"] input {
            color: var(--ink) !important;
            caret-color: var(--primary);
        }

        .st-key-login_workspace_shell div[data-baseweb="input"] svg {
            color: var(--muted);
        }

        .st-key-login_workspace_shell [data-testid="stTextInput"]:has(input:disabled) div[data-baseweb="input"] > div {
            border-color: var(--line) !important;
            background: var(--surface-subtle) !important;
        }

        .st-key-login_workspace_shell [data-testid="stTextInput"] input:disabled {
            opacity: 1;
            color: var(--ink-secondary) !important;
            -webkit-text-fill-color: var(--ink-secondary);
        }

        .st-key-login_workspace_shell [data-testid="stFormSubmitButton"] {
            padding-top: 4px;
        }

        .st-key-login_workspace_shell [data-testid="stFormSubmitButton"] button[kind="primary"] {
            min-height: var(--touch-target);
            border-color: var(--primary) !important;
            background: var(--primary) !important;
            color: var(--surface) !important;
        }

        .st-key-login_workspace_shell [data-testid="stFormSubmitButton"] button[kind="primary"]:hover {
            border-color: var(--primary-hover) !important;
            background: var(--primary-hover) !important;
        }

        .st-key-login_workspace_shell [data-testid="stFormSubmitButton"] button[kind="primary"]:active {
            border-color: var(--primary-hover) !important;
            background: var(--primary-hover) !important;
        }

        .st-key-login_workspace_shell [data-testid="stFormSubmitButton"] button[kind="primary"]:disabled {
            border-color: var(--primary) !important;
            background: var(--primary) !important;
            color: var(--surface) !important;
            opacity: .72;
        }

        .login-field-error {
            margin: 0;
            color: var(--danger);
            font-size: var(--text-label);
            font-weight: 650;
            line-height: 1.45;
            overflow-wrap: anywhere;
        }

        .login-support-hint {
            margin: 14px 0 0;
            padding-top: 14px;
            border-top: 1px solid var(--line);
            color: var(--muted);
            font-size: var(--text-label);
            line-height: 1.5;
            overflow-wrap: anywhere;
        }

        .login-pending-status {
            margin: 6px 0 0;
            color: var(--ink-secondary);
            font-size: var(--text-label);
            font-weight: 650;
            line-height: 1.45;
            overflow-wrap: anywhere;
        }

        @media (max-width: 760px) {
            .block-container {
                padding: 12px;
            }

            [data-testid="stMainBlockContainer"] {
                margin-block: 0;
            }

            div[data-testid="stHorizontalBlock"]:has(.login-brand-panel) {
                min-height: 0;
                flex-direction: column;
            }

            div[data-testid="stHorizontalBlock"]:has(.login-brand-panel) > div[data-testid="stColumn"] {
                width: 100% !important;
                flex: 1 1 auto !important;
            }

            div[data-testid="stColumn"]:has(.login-brand-panel) {
                order: 1;
                padding: 22px 24px;
            }

            div[data-testid="stColumn"]:has(.login-workspace-header) {
                order: 2;
                padding: 28px 24px 24px;
            }

            .login-brand-panel {
                min-height: 108px;
            }

            .login-brand-positioning {
                max-width: 40ch;
                margin-top: 10px;
            }

            .st-key-login_workspace_shell {
                max-width: none;
            }

            .login-workspace-header {
                margin-bottom: 16px;
            }

            div[data-testid="stHorizontalBlock"]:has(.login-service-status):not(:has(.login-brand-panel)) {
                width: 100%;
            }
        }

        @media (pointer: coarse) {
            .st-key-refresh_login_health button {
                width: var(--touch-target);
                min-width: var(--touch-target);
                min-height: var(--touch-target);
            }
        }

        @media (max-width: 480px) {
            .block-container {
                padding: 8px;
            }

            div[data-testid="stColumn"]:has(.login-brand-panel),
            div[data-testid="stColumn"]:has(.login-workspace-header) {
                padding: 20px;
            }

            .login-brand-title,
            .login-workspace-title {
                font-size: var(--text-heading-mobile);
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def clean_html(markup: str) -> str:
    return " ".join(line.strip() for line in dedent(markup).strip().splitlines())


def render_html(markup: str) -> None:
    st.markdown(clean_html(markup), unsafe_allow_html=True)


def login_brand_panel() -> None:
    render_html(
        f"""
        <section class="login-brand-panel" aria-labelledby="login-brand-title">
            <div class="login-brand-lockup">
                <span class="login-brand-mark" aria-hidden="true">智</span>
                <h1 class="login-brand-title" id="login-brand-title">{_esc(APP_TITLE)}</h1>
            </div>
            <p class="login-brand-positioning">可检索、可筛选、可追踪的企业招聘工作台</p>
        </section>
        """
    )


def login_workspace_header() -> None:
    render_html(
        """
        <header class="login-workspace-header">
            <h2 class="login-workspace-title">登录</h2>
            <p class="login-workspace-copy">使用企业账号进入工作台。</p>
        </header>
        """
    )


def accessible_field_label(label: str, error_message: str | None = None) -> str:
    normalized_message = str(error_message or "").strip().rstrip("。. ")
    return f"{label}（错误：{normalized_message}）" if normalized_message else label


def login_field_error(message: str) -> None:
    render_html(f'<p class="login-field-error" role="alert">{_esc(message)}</p>')


def login_notice(message: str, tone: str = "info") -> None:
    normalized_tone = tone if tone in {"info", "warning", "danger"} else "info"
    role = "alert" if normalized_tone == "danger" else "status"
    render_html(
        f'<div class="login-notice is-{normalized_tone}" role="{role}">{_esc(message)}</div>'
    )


def login_support_hint() -> None:
    render_html(
        """
        <p class="login-support-hint">
            无法登录？请联系系统管理员核对账号状态。
        </p>
        """
    )


def login_pending_status() -> None:
    render_html(
        '<p class="login-pending-status" role="status">正在验证账号，请稍候。</p>'
    )


def login_service_status(is_available: bool) -> None:
    state_class = "is-available" if is_available else "is-unavailable"
    label = "登录服务正常" if is_available else "登录服务暂不可用"
    render_html(
        f"""
        <div class="login-service-status {state_class}" role="status">
            <span class="login-service-indicator" aria-hidden="true"></span>
            <span>{_esc(label)}</span>
        </div>
        """
    )


def hero(title: str, subtitle: str) -> None:
    render_html(
        f"""
        <header class="page-header">
            <h1 class="page-title">{_esc(title)}</h1>
            <p class="page-subtitle">{_esc(subtitle)}</p>
        </header>
        """
    )


def section_header(title: str, meta: str = "") -> None:
    meta_markup = f'<p class="work-section-meta">{_esc(meta)}</p>' if meta else ""
    render_html(
        f"""
        <div class="work-section-header">
            <h2 class="work-section-heading">{_esc(title)}</h2>
            {meta_markup}
        </div>
        """
    )


RECRUITMENT_FLOW_STEPS = [
    ("job", "岗位 JD"),
    ("resume", "简历接收"),
    ("workflow", "评分与面试"),
]


def recruitment_flow(active_step: str) -> None:
    step_keys = [key for key, _ in RECRUITMENT_FLOW_STEPS]
    if active_step not in step_keys:
        raise ValueError(f"Unsupported recruitment flow step: {active_step}")

    active_index = step_keys.index(active_step)
    steps = []
    for index, (step_key, step_label) in enumerate(RECRUITMENT_FLOW_STEPS):
        if index < active_index:
            state = "is-complete"
        elif index == active_index:
            state = "is-active"
        else:
            state = "is-upcoming"
        current = ' aria-current="step"' if index == active_index else ""
        steps.append(
            f'<li class="recruitment-flow-step {state}"{current}>'
            f'<span class="recruitment-flow-index">{index + 1}</span>'
            f'<span>{_esc(step_label)}</span>'
            "</li>"
        )

    render_html(
        f'<nav aria-label="招聘流程"><ol class="recruitment-flow">{"".join(steps)}</ol></nav>'
    )


SIDEBAR_NAV_SECTIONS = [
    (
        "工作区",
        [
            ("app.py", "招聘工作台", ":material/dashboard:", {"hr", "manager", "admin"}),
            ("pages/2_AI_Chat.py", "AI 招聘助手", ":material/smart_toy:", {"employee", "hr", "manager", "admin"}),
        ],
    ),
    (
        "招聘流程",
        [
            ("pages/7_Job_JD.py", "岗位 JD 管理", ":material/work:", {"hr", "admin"}),
            ("pages/4_File_Upload.py", "简历接收中心", ":material/upload_file:", {"hr"}),
            ("pages/8_Talent_Pool.py", "人才储备池", ":material/person_search:", {"hr", "admin"}),
            ("pages/3_Workflows.py", "流程中心", ":material/account_tree:", {"hr", "manager", "admin"}),
        ],
    ),
    (
        "系统",
        [
            ("pages/6_System_Status.py", "系统状态", ":material/monitor_heart:", {"employee", "hr", "manager", "admin"}),
        ],
    ),
]


def sidebar_sections_for_role(role: str) -> list[tuple[str, list[tuple[str, str, str]]]]:
    if role not in {"employee", "hr", "manager", "admin"}:
        return []

    visible_sections = []
    for section_label, section_items in SIDEBAR_NAV_SECTIONS:
        visible_items = [
            (page, label, icon)
            for page, label, icon, allowed_roles in section_items
            if role in allowed_roles
        ]
        if visible_items:
            visible_sections.append((section_label, visible_items))
    return visible_sections


def sidebar_items_for_role(role: str) -> list[tuple[str, str, str]]:
    return [
        (page, label, icon)
        for _, section_items in sidebar_sections_for_role(role)
        for page, label, icon in section_items
    ]


def _current_sidebar_role() -> str | None:
    user = st.session_state.get("user") or {}
    if st.session_state.get("auth_mode") == "real" and st.session_state.get("token") and user.get("role"):
        return str(user.get("role"))
    return None


def sidebar_user_summary(active_page: str = "") -> None:
    user = st.session_state.get("user") or {}
    role = _current_sidebar_role()
    if role is None:
        return
    role_label = st.session_state.get("role_label", "未登录")
    nav_sections = sidebar_sections_for_role(role)

    st.sidebar.markdown(
        clean_html(
            f"""
            <div class="sidebar-brand">
                <span class="sidebar-brand-mark">智</span>
                <div>
                    <div class="sidebar-brand-name">{_esc(APP_TITLE)}</div>
                    <div class="sidebar-brand-meta">企业 HR Agent 平台</div>
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )
    st.sidebar.markdown(
        clean_html(
            f"""
            <div class="sidebar-account">
                <div class="sidebar-kicker">当前身份</div>
                <div class="sidebar-account-name">{_esc(user.get('name', '-'))}</div>
                <div class="sidebar-account-meta">{_esc(role_label)} · {_esc(user.get('department', '-'))}</div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )
    for section_label, nav_items in nav_sections:
        st.sidebar.markdown(
            f'<div class="sidebar-section-label" role="heading" aria-level="2">{_esc(section_label)}</div>',
            unsafe_allow_html=True,
        )
        for page, label, icon in nav_items:
            is_current_page = page == active_page
            navigation_label = f"{label}（当前页面）" if is_current_page else label
            if st.sidebar.button(
                navigation_label,
                icon=icon,
                type="primary" if is_current_page else "secondary",
                key=f"sidebar_nav_{page}",
                width="stretch",
            ):
                st.switch_page(page)
    st.sidebar.divider()
    if st.sidebar.button("退出登录", icon=":material/logout:", width="stretch", key="sidebar_logout"):
        from src.state import logout_and_redirect

        logout_and_redirect()
