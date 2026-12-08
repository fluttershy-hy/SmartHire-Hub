import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.cached_api import cached_recruitment_dashboard, token_scope
from src.config import APP_TITLE
from src.state import (
    bump_cache_nonce,
    expire_and_redirect,
    get_cache_nonce,
    init_session_state,
    is_authentication_error,
    require_authenticated_user,
)
from src.styles import apply_global_styles, hero, section_header, sidebar_user_summary


_CHART_COLORS = {
    "ink_secondary": "#6b7280",
    "primary": "#2f7d5a",
    "primary_medium": "#5ca47d",
    "primary_light": "#8ac3a4",
    "primary_pale": "#b9ddc8",
    "score_middle": "#e3a23b",
    "score_low": "#c96a6a",
    "line": "#e5e7eb",
    "surface_subtle": "#eef2f5",
}

_CHART_CONFIG = {
    "displayModeBar": False,
    "staticPlot": True,
    "responsive": True,
}


st.set_page_config(
    page_title=f"{APP_TITLE} | 招聘工作台",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_session_state()
require_authenticated_user({"hr", "manager", "admin"})
apply_global_styles()
sidebar_user_summary("app.py")


def _base_chart(fig: go.Figure, height: int = 320) -> go.Figure:
    fig.update_layout(
        template="plotly_white",
        height=height,
        margin=dict(l=20, r=20, t=12, b=20),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(
            family="HarmonyOS Sans SC, PingFang SC, Microsoft YaHei, sans-serif",
            color=_CHART_COLORS["ink_secondary"],
            size=13,
        ),
        showlegend=False,
        dragmode=False,
        hovermode=False,
    )
    return fig


def _pipeline_chart(data: dict) -> go.Figure:
    parsed_count = min(
        data["candidateCount"],
        sum(data["scoreDistribution"].values()),
    )
    labels = ["候选人总数", "完成解析", "进入推荐", "进入面试"]
    values = [
        data["candidateCount"],
        parsed_count,
        data["recommendedCount"],
        data["interviewCount"],
    ]
    colors = [
        _CHART_COLORS["primary"],
        _CHART_COLORS["primary_medium"],
        _CHART_COLORS["primary_light"],
        _CHART_COLORS["primary_pale"],
    ]
    max_value = max(values, default=0)
    fig = go.Figure(
        go.Bar(
            y=labels,
            x=values,
            orientation="h",
            width=0.5,
            text=[f"{value} 人" for value in values],
            textposition="outside",
            cliponaxis=False,
            marker=dict(color=colors),
            hoverinfo="skip",
        )
    )
    fig.update_layout(bargap=0.46)
    fig.update_xaxes(
        showgrid=True,
        gridcolor=_CHART_COLORS["surface_subtle"],
        zeroline=False,
        rangemode="tozero",
        range=[0, max(1, max_value * 1.22)],
        tickformat="d",
        fixedrange=True,
    )
    fig.update_yaxes(
        showgrid=False,
        zeroline=False,
        automargin=True,
        autorange="reversed",
        fixedrange=True,
    )
    return _base_chart(fig)


def _score_distribution_chart(distribution: dict) -> go.Figure:
    labels = ["高分<br>80～100", "中分<br>60～79", "低分<br>0～59"]
    values = [distribution["high"], distribution["middle"], distribution["low"]]
    max_value = max(values, default=0)
    fig = go.Figure(
        go.Bar(
            x=labels,
            y=values,
            width=0.48,
            text=[f"{value} 人" for value in values],
            textposition="outside",
            cliponaxis=False,
            marker=dict(
                color=[
                    _CHART_COLORS["primary"],
                    _CHART_COLORS["score_middle"],
                    _CHART_COLORS["score_low"],
                ]
            ),
            hoverinfo="skip",
        )
    )
    fig.update_layout(bargap=0.52)
    fig.update_xaxes(showgrid=False, zeroline=False, automargin=True, fixedrange=True)
    fig.update_yaxes(
        showgrid=True,
        gridcolor=_CHART_COLORS["surface_subtle"],
        zeroline=False,
        automargin=True,
        rangemode="tozero",
        range=[0, max(1, max_value * 1.22)],
        tickformat="d",
        fixedrange=True,
    )
    return _base_chart(fig)


def _candidate_status_rows(dashboard: dict) -> list[dict]:
    candidate_count = dashboard["candidateCount"]
    statuses = (
        ("建议面试", dashboard["recommendedCount"]),
        ("待人工复核", dashboard["pendingReviewCount"]),
        ("暂不推荐", dashboard["notRecommendedCount"]),
    )
    return [
        {
            "处理状态": label,
            "人数": count,
            "占比": min(100.0, round(count / candidate_count * 100, 1)) if candidate_count else 0.0,
        }
        for label, count in statuses
    ]


token = st.session_state.get("token", "")
user = st.session_state.get("user") or {}
hero(
    "招聘工作台",
    "查看岗位、候选人、简历筛选及面试安排的整体情况",
)

_, refresh_col = st.columns([0.84, 0.16], vertical_alignment="bottom")
with refresh_col:
    if st.button(
        "刷新数据",
        icon=":material/refresh:",
        width="stretch",
        help="重新获取招聘工作台数据",
        key="refresh_recruitment_dashboard",
    ):
        bump_cache_nonce("recruitment_dashboard")
        st.session_state.workbench_refresh_notice = True
        st.rerun()

with st.spinner("正在加载招聘概览……"):
    dashboard_result = cached_recruitment_dashboard(
        token_scope(token),
        get_cache_nonce("recruitment_dashboard"),
        _token=token,
    )
if not dashboard_result.ok:
    st.session_state.pop("workbench_refresh_notice", None)
    if is_authentication_error(dashboard_result):
        expire_and_redirect("登录状态已失效，请重新登录后查看招聘工作台。")
    error_message = str(
        dashboard_result.get("message") or "招聘统计加载失败，请稍后刷新重试。"
    ).strip()
    st.error(f"{error_message} 请点击“刷新数据”重试。")
    st.stop()

if st.session_state.pop("workbench_refresh_notice", False):
    st.toast("招聘概览已更新。")

dashboard = dashboard_result["data"]
score_distribution = dashboard["scoreDistribution"]

with st.container(key="workbench_metrics"):
    metric_cols = st.columns(4)
    metric_cols[0].metric(
        "岗位数量",
        dashboard["jobCount"],
        "当前开放岗位",
        delta_color="off",
    )
    metric_cols[1].metric(
        "候选人数",
        dashboard["candidateCount"],
        "进入招聘流程",
        delta_color="off",
    )
    metric_cols[2].metric(
        "推荐人数",
        dashboard["recommendedCount"],
        "通过筛选推荐",
        delta_color="off",
    )
    metric_cols[3].metric(
        "面试人数",
        dashboard["interviewCount"],
        "已安排面试",
        delta_color="off",
    )

pipeline_col, score_col = st.columns([3, 2], gap="large")
with pipeline_col:
    section_header("招聘流程推进", "从候选人接收到面试安排")
    st.plotly_chart(
        _pipeline_chart(dashboard),
        width="stretch",
        config=_CHART_CONFIG,
    )

with score_col:
    section_header("候选人评分分布", f"共 {sum(score_distribution.values())} 份评分")
    st.plotly_chart(
        _score_distribution_chart(score_distribution),
        width="stretch",
        config=_CHART_CONFIG,
    )

if not dashboard["candidateCount"]:
    section_header("候选人进展", "暂无候选人")
    st.info(
        "当前还没有候选人。上传简历后，这里会显示筛选结果和面试进展。",
        icon=":material/info:",
    )
    if user.get("role") == "hr":
        st.page_link(
            "pages/4_File_Upload.py",
            label="前往简历接收中心",
            icon=":material/upload_file:",
        )
    else:
        st.caption("请由 HR 接收候选人简历后再查看招聘进展。")
else:
    section_header("候选人处理状态", f"共 {dashboard['candidateCount']} 人")
    st.dataframe(
        pd.DataFrame(_candidate_status_rows(dashboard)),
        width="stretch",
        hide_index=True,
        height=176,
        row_height=36,
        column_config={
            "处理状态": st.column_config.TextColumn("处理状态", width="medium"),
            "人数": st.column_config.NumberColumn("人数", format="%d 人", width="small"),
            "占比": st.column_config.ProgressColumn(
                "占候选人",
                format="%.1f%%",
                min_value=0,
                max_value=100,
                width="medium",
            ),
        },
    )
