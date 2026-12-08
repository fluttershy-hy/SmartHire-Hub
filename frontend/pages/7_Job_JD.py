import pandas as pd
import streamlit as st

from src.cached_api import cached_backend_jobs, token_scope
from src.config import APP_TITLE
from src.jobs_api import create_backend_job, import_backend_job_jd, update_backend_job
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


st.set_page_config(
    page_title=f"岗位 JD 管理 | {APP_TITLE}",
    page_icon="🧩",
    layout="wide",
    initial_sidebar_state="expanded",
)
init_session_state()
require_authenticated_user({"hr", "admin"})
apply_global_styles()
sidebar_user_summary("pages/7_Job_JD.py")

hero("岗位 JD 管理", "维护岗位职责和技能要求，为简历解析与候选人评分提供统一依据。")
recruitment_flow("job")


def _job_matches(item: dict, keyword: str) -> bool:
    normalized_keyword = keyword.strip().casefold()
    if not normalized_keyword:
        return True
    searchable_text = " ".join(
        [
            str(item.get("job_name") or ""),
            " ".join(item.get("required_skills") or []),
            " ".join(item.get("bonus_items") or []),
            str(item.get("responsibilities") or ""),
        ]
    ).casefold()
    return normalized_keyword in searchable_text


def _job_table_rows(items: list[dict]) -> list[dict]:
    return [
        {
            "岗位名称": item["job_name"],
            "必备技能": "、".join(item["required_skills"]) or "-",
            "加分技能": "、".join(item["bonus_items"]) or "-",
        }
        for item in items
    ]


def _job_validation_errors(job_name: str, responsibilities: str) -> list[str]:
    errors = []
    if not job_name.strip():
        errors.append("请输入岗位名称。")
    if not responsibilities.strip():
        errors.append("请输入岗位职责或 JD 正文。")
    return errors


def _show_job_write_error(result, fallback_message: str) -> None:
    if is_authentication_error(result):
        expire_and_redirect("登录状态已失效，请重新登录后再管理岗位 JD。")
    st.error(result.get("message") or fallback_message)


def _render_create_job_form(token: str) -> None:
    section_header("新增岗位", "写入招聘岗位数据库")
    with st.form("create_backend_job_form"):
        job_name = st.text_input("岗位名称", placeholder="例如：数据工程师")
        responsibilities = st.text_area(
            "岗位职责 / JD 正文",
            height=180,
            placeholder="描述岗位职责、任职要求等内容",
        )
        required_skills = st.text_input(
            "必备技能",
            placeholder="使用逗号或顿号分隔，例如：Python、SQL、Spark",
        )
        bonus_items = st.text_input(
            "加分技能",
            placeholder="使用逗号或顿号分隔，例如：Airflow、Docker",
        )
        submitted = st.form_submit_button(
            "新增并写入数据库",
            icon=":material/add:",
            type="primary",
            width="stretch",
        )

    if not submitted:
        return
    validation_errors = _job_validation_errors(job_name, responsibilities)
    if validation_errors:
        st.error(" ".join(validation_errors))
        return
    with st.spinner("正在新增岗位 JD..."):
        result = create_backend_job(
            {
                "job_name": job_name,
                "responsibilities": responsibilities,
                "required_skills": required_skills,
                "bonus_items": bonus_items,
            },
            token,
        )
    if not result.ok:
        _show_job_write_error(result, "岗位 JD 新增失败。")
        return

    created = result.get("data") or {}
    st.session_state.selected_backend_job_id = str(created.get("id", ""))
    st.session_state["job_workspace_notice"] = "岗位 JD 已写入数据库。"
    st.session_state["job_workspace_next_mode"] = "岗位详情"
    bump_cache_nonce("backend_jobs", "recruitment_dashboard")
    st.rerun()


def _render_edit_job_form(selected_job: dict | None, token: str) -> None:
    if selected_job is None:
        section_header("岗位详情")
        st.info("从左侧岗位列表选择一项后，可查看并修改完整 JD。")
        return

    backend_id = selected_job["backend_id"]
    section_header("岗位详情", selected_job["job_name"])
    with st.form(f"edit_backend_job_form_{backend_id}"):
        edit_job_name = st.text_input(
            "岗位名称",
            value=selected_job["job_name"],
            key=f"edit_job_name_{backend_id}",
        )
        edit_responsibilities = st.text_area(
            "岗位职责 / JD 正文",
            value=selected_job["responsibilities"],
            height=180,
            key=f"edit_job_responsibilities_{backend_id}",
        )
        edit_required_skills = st.text_input(
            "必备技能",
            value="、".join(selected_job["required_skills"]),
            key=f"edit_job_required_skills_{backend_id}",
        )
        edit_bonus_items = st.text_input(
            "加分技能",
            value="、".join(selected_job["bonus_items"]),
            key=f"edit_job_bonus_items_{backend_id}",
        )
        save_clicked = st.form_submit_button(
            "保存到数据库",
            icon=":material/save:",
            type="primary",
            width="stretch",
        )

    if not save_clicked:
        return
    validation_errors = _job_validation_errors(edit_job_name, edit_responsibilities)
    if validation_errors:
        st.error(" ".join(validation_errors))
        return
    with st.spinner("正在保存岗位 JD..."):
        result = update_backend_job(
            backend_id,
            {
                "job_name": edit_job_name,
                "responsibilities": edit_responsibilities,
                "required_skills": edit_required_skills,
                "bonus_items": edit_bonus_items,
            },
            token,
        )
    if not result.ok:
        _show_job_write_error(result, "岗位 JD 修改失败。")
        return

    st.session_state["job_workspace_notice"] = "岗位 JD 已更新到数据库。"
    bump_cache_nonce("backend_jobs", "recruitment_dashboard")
    st.rerun()


def _render_import_job_jds(token: str) -> None:
    section_header("导入 JD", "PDF、DOCX、TXT、MD")
    uploaded_jds = st.file_uploader(
        "选择岗位 JD 文件",
        type=["pdf", "docx", "txt", "md"],
        accept_multiple_files=True,
        key="backend_job_jd_uploads",
    )
    if st.button(
        "解析文件并写入数据库",
        icon=":material/upload_file:",
        type="primary",
        width="stretch",
        key="import_backend_job_jds",
    ):
        if not uploaded_jds:
            st.warning("请先选择岗位 JD 文件。")
        else:
            with st.spinner("正在解析并导入岗位 JD..."):
                import_results = [(file, import_backend_job_jd(file, token)) for file in uploaded_jds]
            authentication_failure = next(
                (result for _, result in import_results if is_authentication_error(result)),
                None,
            )
            if authentication_failure is not None:
                expire_and_redirect("登录状态已失效，请重新登录后再导入岗位 JD。")

            successes = [result for _, result in import_results if result.ok]
            failure_count = len(import_results) - len(successes)
            st.session_state["backend_job_jd_import_results"] = [
                {
                    "文件": file.name,
                    "结果": "成功" if result.ok else "失败",
                    "说明": result.get("message") or ("已写入数据库。" if result.ok else "导入失败。"),
                }
                for file, result in import_results
            ]
            if successes:
                latest = successes[-1].get("data") or {}
                st.session_state.selected_backend_job_id = str(latest.get("id", ""))
                st.session_state["job_workspace_notice"] = f"已将 {len(successes)} 个岗位 JD 写入数据库。"
                st.session_state["job_workspace_next_mode"] = "导入 JD" if failure_count else "岗位详情"
                bump_cache_nonce("backend_jobs", "recruitment_dashboard")
                st.rerun()

    stored_import_results = st.session_state.get("backend_job_jd_import_results") or []
    if not stored_import_results:
        return

    section_header("最近一次导入结果", f"共 {len(stored_import_results)} 个文件")
    success_count = sum(1 for item in stored_import_results if item.get("结果") == "成功")
    failure_count = len(stored_import_results) - success_count
    if success_count:
        st.success(f"成功写入 {success_count} 个岗位 JD。")
    if failure_count:
        st.warning(f"{failure_count} 个文件导入失败，未写入数据库。")
    st.dataframe(
        pd.DataFrame(stored_import_results),
        width="stretch",
        hide_index=True,
        key="backend_job_jd_import_result_rows",
        height=180,
        column_config={"说明": st.column_config.TextColumn("说明", width="large")},
    )


token = st.session_state.get("token", "")
if "selected_backend_job_id" not in st.session_state:
    st.session_state.selected_backend_job_id = ""

overview_col, refresh_col = st.columns([0.8, 0.2], vertical_alignment="bottom")
with overview_col:
    section_header("岗位概览", "岗位职责与技能配置")
with refresh_col:
    refresh_clicked = st.button(
        "刷新岗位",
        icon=":material/refresh:",
        width="stretch",
        key="refresh_backend_jobs",
    )
if refresh_clicked:
    bump_cache_nonce("backend_jobs")
    st.session_state["job_refresh_notice"] = True

with st.spinner("正在加载岗位列表……"):
    job_result = cached_backend_jobs(
        token_scope(token),
        get_cache_nonce("backend_jobs"),
        _token=token,
    )
if not job_result.ok:
    st.session_state.pop("job_refresh_notice", None)
    if is_authentication_error(job_result):
        expire_and_redirect("登录状态已失效，请重新登录后再管理岗位 JD。")
    if job_result.get("status_code") == 403 or job_result.get("error_type") == "authorization_error":
        st.error("当前账号无权管理岗位 JD，请使用 HR 或管理员账号。")
    else:
        error_message = str(
            job_result.get("message") or "招聘岗位加载失败，请稍后刷新重试。"
        ).strip()
        st.error(f"{error_message} 请点击“刷新岗位”重试。")
    st.stop()

if st.session_state.pop("job_refresh_notice", False):
    st.toast("岗位列表已更新。")

jobs = job_result.get("data") or []
valid_job_ids = {item["id"] for item in jobs}
if jobs and str(st.session_state.selected_backend_job_id) not in valid_job_ids:
    st.session_state.selected_backend_job_id = jobs[0]["id"]

workspace_notice = st.session_state.pop("job_workspace_notice", "")
if workspace_notice:
    st.success(workspace_notice)

with st.container(key="job_summary_metrics"):
    summary_cols = st.columns(3)
    summary_cols[0].metric("岗位总数", len(jobs))
    summary_cols[1].metric("必备技能已完善", sum(1 for item in jobs if item.get("required_skills")))
    summary_cols[2].metric("加分项已完善", sum(1 for item in jobs if item.get("bonus_items")))

list_col, workspace_col = st.columns([0.58, 0.42], gap="large")
selected_job = None
with list_col:
    section_header("岗位列表", f"共 {len(jobs)} 个岗位")
    if not jobs:
        st.info("当前还没有岗位 JD，请在操作区新增岗位或导入 JD 文件。")
    else:
        job_keyword = st.text_input(
            "搜索岗位",
            placeholder="输入岗位名称、技能或职责关键词",
            key="backend_job_search",
        )
        filtered_jobs = [item for item in jobs if _job_matches(item, job_keyword)]
        st.caption(f"显示 {len(filtered_jobs)} / {len(jobs)} 个岗位")
        if not filtered_jobs:
            st.info("当前搜索条件下没有岗位，请调整关键词。")
        else:
            selected_job = next(
                (
                    item
                    for item in filtered_jobs
                    if item["id"] == str(st.session_state.selected_backend_job_id)
                ),
                filtered_jobs[0],
            )
            selection = st.dataframe(
                pd.DataFrame(_job_table_rows(filtered_jobs)),
                width="stretch",
                hide_index=True,
                height=400,
                key="backend_job_table",
                on_select="rerun",
                selection_mode="single-row",
                column_config={
                    "岗位名称": st.column_config.TextColumn("岗位名称", width="medium"),
                    "必备技能": st.column_config.TextColumn("必备技能", width="medium"),
                    "加分技能": st.column_config.TextColumn("加分技能", width="medium"),
                },
            )
            selected_rows = selection.selection.rows
            if selected_rows and selected_rows[0] < len(filtered_jobs):
                selected_job = filtered_jobs[selected_rows[0]]
            st.session_state.selected_backend_job_id = selected_job["id"]
            st.caption(f"当前选择：{selected_job['job_name']}")

with workspace_col:
    modes = ["岗位详情", "新增岗位", "导入 JD"] if jobs else ["新增岗位", "导入 JD"]
    default_mode = "岗位详情" if jobs else "新增岗位"
    requested_mode = st.session_state.pop("job_workspace_next_mode", None)
    if requested_mode in modes:
        st.session_state["job_workspace_mode"] = requested_mode
    elif st.session_state.get("job_workspace_mode") not in modes:
        st.session_state["job_workspace_mode"] = default_mode

    mode = st.segmented_control(
        "岗位操作",
        modes,
        key="job_workspace_mode",
        width="stretch",
        label_visibility="collapsed",
    )
    if mode == "岗位详情":
        _render_edit_job_form(selected_job, token)
    elif mode == "新增岗位":
        _render_create_job_form(token)
    else:
        _render_import_job_jds(token)

if jobs and st.session_state.get("role") == "hr":
    section_header("下一步", "岗位已准备完成")
    next_step_col, next_action_col = st.columns([0.76, 0.24], vertical_alignment="center")
    with next_step_col:
        st.write("可以继续接收候选人简历，并使用当前岗位 JD 进行解析与评分。")
    with next_action_col:
        if st.button(
            "进入简历接收",
            icon=":material/arrow_forward:",
            type="primary",
            width="stretch",
            key="job_to_resume_intake",
        ):
            st.switch_page("pages/4_File_Upload.py")
