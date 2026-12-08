from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import streamlit as st

from src.cached_api import (
    cached_backend_jobs,
    cached_candidate_evaluation_detail,
    cached_candidate_evaluations,
    cached_interviewers,
    cached_interview_rooms,
    cached_interview_schedules,
    token_scope,
)
from src.config import APP_TITLE
from src.interview_api import create_interview_room
from src.interview_api import generate_personalized_interview_questions, schedule_interview
from src.state import (
    bump_cache_nonce,
    expire_and_redirect,
    get_cache_nonce,
    init_session_state,
    is_authentication_error,
    require_authenticated_user,
)
from src.styles import (
    apply_global_styles,
    hero,
    recruitment_flow,
    section_header,
    sidebar_user_summary,
)
from src.workbench import duplicate_candidate_name_keys


ROLE_WORKFLOW_VIEWS = {
    "hr": ["岗位匹配评分", "面试问题建议", "面试安排"],
    "admin": ["岗位匹配评分"],
}
WORKFLOW_JOB_KEY = "workflow_selected_job"
WORKFLOW_JOB_SYNC_KEY = "workflow_selected_job_synced_id"
WORKFLOW_NOTICE_KEY = "workflow_notice"


st.set_page_config(
    page_title=f"流程中心 | {APP_TITLE}",
    page_icon="🧾",
    layout="wide",
    initial_sidebar_state="expanded",
)
init_session_state()
current_user = require_authenticated_user({"hr", "admin"})
current_role = str(current_user.get("role") or "employee")
views = ROLE_WORKFLOW_VIEWS.get(current_role, [])
if not views:
    st.session_state.api_notice = "当前账号无权访问流程中心。"
    st.switch_page("pages/2_AI_Chat.py")
    st.stop()

apply_global_styles()
sidebar_user_summary("pages/3_Workflows.py")
hero("流程中心", "查看候选人评估、生成面试问题，并在资源可用时安排面试。")
recruitment_flow("workflow")


def optional_int(value) -> int | None:
    try:
        if value in ("", None):
            return None
        return int(value)
    except (TypeError, ValueError):
        return None


def dataframe_height(row_count: int, *, minimum: int = 150, maximum: int = 420) -> int:
    return min(maximum, max(minimum, 44 + row_count * 35))


def next_action_for_score(score) -> str:
    try:
        numeric_score = float(score)
    except (TypeError, ValueError):
        return "继续复核"
    return "安排面试" if numeric_score > 85 else "继续复核"


def show_authentication_expired(message: str) -> None:
    expire_and_redirect(message)


def refresh_workflow_data() -> None:
    bump_cache_nonce(
        "backend_jobs",
        "candidate_evaluations",
        "candidate_evaluation_detail",
        "interview_resources",
        "interview_schedules",
    )


def load_workflow_jobs(token: str):
    return cached_backend_jobs(
        token_scope(token),
        get_cache_nonce("backend_jobs"),
        _token=token,
    )


def load_workflow_evaluations(job_id: int | str, token: str):
    return cached_candidate_evaluations(
        job_id,
        token_scope(token),
        get_cache_nonce("candidate_evaluations"),
        _token=token,
    )


def load_candidate_detail(candidate_id: int | str, token: str):
    return cached_candidate_evaluation_detail(
        candidate_id,
        token_scope(token),
        get_cache_nonce("candidate_evaluation_detail"),
        _token=token,
    )


def load_interview_schedules(job_id: int | str, token: str):
    return cached_interview_schedules(
        job_id,
        token_scope(token),
        get_cache_nonce("interview_schedules"),
        _token=token,
    )


def load_interviewers(token: str):
    return cached_interviewers(
        token_scope(token),
        get_cache_nonce("interview_resources"),
        _token=token,
    )


def load_interview_rooms(token: str):
    return cached_interview_rooms(
        token_scope(token),
        get_cache_nonce("interview_resources"),
        _token=token,
    )


def backend_job_options(jobs: list[dict]) -> dict[str, dict]:
    name_counts: dict[str, int] = {}
    for job in jobs:
        job_name = str(job.get("job_name") or "未命名岗位")
        name_counts[job_name] = name_counts.get(job_name, 0) + 1

    options: dict[str, dict] = {}
    for job in jobs:
        job_name = str(job.get("job_name") or "未命名岗位")
        label = job_name
        if name_counts[job_name] > 1:
            label = f"{job_name}（ID {job.get('backend_id', '-')}）"
        options[label] = job
    return options


def candidate_options_from_rows(rows: list[dict]) -> dict[str, dict]:
    return {f"{row['候选人']}（ID {row['候选人ID']}）": row for row in rows}


def join_detail_items(items: list[str]) -> str:
    return "；".join(items) if items else "-"


def set_workflow_notice(level: str, message: str) -> None:
    st.session_state[WORKFLOW_NOTICE_KEY] = {"level": level, "message": message}


def show_workflow_notice() -> None:
    notice = st.session_state.pop(WORKFLOW_NOTICE_KEY, None)
    if not isinstance(notice, dict) or not notice.get("message"):
        return
    if notice.get("level") == "success":
        st.success(notice["message"])
    elif notice.get("level") == "warning":
        st.warning(notice["message"])
    else:
        st.error(notice["message"])


def schedule_failure_message(result) -> str:
    message = str(result.get("message") or "面试安排提交失败。").strip()
    parts = [message]
    if any(fragment in message for fragment in ("满足约束", "可用时间", "面试时间")):
        parts.append("可尝试扩大日期范围，或选择其他面试官和会议室。")
    if "写入数据库" not in message:
        parts.append("本次安排没有写入数据库。")
    return " ".join(parts)


def normalized_job_id(job: dict | None) -> str:
    if not job:
        return ""
    value = job.get("backend_id") or job.get("id")
    return "" if value is None else str(value).strip()


def handle_job_result_error(job_result, key: str) -> None:
    if is_authentication_error(job_result):
        show_authentication_expired("登录状态已失效，请重新登录后查看招聘岗位。")
    if job_result.get("status_code") == 403:
        st.error("当前账号无权查看招聘岗位。")
    else:
        st.error(job_result.get("message") or "招聘岗位加载失败，请稍后刷新重试。")
    if st.button("重新加载岗位", icon=":material/refresh:", key=key):
        bump_cache_nonce("backend_jobs")


def select_job_and_evaluations(token: str, *, key_prefix: str):
    with st.spinner("正在加载招聘岗位……"):
        job_result = load_workflow_jobs(token)
    backend_jobs = (job_result.get("data") or []) if job_result.ok else []
    if not job_result.ok:
        handle_job_result_error(job_result, f"{key_prefix}_reload_jobs")
        return None, []
    if not backend_jobs:
        st.info("数据库中暂无招聘岗位，请先创建岗位并接收候选人简历。")
        return None, []

    job_options = backend_job_options(backend_jobs)
    option_labels = list(job_options)
    shared_job_id = str(st.session_state.get("selected_backend_job_id") or "").strip()
    preferred_label = next(
        (
            label
            for label, job in job_options.items()
            if shared_job_id and normalized_job_id(job) == shared_job_id
        ),
        option_labels[0],
    )
    if (
        st.session_state.get(WORKFLOW_JOB_SYNC_KEY) != shared_job_id
        or st.session_state.get(WORKFLOW_JOB_KEY) not in job_options
    ):
        st.session_state[WORKFLOW_JOB_KEY] = preferred_label

    selected_job_label = st.selectbox(
        "目标岗位",
        option_labels,
        key=WORKFLOW_JOB_KEY,
    )
    selected_job = job_options[selected_job_label]
    selected_job_id = normalized_job_id(selected_job)
    st.session_state.selected_backend_job_id = selected_job_id
    st.session_state[WORKFLOW_JOB_SYNC_KEY] = selected_job_id

    with st.spinner("正在加载候选人评分……"):
        evaluation_result = load_workflow_evaluations(selected_job["backend_id"], token)
    if not evaluation_result.ok:
        if is_authentication_error(evaluation_result):
            show_authentication_expired("登录状态已失效，请重新登录后查看候选人评分。")
        st.error(evaluation_result.get("message") or "候选人评分加载失败，请稍后刷新重试。")
        if st.button("重新加载评分", icon=":material/refresh:", key=f"{key_prefix}_reload_evaluations"):
            bump_cache_nonce("candidate_evaluations")
        return selected_job, []
    return selected_job, evaluation_result.get("data") or []


def filtered_evaluations(
    rows: list[dict],
    *,
    minimum_score: int,
    match_level: str,
    candidate_keyword: str,
) -> list[dict]:
    keyword = candidate_keyword.strip().casefold()
    filtered: list[dict] = []
    for row in rows:
        score = row.get("综合评分")
        if score is None and minimum_score > 0:
            continue
        if score is not None and float(score) < minimum_score:
            continue
        if match_level != "全部" and row.get("匹配等级") != match_level:
            continue
        if keyword and keyword not in str(row.get("候选人") or "").casefold():
            continue
        filtered.append(row)
    return sorted(
        filtered,
        key=lambda item: item.get("综合评分") if item.get("综合评分") is not None else -1,
        reverse=True,
    )


def render_score_detail(selected_candidate: dict, token: str) -> None:
    candidate_id = selected_candidate["候选人ID"]
    detail_result = load_candidate_detail(candidate_id, token)
    if not detail_result.ok:
        if is_authentication_error(detail_result):
            show_authentication_expired("登录状态已失效，请重新登录后查看候选人评分详情。")
        section_header("评分详情", f"候选人 ID {candidate_id}")
        st.error(detail_result.get("message") or "候选人评分详情加载失败，请稍后重试。")
        return

    detail = detail_result.get("data") or {}
    candidate_name = detail.get("candidateName") or selected_candidate.get("候选人") or "候选人"
    section_header("评分详情", candidate_name)
    st.caption(detail.get("jobTitle") or selected_candidate.get("目标岗位") or "-")

    final_score = detail.get("finalScore")
    if final_score is None:
        st.info("该候选人尚未生成评分。")
    else:
        progress_value = max(0.0, min(100.0, float(final_score))) / 100
        st.progress(progress_value, text=f"岗位匹配度 {float(final_score):.1f} 分")

    status_col, recommendation_col = st.columns(2, gap="small")
    status_col.markdown(f"**匹配等级**  \n{detail.get('matchLevel') or '-'}")
    recommendation_col.markdown(f"**推荐结论**  \n{detail.get('screeningStatus') or '-'}")
    st.markdown(f"**推荐说明：** {detail.get('recommendationSummary') or '-'}")
    risks = detail.get("risks") or []
    if risks:
        st.warning(f"风险提示：{join_detail_items(risks)}")
    else:
        st.caption("当前没有已记录的风险提示。")

    score_items = detail.get("scoreItems") or []
    if score_items:
        st.dataframe(
            pd.DataFrame(score_items),
            width="stretch",
            hide_index=True,
            height=dataframe_height(len(score_items), maximum=220),
            key="workflow_score_items",
        )

    with st.expander("查看候选人画像"):
        st.caption(f"{detail.get('phone') or '-'} · {detail.get('email') or '-'}")
        st.markdown(f"**核心技能：** {join_detail_items(detail.get('skills') or [])}")
        st.markdown(f"**教育经历：** {join_detail_items(detail.get('education') or [])}")
        st.markdown(f"**项目经历：** {join_detail_items(detail.get('projects') or [])}")
        st.markdown(f"**实习经历：** {join_detail_items(detail.get('internships') or [])}")


def render_score_view(token: str) -> None:
    section_header("岗位匹配评分", "筛选候选人并查看评分依据")
    selected_job, evaluation_rows = select_job_and_evaluations(token, key_prefix="interview_score")
    if not selected_job:
        return
    if not evaluation_rows:
        st.info("当前岗位暂无候选人评分记录。完成简历解析后，评分会显示在这里。")
        return

    search_col, score_col, level_col = st.columns([1.6, 1.1, 1.0], gap="small")
    with search_col:
        candidate_keyword = st.text_input(
            "候选人搜索",
            placeholder="输入候选人姓名",
            key="interview_score_candidate_search",
        )
    with score_col:
        minimum_score = st.slider(
            "最低评分",
            min_value=0,
            max_value=100,
            value=70,
            step=5,
            key="interview_score_minimum",
        )
    with level_col:
        match_level = st.selectbox(
            "匹配等级",
            ["全部", "高匹配", "中匹配", "低匹配", "未评分"],
            key="interview_score_level",
        )

    filtered = filtered_evaluations(
        evaluation_rows,
        minimum_score=minimum_score,
        match_level=match_level,
        candidate_keyword=candidate_keyword,
    )
    if not filtered:
        st.info("当前筛选条件下没有候选人，请调整条件后重试。")
        return

    list_col, detail_col = st.columns([0.6, 0.4], gap="medium")
    with list_col:
        section_header("候选人排序", f"显示 {len(filtered)} / {len(evaluation_rows)} 人")
        table_rows = [
            {
                "候选人": row.get("候选人") or "-",
                "综合评分": row.get("综合评分"),
                "匹配等级": row.get("匹配等级") or "-",
                "推荐结论": row.get("推荐结论") or "-",
            }
            for row in filtered
        ]
        st.dataframe(
            pd.DataFrame(table_rows),
            width="stretch",
            hide_index=True,
            height=dataframe_height(len(table_rows)),
            row_height=35,
            key="workflow_candidate_scores",
            column_config={
                "候选人": st.column_config.TextColumn("候选人", width="medium"),
                "综合评分": st.column_config.NumberColumn("综合评分", format="%.1f"),
                "匹配等级": st.column_config.TextColumn("匹配等级", width="small"),
                "推荐结论": st.column_config.TextColumn("推荐结论", width="small"),
            },
        )

    with detail_col:
        candidate_options = candidate_options_from_rows(filtered)
        option_labels = list(candidate_options)
        if st.session_state.get("interview_score_candidate") not in candidate_options:
            st.session_state["interview_score_candidate"] = option_labels[0]
        selected_candidate_label = st.selectbox(
            "查看评分详情",
            option_labels,
            key="interview_score_candidate",
        )
        render_score_detail(candidate_options[selected_candidate_label], token)


def render_questions_view(token: str) -> None:
    section_header("面试问题建议", "通过后端 Agent 按需生成")
    setup_col, result_col = st.columns([0.4, 0.6], gap="medium")
    current_signature = None
    question_candidates: list[dict] = []
    question_generation_blocked = False

    with setup_col:
        section_header("生成设置", "候选人与目标岗位")
        _, question_candidates = select_job_and_evaluations(token, key_prefix="question")
        if question_candidates:
            duplicate_name_keys = duplicate_candidate_name_keys(question_candidates)
            candidate_options = candidate_options_from_rows(question_candidates)
            option_labels = list(candidate_options)
            if st.session_state.get("question_candidate") not in candidate_options:
                st.session_state["question_candidate"] = option_labels[0]
            selected_label = st.selectbox("候选人", option_labels, key="question_candidate")
            selected_candidate = candidate_options[selected_label]
            candidate_name = selected_candidate["候选人"]
            target_position = selected_candidate["目标岗位"]
            candidate_id = selected_candidate.get("候选人ID")
            question_generation_blocked = candidate_name.strip().casefold() in duplicate_name_keys
            st.text_input(
                "面试岗位",
                value=target_position,
                disabled=True,
                key="question_position",
            )
            if question_generation_blocked:
                st.warning(
                    f"当前岗位存在多名同名候选人“{candidate_name}”。面试问题服务暂时只能按姓名匹配，"
                    f"无法确认使用的是候选人 ID {candidate_id} 的简历，因此已暂停生成。"
                )
            current_signature = (candidate_id, target_position)
            if st.button(
                "生成面试问题",
                icon=":material/auto_awesome:",
                type="primary",
                width="stretch",
                key="generate_interview_questions",
                disabled=question_generation_blocked,
            ):
                generated = generate_personalized_interview_questions(
                    candidate_name,
                    target_position,
                    candidate_id=candidate_id,
                    token=token,
                    user_id=current_user.get("backend_id") or current_user.get("id"),
                    user_role=current_role,
                )
                if is_authentication_error(generated):
                    show_authentication_expired("登录状态已失效，请重新登录后再生成面试问题。")
                questions = (generated.get("data") or {}).get("questions") or []
                st.session_state["generated_interview_questions"] = questions
                st.session_state["generated_interview_signature"] = current_signature
                if generated.ok and questions:
                    st.success("已生成面试问题建议。")
                else:
                    st.warning(
                        generated.get("message")
                        or "暂时无法生成面试问题，请检查候选人的简历解析和岗位 JD。"
                    )
        else:
            st.info("当前岗位暂无候选人，请先接收并解析简历。")

    with result_col:
        section_header("问题清单", "仅在点击生成后更新")
        if not question_candidates:
            st.info("选择包含候选人的岗位后，可在左侧生成面试问题。")
        elif question_generation_blocked:
            st.info("同名候选人尚无法安全匹配简历，当前不会生成或展示面试问题。")
        elif st.session_state.get("generated_interview_signature") != current_signature:
            st.info("当前选择已变化，请点击生成面试问题。")
        else:
            question_rows = [
                {"序号": index, **question}
                for index, question in enumerate(
                    st.session_state.get("generated_interview_questions", []),
                    start=1,
                )
            ]
            if question_rows:
                st.dataframe(
                    pd.DataFrame(question_rows),
                    width="stretch",
                    hide_index=True,
                    key="workflow_interview_questions",
                    height=dataframe_height(len(question_rows), maximum=360),
                    row_height=52,
                    column_config={
                        "序号": st.column_config.NumberColumn("序号", width="small"),
                        "问题": st.column_config.TextColumn("问题", width="large"),
                    },
                )
            else:
                st.info("暂未生成面试问题，请检查候选人简历和岗位 JD 后重试。")


def render_interviewer_control(token: str) -> int:
    interviewer_result = load_interviewers(token)
    if is_authentication_error(interviewer_result):
        show_authentication_expired("登录状态已失效，请重新登录后再安排面试。")

    interviewers = (interviewer_result.get("data") or []) if interviewer_result.ok else []
    interviewer_options = {
        f"{item.get('name') or '未命名面试官'} · {item.get('department') or item.get('role') or '面试官'}": int(item["id"])
        for item in interviewers
        if optional_int(item.get("id")) is not None
    }
    if interviewer_options:
        selected_interviewer = st.selectbox(
            "面试官",
            list(interviewer_options),
            key="interview_interviewer",
        )
        return interviewer_options[selected_interviewer]

    if not interviewer_result.ok:
        st.warning(interviewer_result.get("message") or "面试官资源加载失败，请核对后手动输入。")
    else:
        st.info("当前没有可用面试官，请核对人员 ID 后手动输入。")
    default_id = optional_int(current_user.get("backend_id") or current_user.get("id")) or 1
    return int(
        st.number_input(
            "面试官用户 ID",
            min_value=1,
            value=default_id,
            step=1,
            key="interview_interviewer_id",
        )
    )


def render_room_control(token: str) -> int | None:
    room_result = load_interview_rooms(token)
    if is_authentication_error(room_result):
        show_authentication_expired("登录状态已失效，请重新登录后再安排面试。")

    rooms = (room_result.get("data") or []) if room_result.ok else []
    room_options = {
        item.get("roomName") or f"会议室 #{item.get('id')}": int(item["id"])
        for item in rooms
        if optional_int(item.get("id")) is not None
    }
    if room_options:
        selected_room = st.selectbox("会议室", list(room_options), key="interview_room")
        return room_options[selected_room]

    if not room_result.ok:
        st.error(room_result.get("message") or "会议室资源加载失败，请稍后重试。")
        if st.button(
            "重新加载会议室",
            icon=":material/refresh:",
            width="stretch",
            key="reload_interview_rooms",
        ):
            bump_cache_nonce("interview_resources")
            st.rerun()
        return None

    st.warning("数据库中暂无可用会议室，请先新增会议室后再安排面试。")
    room_name = st.text_input(
        "会议室名称",
        placeholder="例如：A-301",
        max_chars=100,
        key="new_interview_room_name",
    )
    if st.button(
        "新增会议室",
        icon=":material/add_business:",
        width="stretch",
        disabled=not room_name.strip(),
        key="create_interview_room",
    ):
        with st.spinner("正在新增会议室..."):
            create_result = create_interview_room(room_name, token=token)
        if create_result.ok:
            created_room = create_result.get("data") or {}
            created_name = str(created_room.get("roomName") or room_name).strip()
            bump_cache_nonce("interview_resources")
            st.session_state["interview_room"] = created_name
            set_workflow_notice("success", f"会议室“{created_name}”已新增并选中。")
            st.rerun()
        elif is_authentication_error(create_result):
            show_authentication_expired(
                "登录状态已失效，请重新登录后再新增会议室。本次操作没有写入数据库。"
            )
        else:
            message = create_result.get("message") or "新增会议室失败。"
            if "写入数据库" not in message:
                message = f"{message} 本次操作没有写入数据库。"
            st.error(message)
    return None


def render_interview_status(
    selected_job: dict,
    interview_candidates: list[dict],
    selected_candidate: dict,
    token: str,
) -> None:
    job_id = selected_candidate.get("岗位ID") or selected_job.get("backend_id")
    section_header("面试状态", selected_job.get("job_name") or "当前岗位")
    schedule_rows: list[dict] = []
    schedules_result = load_interview_schedules(job_id, token)
    if is_authentication_error(schedules_result):
        show_authentication_expired("登录状态已失效，请重新登录后查看面试安排。")
    if not schedules_result.ok:
        st.error(schedules_result.get("message") or "面试安排加载失败，请稍后刷新重试。")
    else:
        names_by_id = {
            str(row.get("候选人ID")): row.get("候选人") or "候选人"
            for row in interview_candidates
        }
        for item in schedules_result.get("data") or []:
            schedule_rows.append(
                {
                    "候选人": names_by_id.get(
                        str(item.get("candidateId")),
                        f"候选人 #{item.get('candidateId', '-')}",
                    ),
                    "面试时间": (
                        f"{item.get('interviewDate', '-')} "
                        f"{str(item.get('startTime', '-'))[:5]}"
                    ),
                    "面试官": item.get("interviewerId", "-"),
                    "状态": item.get("status", "-"),
                }
            )

    if schedule_rows:
        st.dataframe(
            pd.DataFrame(schedule_rows),
            width="stretch",
            hide_index=True,
            key="workflow_interview_rows",
            height=dataframe_height(len(schedule_rows), maximum=300),
            row_height=35,
            column_config={
                "候选人": st.column_config.TextColumn("候选人", width="medium"),
                "面试时间": st.column_config.TextColumn("面试时间", width="medium"),
                "面试官": st.column_config.TextColumn("面试官", width="small"),
                "状态": st.column_config.TextColumn("状态", width="small"),
            },
        )
    elif schedules_result.ok:
        st.info("当前岗位暂无面试安排。")

    section_header("待推进候选人", f"共 {len(interview_candidates)} 人")
    pending_rows = [
        {
            "候选人": item.get("候选人") or "-",
            "评分": item.get("综合评分"),
            "建议": item.get("推荐结论") or "-",
            "下一步": next_action_for_score(item.get("综合评分")),
        }
        for item in interview_candidates
    ]
    st.dataframe(
        pd.DataFrame(pending_rows),
        width="stretch",
        hide_index=True,
        key="workflow_pending_candidates",
        height=dataframe_height(len(pending_rows), maximum=300),
        row_height=35,
        column_config={
            "候选人": st.column_config.TextColumn("候选人", width="medium"),
            "评分": st.column_config.NumberColumn("评分", format="%.1f"),
            "建议": st.column_config.TextColumn("建议", width="small"),
            "下一步": st.column_config.TextColumn("下一步", width="small"),
        },
    )


def render_interview_view(token: str) -> None:
    section_header("面试安排", "选择候选人、日期范围和可用资源")
    selected_job, interview_candidates = select_job_and_evaluations(token, key_prefix="interview")
    if not selected_job:
        return
    if not interview_candidates:
        st.info("当前岗位暂无候选人，请先接收并解析简历。")
        return

    candidate_options = candidate_options_from_rows(interview_candidates)
    option_labels = list(candidate_options)
    if st.session_state.get("interview_candidate") not in candidate_options:
        st.session_state["interview_candidate"] = option_labels[0]
    selected_label = st.selectbox("候选人", option_labels, key="interview_candidate")
    selected_candidate = candidate_options[selected_label]
    candidate_name = selected_candidate["候选人"]
    target_position = selected_candidate["目标岗位"]
    candidate_id = selected_candidate.get("候选人ID")
    job_id = selected_candidate.get("岗位ID") or selected_job.get("backend_id")

    form_col, status_col = st.columns([0.38, 0.62], gap="medium")
    with form_col:
        section_header("安排设置", candidate_name)
        st.text_input(
            "面试岗位",
            value=target_position,
            disabled=True,
            key="interview_position",
        )
        today = date.today()
        earliest_date = st.date_input(
            "最早面试日期",
            value=today,
            min_value=today,
            key="interview_earliest_date",
        )
        latest_date = st.date_input(
            "最晚面试日期",
            value=today + timedelta(days=7),
            min_value=today,
            key="interview_latest_date",
        )
        duration_minutes = st.selectbox(
            "面试时长",
            [30, 60, 90, 120],
            index=1,
            format_func=lambda value: f"{value} 分钟",
            key="interview_duration_minutes",
        )
        interviewer_id = render_interviewer_control(token)
        room_id = render_room_control(token)

        if st.button(
            "确认安排面试",
            icon=":material/event_available:",
            type="primary",
            width="stretch",
            disabled=room_id is None,
            key="submit_interview_schedule",
        ):
            if latest_date < earliest_date:
                st.error("最晚面试日期不能早于最早面试日期。本次安排没有写入数据库。")
            else:
                with st.spinner("正在提交面试安排..."):
                    result = schedule_interview(
                        candidate_name,
                        target_position,
                        earliest_date,
                        latest_date,
                        duration_minutes,
                        interviewer_id,
                        room_id,
                        token=token,
                        candidate_id=candidate_id,
                        job_id=job_id,
                    )
                if result.ok:
                    bump_cache_nonce("interview_schedules", "recruitment_dashboard")
                    scheduled = result.get("data") or {}
                    st.session_state.last_interview_schedule = {
                        "candidate": candidate_name,
                        "position": target_position,
                        "time": scheduled.get("interviewTime", "-"),
                        "interviewer_id": scheduled.get("interviewerId", interviewer_id),
                        "room_id": scheduled.get("roomId", room_id),
                        "ok": True,
                    }
                    set_workflow_notice(
                        "success",
                        f"{candidate_name} 的 {target_position} 面试已安排在 "
                        f"{scheduled.get('interviewTime', '-')}。",
                    )
                    st.rerun()
                elif is_authentication_error(result):
                    show_authentication_expired(
                        "登录状态已失效，请重新登录后再安排面试。本次安排没有写入数据库。"
                    )
                else:
                    st.error(schedule_failure_message(result))

        last_schedule = st.session_state.get("last_interview_schedule")
        if last_schedule:
            st.caption(
                "最近提交："
                f"{last_schedule['candidate']} / {last_schedule['position']} / "
                f"{last_schedule['time']} / "
                f"面试官 #{last_schedule.get('interviewer_id', '-')} / "
                f"会议室 #{last_schedule.get('room_id', '-')}"
            )

    with status_col:
        render_interview_status(
            selected_job,
            interview_candidates,
            selected_candidate,
            token,
        )


token = st.session_state.get("token", "")
workspace_col, refresh_col, resume_col = st.columns(
    [0.68, 0.16, 0.16],
    gap="small",
    vertical_alignment="bottom",
)
with workspace_col:
    section_header("流程工作区", "评分、问题与排期")
with refresh_col:
    if st.button(
        "刷新数据",
        icon=":material/refresh:",
        width="stretch",
        key="refresh_workflow_data",
    ):
        refresh_workflow_data()
        st.session_state["workflow_refresh_notice"] = True
with resume_col:
    if current_role == "hr" and st.button(
        "接收更多简历",
        icon=":material/upload_file:",
        width="stretch",
        key="workflow_to_resume_intake",
    ):
        st.switch_page("pages/4_File_Upload.py")

if st.session_state.get("workflow_active_view") not in views:
    st.session_state["workflow_active_view"] = views[0]
active_view = st.segmented_control(
    "流程环节",
    views,
    key="workflow_active_view",
    width="stretch",
    label_visibility="collapsed",
)
show_workflow_notice()

if active_view == "岗位匹配评分":
    render_score_view(token)
elif active_view == "面试问题建议":
    render_questions_view(token)
else:
    render_interview_view(token)

if st.session_state.pop("workflow_refresh_notice", False):
    st.toast("流程数据已更新。")
