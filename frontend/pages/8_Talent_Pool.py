from __future__ import annotations

from functools import partial

import pandas as pd
import streamlit as st

from src.cached_api import (
    cached_backend_jobs,
    cached_candidate_evaluation_detail,
    cached_talent_pool_candidates,
    token_scope,
)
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
from src.workbench import (
    TALENT_POOL_SORT_OPTIONS,
    filter_talent_pool_candidates,
    talent_pool_candidate_labels,
)


FILTER_DEFAULTS = {
    "talent_pool_query": "",
    "talent_pool_position": "全部岗位",
    "talent_pool_score_range": (0, 100),
    "talent_pool_match_level": "全部等级",
    "talent_pool_recommendation": "全部结论",
    "talent_pool_sort": TALENT_POOL_SORT_OPTIONS[0],
}
SELECTED_CANDIDATE_KEY = "talent_pool_selected_candidate_id"
TABLE_STATE_KEY = "talent_pool_candidate_table"
TABLE_SIGNATURE_KEY = "talent_pool_candidate_table_signature"
REFRESH_NOTICE_KEY = "talent_pool_refresh_notice"


def clear_filter_state() -> None:
    for key, value in FILTER_DEFAULTS.items():
        st.session_state[key] = value


def refresh_talent_pool() -> None:
    bump_cache_nonce("backend_jobs", "talent_pool", "candidate_evaluation_detail")
    st.session_state[REFRESH_NOTICE_KEY] = True


def ordered_options(rows: list[dict], field: str, all_label: str, preferred: list[str]) -> list[str]:
    values = {str(row.get(field) or "").strip() for row in rows}
    values.discard("")
    ordered = [value for value in preferred if value in values]
    ordered.extend(sorted(values.difference(ordered)))
    return [all_label, *ordered]


def reset_invalid_option(key: str, options: list[str], default: str) -> None:
    if st.session_state.get(key, default) not in options:
        st.session_state[key] = default


def join_items(items: list[str]) -> str:
    return "；".join(items) if items else "-"


def candidate_id(candidate: dict) -> str:
    value = candidate.get("候选人ID")
    return "" if value is None else str(value).strip()


def selected_candidate_from(rows: list[dict]) -> dict | None:
    selected_id = st.session_state.get(SELECTED_CANDIDATE_KEY)
    normalized_id = "" if selected_id is None else str(selected_id).strip()
    if not normalized_id:
        return None

    selected_candidate = next(
        (row for row in rows if candidate_id(row) == normalized_id),
        None,
    )
    if selected_candidate is None:
        st.session_state.pop(SELECTED_CANDIDATE_KEY, None)
    return selected_candidate


def remember_candidate_selection(rows: list[dict]) -> None:
    table_state = st.session_state.get(TABLE_STATE_KEY, {})
    selected_rows = (table_state.get("selection") or {}).get("rows") or []
    if not selected_rows:
        st.session_state.pop(SELECTED_CANDIDATE_KEY, None)
        return

    try:
        selected_index = int(selected_rows[0])
    except (TypeError, ValueError):
        st.session_state.pop(SELECTED_CANDIDATE_KEY, None)
        return

    if 0 <= selected_index < len(rows):
        selected_id = candidate_id(rows[selected_index])
        if selected_id:
            st.session_state[SELECTED_CANDIDATE_KEY] = selected_id
            return
    st.session_state.pop(SELECTED_CANDIDATE_KEY, None)


def sync_candidate_table_selection(rows: list[dict], selected_candidate: dict | None) -> None:
    row_signature = tuple(candidate_id(row) for row in rows)
    if st.session_state.get(TABLE_SIGNATURE_KEY) == row_signature:
        return

    selected_id = candidate_id(selected_candidate) if selected_candidate else ""
    selected_rows = [
        index
        for index, row in enumerate(rows)
        if selected_id and candidate_id(row) == selected_id
    ]
    st.session_state[TABLE_STATE_KEY] = {"selection": {"rows": selected_rows[:1]}}
    st.session_state[TABLE_SIGNATURE_KEY] = row_signature


def candidate_table_height(row_count: int) -> int:
    return min(500, max(150, 44 + row_count * 35))


st.set_page_config(
    page_title=f"人才储备池 | {APP_TITLE}",
    page_icon="👥",
    layout="wide",
    initial_sidebar_state="expanded",
)
init_session_state()
require_authenticated_user({"hr", "admin"})
apply_global_styles()
sidebar_user_summary("pages/8_Talent_Pool.py")

hero("人才储备池", "跨岗位查找、比较并持续跟进已进入招聘流程的候选人。")

token = st.session_state.get("token", "")
scope = token_scope(token)
with st.spinner("正在加载招聘岗位……"):
    jobs_result = cached_backend_jobs(scope, get_cache_nonce("backend_jobs"), _token=token)
if not jobs_result.ok:
    st.session_state.pop(REFRESH_NOTICE_KEY, None)
    if is_authentication_error(jobs_result):
        expire_and_redirect("登录状态已失效，请重新登录后查看人才储备池。")
    st.error(jobs_result.get("message", "招聘岗位加载失败，请稍后刷新重试。"))
    st.button("重新加载", icon=":material/refresh:", on_click=refresh_talent_pool)
    st.stop()

jobs = jobs_result.get("data") or []
job_ids = tuple(job["backend_id"] for job in jobs if job.get("backend_id") is not None)
with st.spinner("正在汇总候选人……"):
    pool_result = cached_talent_pool_candidates(
        job_ids,
        scope,
        get_cache_nonce("talent_pool"),
        _token=token,
    )
if not pool_result.ok:
    st.session_state.pop(REFRESH_NOTICE_KEY, None)
    if is_authentication_error(pool_result):
        expire_and_redirect("登录状态已失效，请重新登录后查看人才储备池。")
    st.error(pool_result.get("message", "人才储备池加载失败，请稍后刷新重试。"))
    st.button(
        "重新加载",
        icon=":material/refresh:",
        key="talent_pool_retry",
        on_click=refresh_talent_pool,
    )
    st.stop()

if st.session_state.pop(REFRESH_NOTICE_KEY, False):
    st.toast("人才储备池已更新。")

candidate_rows = pool_result.get("data") or []
partial_failures = pool_result.get("partialFailures") or []
loaded_job_count = pool_result.get("loadedJobCount")
if not isinstance(loaded_job_count, int):
    loaded_job_count = len(job_ids)

if partial_failures:
    job_names_by_id = {
        str(job.get("backend_id")): str(job.get("job_name") or f"岗位 {job.get('backend_id')}")
        for job in jobs
        if job.get("backend_id") is not None
    }
    failed_job_names = [
        job_names_by_id.get(str(item.get("jobId")), f"岗位 {item.get('jobId')}")
        for item in partial_failures
    ]
    failed_job_summary = "、".join(failed_job_names[:3])
    if len(failed_job_names) > 3:
        failed_job_summary += f"等 {len(failed_job_names)} 个岗位"
    st.warning(
        f"{len(partial_failures)} 个岗位候选人加载失败：{failed_job_summary}。"
        f"当前目录已展示其余 {loaded_job_count} 个岗位的真实数据，请刷新重试。"
    )

coverage_meta = (
    f"已加载 {loaded_job_count}/{len(job_ids)} 个岗位"
    if partial_failures
    else f"覆盖 {len(job_ids)} 个岗位"
)
summary_col, refresh_col = st.columns([0.82, 0.18], gap="small", vertical_alignment="bottom")
with summary_col:
    section_header("候选人目录", f"共 {len(candidate_rows)} 人 · {coverage_meta}")
with refresh_col:
    st.button(
        "刷新数据",
        icon=":material/refresh:",
        width="stretch",
        on_click=refresh_talent_pool,
    )

if not jobs:
    st.info("数据库中暂无招聘岗位。请先创建岗位，再接收候选人简历。")
    if st.button("前往岗位 JD 管理", icon=":material/arrow_forward:"):
        st.switch_page("pages/7_Job_JD.py")
    st.stop()

if not candidate_rows:
    if partial_failures:
        st.info("已成功加载的岗位中暂无候选人；仍有岗位数据未加载，请刷新后再确认人才储备池。")
    else:
        st.info("人才储备池中暂无候选人。上传并解析简历后，候选人会自动进入这里。")
    if st.session_state.get("role") == "hr" and st.button(
        "前往简历接收",
        icon=":material/upload_file:",
    ):
        st.switch_page("pages/4_File_Upload.py")
    st.stop()

position_options = ordered_options(candidate_rows, "目标岗位", "全部岗位", [])
match_options = ordered_options(
    candidate_rows,
    "匹配等级",
    "全部等级",
    ["高匹配", "中匹配", "低匹配", "未评分"],
)
recommendation_options = ordered_options(
    candidate_rows,
    "推荐结论",
    "全部结论",
    ["建议面试", "待人工复核", "待复核", "暂不推荐", "未评分"],
)
reset_invalid_option("talent_pool_position", position_options, "全部岗位")
reset_invalid_option("talent_pool_match_level", match_options, "全部等级")
reset_invalid_option("talent_pool_recommendation", recommendation_options, "全部结论")

section_header("筛选与排序", "组合条件会同时生效")
query_col, position_col, match_col = st.columns([1.8, 1.1, 1.1], gap="small")
with query_col:
    query = st.text_input(
        "搜索候选人",
        placeholder="姓名、岗位或推荐摘要",
        key="talent_pool_query",
    )
with position_col:
    position = st.selectbox("目标岗位", position_options, key="talent_pool_position")
with match_col:
    match_level = st.selectbox("匹配等级", match_options, key="talent_pool_match_level")

score_range = st.slider(
    "评分区间",
    min_value=0,
    max_value=100,
    value=(0, 100),
    step=5,
    key="talent_pool_score_range",
)

recommendation_col, sort_col, clear_col = st.columns(
    [1.2, 1.2, 0.8],
    gap="small",
    vertical_alignment="bottom",
)
with recommendation_col:
    recommendation = st.selectbox(
        "推荐结论",
        recommendation_options,
        key="talent_pool_recommendation",
    )
with sort_col:
    sort_by = st.selectbox("排序方式", list(TALENT_POOL_SORT_OPTIONS), key="talent_pool_sort")
with clear_col:
    st.button(
        "清除筛选",
        icon=":material/filter_alt_off:",
        width="stretch",
        on_click=clear_filter_state,
    )

filtered_rows = filter_talent_pool_candidates(
    candidate_rows,
    query=query,
    position=position,
    score_range=score_range,
    match_level=match_level,
    recommendation=recommendation,
    sort_by=sort_by,
)

active_filter_count = sum(
    [
        bool(query.strip()),
        position != "全部岗位",
        score_range != (0, 100),
        match_level != "全部等级",
        recommendation != "全部结论",
    ]
)
result_meta = f"显示 {len(filtered_rows)} / {len(candidate_rows)} 人 · {sort_by}"
if active_filter_count:
    result_meta += f" · {active_filter_count} 项筛选"

selected_candidate = selected_candidate_from(filtered_rows)
sync_candidate_table_selection(filtered_rows, selected_candidate)
candidate_labels = talent_pool_candidate_labels(candidate_rows)
candidate_label_by_id = {
    candidate_id(row): label
    for row, label in zip(candidate_rows, candidate_labels)
    if candidate_id(row)
}

list_col, detail_col = st.columns([0.62, 0.38], gap="medium")
with list_col:
    section_header("候选人列表", result_meta)
    if not filtered_rows:
        st.info("当前筛选条件下没有候选人。请调整条件或清除筛选。")
        st.button(
            "清除筛选",
            icon=":material/filter_alt_off:",
            key="talent_pool_empty_clear",
            on_click=clear_filter_state,
        )
    else:
        table_rows = [
            {
                "候选人": candidate_label_by_id.get(
                    candidate_id(row),
                    str(row.get("候选人") or "未命名候选人"),
                ),
                "目标岗位": row["目标岗位"],
                "综合评分": row["综合评分"],
                "匹配等级": row["匹配等级"],
                "推荐结论": row["推荐结论"],
            }
            for row in filtered_rows
        ]
        st.dataframe(
            pd.DataFrame(table_rows),
            width="stretch",
            hide_index=True,
            height=candidate_table_height(len(table_rows)),
            row_height=35,
            key=TABLE_STATE_KEY,
            on_select=partial(remember_candidate_selection, filtered_rows),
            selection_mode="single-row",
            column_config={
                "候选人": st.column_config.TextColumn("候选人", width="medium"),
                "目标岗位": st.column_config.TextColumn("目标岗位", width="medium"),
                "综合评分": st.column_config.NumberColumn("综合评分", format="%.1f"),
                "匹配等级": st.column_config.TextColumn("匹配等级", width="small"),
                "推荐结论": st.column_config.TextColumn("推荐结论", width="small"),
            },
        )

with detail_col:
    if selected_candidate is None:
        section_header("候选人详情")
        st.info("在候选人列表中选择一名候选人，即可查看完整画像和评分依据。")
    else:
        selected_id = candidate_id(selected_candidate)
        selected_name = str(selected_candidate.get("候选人") or "未命名候选人").strip()
        selected_label = candidate_label_by_id.get(selected_id, selected_name)
        target_position = str(selected_candidate.get("目标岗位") or "目标岗位未填写").strip()
        detail_meta = (
            f"{target_position} · ID {selected_id}"
            if selected_label != selected_name
            else target_position
        )

        with st.spinner("正在加载候选人详情……"):
            detail_result = cached_candidate_evaluation_detail(
                selected_candidate["候选人ID"],
                scope,
                get_cache_nonce("candidate_evaluation_detail"),
                _token=token,
            )
        if not detail_result.ok:
            if is_authentication_error(detail_result):
                expire_and_redirect("登录状态已失效，请重新登录后查看候选人详情。")
            section_header("候选人详情", detail_meta)
            st.error(detail_result.get("message", "候选人详情加载失败，请稍后重试。"))
            if st.button(
                "重新加载详情",
                icon=":material/refresh:",
                key=f"talent_pool_detail_retry_{selected_id}",
            ):
                bump_cache_nonce("candidate_evaluation_detail")
                st.rerun()
        else:
            detail = detail_result["data"]
            section_header("候选人详情", detail_meta)
            st.subheader(detail["candidateName"])
            overview_tab, score_tab, experience_tab = st.tabs(["概览", "评估", "经历"])

            with overview_tab:
                contact_left, contact_right = st.columns(2, gap="small")
                contact_left.markdown(f"**电话：** {detail['phone']}")
                contact_right.markdown(f"**邮箱：** {detail['email']}")
                st.markdown(f"**核心技能：** {join_items(detail['skills'])}")
                st.markdown(f"**推荐说明：** {detail['recommendationSummary']}")
                if detail["risks"]:
                    st.warning(f"风险提示：{join_items(detail['risks'])}")
                else:
                    st.caption("当前无已记录的风险提示。")

            with score_tab:
                if detail["finalScore"] is None:
                    st.info("该候选人尚未生成评分。")
                else:
                    st.progress(
                        max(0.0, min(100.0, detail["finalScore"])) / 100,
                        text=f"岗位匹配度 {detail['finalScore']:.1f} 分",
                    )
                st.markdown(f"**匹配等级：** {detail['matchLevel']}")
                st.markdown(f"**推荐结论：** {detail['screeningStatus']}")
                score_items = detail["scoreItems"]
                if score_items:
                    st.dataframe(
                        pd.DataFrame(score_items),
                        width="stretch",
                        hide_index=True,
                        key="talent_pool_score_items",
                        height=220,
                    )
                else:
                    st.caption("暂无评分维度明细。")

            with experience_tab:
                st.markdown(f"**教育经历：** {join_items(detail['education'])}")
                st.markdown(f"**项目经历：** {join_items(detail['projects'])}")
                st.markdown(f"**实习经历：** {join_items(detail['internships'])}")
