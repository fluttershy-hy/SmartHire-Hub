from __future__ import annotations

import pandas as pd
import streamlit as st

from src.cached_api import cached_integration_status
from src.config import APP_TITLE
from src.state import bump_cache_nonce, get_cache_nonce, init_session_state, require_authenticated_user
from src.styles import apply_global_styles, hero, section_header, sidebar_user_summary


NORMAL_STATUS = "正常"
REFRESH_NOTICE_KEY = "integration_status_refresh_notice"


def status_table_height(row_count: int) -> int:
    return min(360, max(150, 44 + row_count * 42))


def status_display_rows(rows: list[dict]) -> list[dict]:
    return [
        {
            "服务": row.get("service") or "-",
            "状态": row.get("status") or "-",
            "说明": row.get("summary") or "-",
            "处理建议": row.get("next_step") or "-",
        }
        for row in rows
    ]


def refresh_integration_status() -> None:
    bump_cache_nonce("integration_status")
    st.session_state[REFRESH_NOTICE_KEY] = True


st.set_page_config(
    page_title=f"系统状态 | {APP_TITLE}",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="expanded",
)
init_session_state()
require_authenticated_user()
apply_global_styles()
sidebar_user_summary("pages/6_System_Status.py")

hero("系统状态", "查看业务后端与 AI Agent 的当前可用状态和处理建议。")

status_header, refresh_col = st.columns(
    [0.82, 0.18],
    gap="small",
    vertical_alignment="bottom",
)
with status_header:
    section_header("服务概览", "后端与 AI Agent")
with refresh_col:
    st.button(
        "刷新状态",
        icon=":material/refresh:",
        width="stretch",
        key="refresh_integration_status",
        on_click=refresh_integration_status,
    )

with st.spinner("正在检查服务状态……"):
    status_snapshot = cached_integration_status(get_cache_nonce("integration_status")) or {}

integration_rows = status_snapshot.get("rows")
if not isinstance(integration_rows, list):
    integration_rows = []
checked_at = str(status_snapshot.get("checked_at") or "-")

if st.session_state.pop(REFRESH_NOTICE_KEY, False) and integration_rows:
    st.toast("服务状态已更新。")

attention_rows = [row for row in integration_rows if row.get("status") != NORMAL_STATUS]
normal_count = len(integration_rows) - len(attention_rows)
attention_count = len(attention_rows)

metric_values = (
    (len(integration_rows), normal_count, attention_count)
    if integration_rows
    else ("-", "-", "-")
)
with st.container(key="system_status_metrics"):
    cols = st.columns(3, gap="small")
    cols[0].metric("检查项", metric_values[0])
    cols[1].metric("运行正常", metric_values[1])
    cols[2].metric("需要处理", metric_values[2])

detail_summary = (
    f"{normal_count} / {len(integration_rows)} 项正常"
    if integration_rows
    else "未返回检查项"
)
detail_meta = f"{detail_summary} · 检查于 {checked_at}"
section_header("服务详情", detail_meta)
if not integration_rows:
    st.info("未取得服务状态。本次检查没有返回结果，请重新检查。")
    st.button(
        "重新检查",
        icon=":material/refresh:",
        key="retry_integration_status",
        on_click=refresh_integration_status,
    )
elif attention_rows:
    attention_services = "、".join(str(row.get("service") or "未命名服务") for row in attention_rows)
    st.warning(f"{attention_count} 项服务需要处理：{attention_services}。请按表中建议处理后重新检查。")
else:
    st.success("后端与 AI Agent 均可用。")

display_rows = status_display_rows(integration_rows)
if display_rows:
    st.dataframe(
        pd.DataFrame(display_rows),
        width="stretch",
        hide_index=True,
        key="integration_status_table",
        height=status_table_height(len(display_rows)),
        row_height=42,
        column_config={
            "服务": st.column_config.TextColumn("服务", width="medium"),
            "状态": st.column_config.TextColumn("状态", width="small"),
            "说明": st.column_config.TextColumn("说明", width="large"),
            "处理建议": st.column_config.TextColumn("处理建议", width="large"),
        },
    )
