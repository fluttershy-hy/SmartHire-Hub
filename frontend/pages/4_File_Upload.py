from datetime import datetime

import pandas as pd
import streamlit as st

from src.resume_api import (
    ALLOWED_UPLOAD_EXTENSIONS,
    MAX_CONCURRENT_RESUME_UPLOADS,
    MAX_UPLOAD_BYTES,
    reprocess_resume,
    upload_resume_batch,
    submit_resume_task, list_resume_tasks, get_resume_task, retry_resume_task, reprocess_resume_task,
)
from src.cached_api import cached_backend_jobs, token_scope
from src.config import APP_TITLE
from src.state import bump_cache_nonce, expire_and_redirect, get_cache_nonce, init_session_state, is_authentication_error, require_authenticated_user
from src.styles import apply_global_styles, hero, recruitment_flow, section_header, sidebar_user_summary


MAX_RESUME_UPLOAD_COUNT = 10
PARSED_RESULT_SELECTION_KEY = "resume_parsed_result_selection"
WORKSPACE_MODE_KEY = "resume_workspace_mode"
WORKSPACE_NEXT_MODE_KEY = "resume_workspace_next_mode"
WORKSPACE_NOTICE_KEY = "resume_workspace_notice"


def allowed_upload_types() -> list[str]:
    return [extension.lstrip(".") for extension in sorted(ALLOWED_UPLOAD_EXTENSIONS)]


def upload_limit_text() -> str:
    return f"单文件最大 {MAX_UPLOAD_BYTES // (1024 * 1024)}MB，一次最多 {MAX_RESUME_UPLOAD_COUNT} 份。"


def result_table_height(row_count: int) -> int:
    return min(360, max(140, 44 + max(0, row_count) * 34))


def validate_selected_resume_files(uploaded_files) -> list[str]:
    errors = []
    files = list(uploaded_files or [])
    if len(files) > MAX_RESUME_UPLOAD_COUNT:
        errors.append(f"一次最多上传 {MAX_RESUME_UPLOAD_COUNT} 份简历。")
    for file in files:
        suffix = "." + file.name.rsplit(".", 1)[-1].lower() if "." in file.name else ""
        if suffix not in ALLOWED_UPLOAD_EXTENSIONS:
            errors.append(f"{file.name}：不支持的文件类型。")
        if file.size <= 0:
            errors.append(f"{file.name}：文件不能为空。")
        if file.size > MAX_UPLOAD_BYTES:
            errors.append(f"{file.name}：超过 {MAX_UPLOAD_BYTES // (1024 * 1024)}MB 限制。")
    return errors


def show_authentication_expired(message: str) -> None:
    expire_and_redirect(message)


def build_selected_file_rows(uploaded_files) -> list[dict]:
    return [
        {
            "文件名": file.name,
            "文件类型": file.name.rsplit(".", 1)[-1].upper() if "." in file.name else "未知",
            "文件大小": round(file.size / 1024, 2),
            "状态": "待提交",
        }
        for file in uploaded_files or []
    ]


def build_result_rows(results: list[dict]) -> list[dict]:
    rows = []
    for item in results:
        result = item["result"]
        data = result.get("data") or {}
        try:
            match_score = float(data.get("matchScore"))
        except (TypeError, ValueError):
            match_score = None
        if match_score is not None and not 0 <= match_score <= 100:
            match_score = None
        rows.append(
            {
                "文件名": data.get("fileName", item["file"]),
                "候选人": data.get("candidateName", "-"),
                "目标岗位": data.get("targetPosition") or "-",
                "综合匹配评分": match_score,
                "结果": "成功" if result.ok else "失败",
            }
        )
    return rows


def format_resume_items(items: object, fields: list[str]) -> list[str]:
    if not isinstance(items, list):
        return []
    formatted = []
    for item in items:
        if isinstance(item, dict):
            values = [str(item.get(field, "")).strip() for field in fields]
            text = " · ".join(value for value in values if value)
        else:
            text = str(item).strip()
        if text:
            formatted.append(text)
    return formatted


def status_text(status: object) -> str:
    return {
        "RECOMMENDED": "建议进入面试",
        "PENDING_REVIEW": "建议人工复核",
        "NOT_RECOMMENDED": "暂不推荐",
    }.get(str(status or "").upper(), "待复核")


def compact_file_name(file_name: object, max_length: int = 40) -> str:
    text = str(file_name or "未命名文件").strip()
    if len(text) <= max_length:
        return text
    return f"{text[: max_length - 12]}...{text[-9:]}"


def build_parsed_result_options(results: list[dict]) -> dict[str, dict]:
    options: dict[str, dict] = {}
    for index, item in enumerate(results, start=1):
        data = item["result"].get("data") or {}
        parsed_resume = data.get("parsedResume") or {}
        candidate_name = parsed_resume.get("candidateName") or data.get("candidateName") or "候选人"
        candidate_id = data.get("candidateId")
        identity = f"候选人 ID {candidate_id}" if candidate_id is not None else f"第 {index} 份"
        file_name = compact_file_name(data.get("fileName", item["file"]))
        options[f"{index}. {candidate_name} · {identity} · {file_name}"] = item
    return options


def build_job_options(jobs: list[dict]) -> dict[str, dict]:
    name_counts: dict[str, int] = {}
    for job in jobs:
        job_name = str(job.get("job_name") or "未命名岗位")
        name_counts[job_name] = name_counts.get(job_name, 0) + 1

    options: dict[str, dict] = {}
    for job in jobs:
        job_name = str(job.get("job_name") or "未命名岗位")
        label = job_name
        if name_counts[job_name] > 1:
            label = f"{job_name} · ID {job.get('backend_id', '-')}"
        options[label] = job
    return options


def select_adjacent_parsed_result(option_labels: list[str], offset: int) -> None:
    if not option_labels:
        return
    current_label = st.session_state.get(PARSED_RESULT_SELECTION_KEY)
    current_index = option_labels.index(current_label) if current_label in option_labels else 0
    target_index = max(0, min(len(option_labels) - 1, current_index + offset))
    st.session_state[PARSED_RESULT_SELECTION_KEY] = option_labels[target_index]


def set_workspace_notice(level: str, message: str) -> None:
    st.session_state[WORKSPACE_NOTICE_KEY] = {"level": level, "message": message}


def show_workspace_notice() -> None:
    notice = st.session_state.pop(WORKSPACE_NOTICE_KEY, None)
    if not isinstance(notice, dict) or not notice.get("message"):
        return
    level = notice.get("level")
    if level == "success":
        st.success(notice["message"])
    elif level == "warning":
        st.warning(notice["message"])
    else:
        st.error(notice["message"])


def render_upload_workspace(backend_jobs: list[dict], token: str, job_result) -> None:
    async_mode = st.toggle("后台处理，可离开页面后继续", value=False, key="resume_async_mode")
    if async_mode:
        st.caption("上传后保存任务，后台完成解析、评分和推荐。任务进度可在本页恢复查看。")

    if not backend_jobs:
        if job_result.ok:
            section_header("接收简历", "需要可用的招聘岗位")
            st.info("数据库暂无招聘岗位，当前没有可用于接收简历的岗位。")
            if st.button(
                "前往岗位 JD 管理",
                icon=":material/arrow_back:",
                key="resume_to_job_setup",
            ):
                st.switch_page("pages/7_Job_JD.py")
        else:
            section_header("接收简历", "岗位数据暂不可用")
            st.info("请刷新岗位后重试；已有处理结果仍可继续查看。")
        return

    settings_col, upload_col = st.columns([0.36, 0.64], gap="medium")
    with settings_col:
        section_header("接收设置", "岗位与来源")
        job_options = build_job_options(backend_jobs)
        option_labels = list(job_options)
        selected_job_id = str(st.session_state.get("selected_backend_job_id", ""))
        selected_index = next(
            (
                index
                for index, label in enumerate(option_labels)
                if str(job_options[label].get("id", "")) == selected_job_id
            ),
            0,
        )
        selected_label = st.selectbox(
            "目标岗位",
            option_labels,
            index=selected_index,
            key="resume_target_job",
        )
        selected_job = job_options[selected_label]
        st.session_state.selected_backend_job_id = str(selected_job.get("id", ""))
        source_channel = st.selectbox(
            "简历来源",
            ["校园招聘", "内推", "招聘网站", "宣讲会", "其他渠道"],
        )
        receiver = st.text_input(
            "接收人",
            value=st.session_state.user.get("name", ""),
        ).strip()

        with st.expander("查看岗位职责与技能"):
            st.markdown("**岗位职责**")
            st.write(selected_job.get("responsibilities") or "暂未维护")
            st.markdown("**必备技能**")
            st.write("、".join(selected_job.get("required_skills", [])) or "暂未维护")
            st.markdown("**加分技能**")
            st.write("、".join(selected_job.get("bonus_items", [])) or "暂未维护")

    replacement_id = None
    if async_mode:
        choices = {"新建候选人": None}
        existing_tasks = list_resume_tasks(token)
        if existing_tasks.ok:
            for task in existing_tasks.get("data") or []:
                if task.get("jobId") == selected_job.get("backend_id"):
                    choices[f"更新候选人 {task['candidateId']} · {task['fileName']}"] = task["candidateId"]
        selected_candidate = st.selectbox("本次简历归属", list(choices), key="resume_async_candidate")
        replacement_id = choices[selected_candidate]

    with upload_col:
        section_header("上传队列", upload_limit_text())
        uploaded_files = st.file_uploader(
            "选择文件",
            type=allowed_upload_types(),
            accept_multiple_files=True,
            help=f"支持 {', '.join(allowed_upload_types()).upper()} 格式，{upload_limit_text()}",
        )
        if not uploaded_files:
            st.info("当前没有待提交的简历文件。")
            return

        selected_rows = build_selected_file_rows(uploaded_files)
        st.caption(f"已选择 {len(uploaded_files)} 份简历")
        st.dataframe(
            pd.DataFrame(selected_rows),
            width="stretch",
            hide_index=True,
            key="upload_selected_files",
            height=result_table_height(len(selected_rows)),
            column_config={
                "文件名": st.column_config.TextColumn("文件名", width="large"),
                "文件大小": st.column_config.NumberColumn("文件大小", format="%.2f KB"),
            },
        )

        validation_errors = validate_selected_resume_files(uploaded_files)
        if replacement_id is not None and len(uploaded_files) != 1:
            validation_errors.append("更新已有候选人时，请每次上传一份简历。")
        for error in validation_errors:
            st.error(error)

        if not st.button(
            f"上传并解析 {len(uploaded_files)} 份",
            icon=":material/upload_file:",
            type="primary",
            width="stretch",
            disabled=bool(validation_errors),
        ):
            return

        upload_files = [(file.name, file.getvalue()) for file in uploaded_files]
        upload_progress = st.progress(0.0, text=f"准备处理 0/{len(upload_files)} 份简历")

        def update_upload_progress(completed: int, total: int, file_name: str) -> None:
            upload_progress.progress(
                completed / total,
                text=f"已完成 {completed}/{total}：{file_name}",
            )

        try:
            task_options = {}
            if async_mode:
                from functools import partial
                task_options["upload_func"] = partial(submit_resume_task, candidate_id=replacement_id)
            upload_results = upload_resume_batch(
                upload_files,
                selected_job["job_name"],
                source_channel,
                receiver,
                token=token,
                job_id=selected_job["backend_id"],
                max_workers=MAX_CONCURRENT_RESUME_UPLOADS,
                should_stop=is_authentication_error,
                on_progress=update_upload_progress,
                **task_options,
            )
        finally:
            upload_progress.empty()

        auth_failure = next(
            (item for item in upload_results if is_authentication_error(item["result"])),
            None,
        )
        if auth_failure:
            st.session_state.pop("last_resume_upload_results", None)
            st.session_state.pop("last_resume_upload_at", None)
            st.session_state.pop(PARSED_RESULT_SELECTION_KEY, None)
            show_authentication_expired(
                "登录状态已失效，当前批次已停止。请重新登录后核对候选人记录。"
            )
            st.stop()

        if async_mode:
            submitted = sum(item["result"].ok for item in upload_results)
            set_workspace_notice("success" if submitted else "error",
                                 f"已提交 {submitted} 份后台任务，可在下方查看进度。")
            st.rerun()

        st.session_state.last_resume_upload_results = upload_results
        st.session_state.last_resume_upload_at = datetime.now().strftime("%H:%M:%S")
        st.session_state.pop(PARSED_RESULT_SELECTION_KEY, None)
        failures = [item for item in upload_results if not item["result"].ok]
        success_count = len(upload_results) - len(failures)
        if success_count:
            bump_cache_nonce(
                "candidate_evaluations",
                "candidate_evaluation_detail",
                "recruitment_dashboard",
            )

        if failures and success_count:
            set_workspace_notice(
                "warning",
                f"已完成 {success_count} 份，另有 {len(failures)} 份处理失败。",
            )
        elif failures:
            set_workspace_notice("error", f"{len(failures)} 份简历均未完成处理。")
        else:
            set_workspace_notice("success", f"{success_count} 份简历已完成解析、评分和推荐。")
        st.session_state[WORKSPACE_NEXT_MODE_KEY] = "处理结果"
        st.rerun()


def render_candidate_detail(selected_result: dict, last_results: list[dict], token: str) -> None:
    data = selected_result["result"].get("data") or {}
    parsed_resume = data.get("parsedResume") or {}
    score_result = data.get("scoreResult") or {}
    recommendation_result = data.get("recommendationResult") or {}
    contact = parsed_resume.get("contact") or {}
    candidate_name = parsed_resume.get("candidateName") or data.get("candidateName") or "候选人"
    candidate_id = data.get("candidateId", "-")
    file_name = data.get("fileName", selected_result["file"])

    candidate_col, reprocess_col = st.columns([0.68, 0.32], vertical_alignment="bottom")
    with candidate_col:
        st.subheader(candidate_name, anchor=False)
        st.caption(f"候选人 ID {candidate_id} · 来源文件：{file_name}")
    with reprocess_col:
        reprocess_clicked = st.button(
            "重新解析并评分",
            icon=":material/refresh:",
            width="stretch",
            key=f"resume_reprocess_{candidate_id}",
        )

    if reprocess_clicked:
        with st.spinner("正在重新解析简历并更新评分..."):
            refreshed = reprocess_resume(candidate_id, token)
        if is_authentication_error(refreshed):
            show_authentication_expired("登录状态已失效，请重新登录后再重新解析简历。")
            st.stop()
        if not refreshed.ok:
            st.error(refreshed.get("message", "重新解析失败，请稍后重试。"))
        else:
            for item in last_results:
                item_data = item["result"].get("data") or {}
                if str(item_data.get("candidateId")) == str(candidate_id):
                    item["result"] = refreshed
                    break
            st.session_state.last_resume_upload_results = last_results
            bump_cache_nonce(
                "candidate_evaluations",
                "candidate_evaluation_detail",
                "recruitment_dashboard",
            )
            set_workspace_notice("success", "简历已重新解析并完成评分更新。")
            st.session_state[WORKSPACE_NEXT_MODE_KEY] = "处理结果"
            st.rerun()

    overview_tab, experience_tab, evaluation_tab = st.tabs(
        ["基本概览", "能力与经历", "评分与建议"]
    )
    with overview_tab:
        contact_left, contact_right = st.columns(2, gap="medium")
        contact_left.markdown(f"**联系电话**  \n{contact.get('phone') or '未识别'}")
        contact_right.markdown(f"**邮箱**  \n{contact.get('email') or '未识别'}")
        st.markdown("**岗位相关证据**")
        jd_evidence = format_resume_items(parsed_resume.get("jdRelatedEvidence"), [])
        st.write("；".join(jd_evidence) if jd_evidence else "待人工复核")

    with experience_tab:
        ability_col, practice_col = st.columns(2, gap="medium")
        with ability_col:
            st.markdown("**教育与技能**")
            education = format_resume_items(parsed_resume.get("education"), ["school", "major", "degree"])
            skills = format_resume_items(parsed_resume.get("skills"), ["name", "type", "evidence"])
            certificates = format_resume_items(parsed_resume.get("certificates"), [])
            awards = format_resume_items(parsed_resume.get("awards"), [])
            st.write("教育经历：" + ("；".join(education) if education else "未识别"))
            st.write("技能证据：" + ("；".join(skills) if skills else "未识别"))
            st.write("证书与奖项：" + ("；".join(certificates + awards) if certificates or awards else "未识别"))
        with practice_col:
            st.markdown("**项目与实践**")
            projects = format_resume_items(parsed_resume.get("projects"), ["name", "description", "evidence"])
            internships = format_resume_items(parsed_resume.get("internships"), ["company", "position", "description"])
            st.write("项目经历：" + ("；".join(projects) if projects else "未识别"))
            st.write("实习/工作：" + ("；".join(internships) if internships else "未识别"))

    with evaluation_tab:
        score_value = score_result.get("finalScore")
        score_label = f"{score_value} 分" if score_value is not None else "待复核"
        with st.container(key="resume_score_metrics"):
            score_col, status_col = st.columns(2)
            score_col.metric("综合匹配评分", score_label)
            status_col.metric("筛选建议", status_text(score_result.get("screeningStatus")))
        st.markdown("**推荐理由**")
        st.write(recommendation_result.get("recommendationReason") or "暂未生成推荐理由。")

        risk_notes = format_resume_items(recommendation_result.get("riskNotes"), [])
        interview_suggestions = format_resume_items(recommendation_result.get("interviewSuggestions"), [])
        if risk_notes:
            st.warning("风险提示：" + "；".join(risk_notes))
        if interview_suggestions:
            st.info("面试建议：" + "；".join(interview_suggestions))


def render_results_workspace(last_results: list[dict], token: str) -> None:
    success_count = sum(1 for item in last_results if item["result"].ok)
    failure_count = len(last_results) - success_count
    created_count = sum(
        1
        for item in last_results
        if (item["result"].get("data") or {}).get("candidateId") is not None
    )
    with st.container(key="resume_result_metrics"):
        metric_cols = st.columns(4)
        metric_cols[0].metric("本次提交", f"{len(last_results)} 份")
        metric_cols[1].metric("创建候选人", f"{created_count} 人")
        metric_cols[2].metric("处理成功", f"{success_count} 份")
        metric_cols[3].metric("处理失败", f"{failure_count} 份")

    result_col, detail_col = st.columns([0.42, 0.58], gap="medium")
    with result_col:
        last_upload_at = st.session_state.get("last_resume_upload_at")
        result_meta = f"最近提交 {last_upload_at}" if last_upload_at else f"共 {len(last_results)} 份"
        section_header("处理结果", result_meta)
        if st.session_state.get("resume_upload_result_filter") not in {"全部", "成功", "失败"}:
            st.session_state["resume_upload_result_filter"] = "全部"
        result_filter = st.segmented_control(
            "结果筛选",
            ["全部", "成功", "失败"],
            key="resume_upload_result_filter",
            width="stretch",
        )
        result_rows = build_result_rows(last_results)
        if result_filter != "全部":
            result_rows = [row for row in result_rows if row["结果"] == result_filter]
        st.caption(f"显示 {len(result_rows)} / {len(last_results)} 份")
        if result_rows:
            st.dataframe(
                pd.DataFrame(result_rows),
                width="stretch",
                hide_index=True,
                height=result_table_height(len(result_rows)),
                column_config={
                    "文件名": st.column_config.TextColumn("文件名", width="large"),
                    "目标岗位": st.column_config.TextColumn("目标岗位", width="medium"),
                    "综合匹配评分": st.column_config.NumberColumn(
                        "综合匹配评分",
                        width="small",
                        min_value=0,
                        max_value=100,
                        format="%.1f",
                    ),
                },
            )
            failed_results = [item for item in last_results if not item["result"].ok]
            if failed_results:
                with st.expander(f"查看 {len(failed_results)} 份失败说明"):
                    for item in failed_results:
                        st.write(
                            f"{item['file']}："
                            f"{item['result'].get('message') or '处理失败，请稍后重试。'}"
                        )
        else:
            st.info("当前筛选条件下没有处理结果。")

    with detail_col:
        parsed_results = [
            item
            for item in last_results
            if item["result"].ok
            and isinstance((item["result"].get("data") or {}).get("parsedResume"), dict)
        ]
        if not parsed_results:
            section_header("候选人复核")
            st.info("本次提交尚无可复核的解析结果。")
        else:
            parsed_result_options = build_parsed_result_options(parsed_results)
            option_labels = list(parsed_result_options)
            if st.session_state.get(PARSED_RESULT_SELECTION_KEY) not in parsed_result_options:
                st.session_state[PARSED_RESULT_SELECTION_KEY] = option_labels[0]
            current_result_index = option_labels.index(
                st.session_state[PARSED_RESULT_SELECTION_KEY]
            )
            section_header(
                "候选人复核",
                f"{current_result_index + 1} / {len(option_labels)}",
            )
            selected_result_label = st.selectbox(
                "查看候选人",
                option_labels,
                key=PARSED_RESULT_SELECTION_KEY,
            )
            previous_col, next_col = st.columns(2, gap="small")
            with previous_col:
                st.button(
                    "上一个",
                    icon=":material/arrow_back:",
                    width="stretch",
                    disabled=current_result_index == 0,
                    key="resume_parsed_result_previous",
                    on_click=select_adjacent_parsed_result,
                    args=(option_labels, -1),
                )
            with next_col:
                st.button(
                    "下一个",
                    icon=":material/arrow_forward:",
                    width="stretch",
                    disabled=current_result_index == len(option_labels) - 1,
                    key="resume_parsed_result_next",
                    on_click=select_adjacent_parsed_result,
                    args=(option_labels, 1),
                )
            render_candidate_detail(
                parsed_result_options[selected_result_label],
                last_results,
                token,
            )

    if success_count:
        section_header("下一步", "候选人已进入招聘流程")
        next_step_col, next_action_col = st.columns(
            [0.76, 0.24],
            vertical_alignment="center",
        )
        with next_step_col:
            st.write("继续查看岗位评分，并推进面试安排。")
        with next_action_col:
            if st.button(
                "进入评分与面试",
                icon=":material/arrow_forward:",
                type="primary",
                width="stretch",
                key="resume_to_workflow",
            ):
                st.switch_page("pages/3_Workflows.py")


st.set_page_config(
    page_title=f"简历接收中心 | {APP_TITLE}",
    page_icon="📤",
    layout="wide",
    initial_sidebar_state="expanded",
)
init_session_state()
require_authenticated_user({"hr"})
apply_global_styles()
sidebar_user_summary("pages/4_File_Upload.py")

hero(
    "简历接收中心",
    "接收候选人简历，并完成文本提取、结构化解析、岗位评分和推荐。",
)
recruitment_flow("resume")

token = st.session_state.get("token", "")
overview_col, refresh_col = st.columns([0.8, 0.2], vertical_alignment="bottom")
with overview_col:
    section_header("简历工作区", "接收与复核")
with refresh_col:
    if st.button(
        "刷新岗位",
        icon=":material/refresh:",
        width="stretch",
        key="refresh_resume_jobs",
    ):
        bump_cache_nonce("backend_jobs")
        st.session_state["resume_job_refresh_notice"] = True

with st.spinner("正在加载可用岗位……"):
    job_result = cached_backend_jobs(
        token_scope(token),
        get_cache_nonce("backend_jobs"),
        _token=token,
    )
backend_jobs = (job_result.get("data") or []) if job_result.ok else []
if not job_result.ok:
    st.session_state.pop("resume_job_refresh_notice", None)
    status_code = job_result.get("status_code")
    if is_authentication_error(job_result):
        show_authentication_expired("登录状态已失效，请重新登录后再上传简历。")
        st.stop()
    if status_code == 403:
        st.error("当前 HR 账号无权读取招聘岗位，请联系管理员核对岗位权限。")
    else:
        error_message = str(
            job_result.get("message") or "招聘岗位加载失败，当前无法上传简历。"
        ).strip()
        st.error(f"{error_message} 请点击“刷新岗位”重试。")
elif st.session_state.pop("resume_job_refresh_notice", False):
    st.toast("可用岗位已更新。")

last_results = st.session_state.get("last_resume_upload_results", [])
available_modes = ["接收简历", "处理结果"] if last_results else ["接收简历"]
default_mode = "处理结果" if last_results else "接收简历"
requested_mode = st.session_state.pop(WORKSPACE_NEXT_MODE_KEY, None)
if requested_mode in available_modes:
    st.session_state[WORKSPACE_MODE_KEY] = requested_mode
elif st.session_state.get(WORKSPACE_MODE_KEY) not in available_modes:
    st.session_state[WORKSPACE_MODE_KEY] = default_mode

workspace_mode = st.segmented_control(
    "工作模式",
    available_modes,
    key=WORKSPACE_MODE_KEY,
    width="stretch",
    label_visibility="collapsed",
)
show_workspace_notice()

if workspace_mode == "处理结果":
    render_results_workspace(last_results, token)
else:
    render_upload_workspace(backend_jobs, token, job_result)


@st.fragment(run_every="3s")
def render_background_tasks() -> None:
    section_header("后台处理任务")
    listing = list_resume_tasks(token)
    if is_authentication_error(listing):
        show_authentication_expired("登录状态已失效，请重新登录后查看任务。")
        return
    if not listing.ok:
        st.info(listing.get("message") or "暂时无法读取后台任务，请稍后重试。")
        return
    tasks = listing.get("data") or []
    if not tasks:
        st.info("暂未提交后台任务。")
        return
    labels = {"PENDING": "等待处理", "RUNNING": "处理中", "RETRY_WAIT": "等待重试",
              "SUCCEEDED": "已完成", "FAILED": "处理失败", "SUPERSEDED": "已有新版本"}
    rows = [{"文件": item.get("fileName"), "版本": item.get("resumeVersion"),
             "进度": labels.get(item.get("state"), "等待处理"),
             "已尝试": item.get("attempt"), "提交时间": item.get("createdAt")} for item in tasks]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    choices = {f"{item['fileName']} · 候选人 {item['candidateId']} · 第 {item['resumeVersion']} 版 · {labels.get(item['state'], '等待处理')}": item for item in tasks}
    selected_label = st.selectbox("查看任务详情", list(choices), key="resume_task_detail_choice")
    selected = choices[selected_label]
    detail = get_resume_task(selected["taskId"], token)
    if not detail.ok:
        st.warning(detail.get("message") or "暂时无法读取任务详情。")
        return
    task = detail.get("data") or {}
    if task.get("state") == "FAILED":
        st.warning("本次处理未完成。连续失败时请联系管理员核对解析服务。")
        if task.get("isCurrentVersion") is False:
            st.info("已有更新的简历版本，请查看最新任务。")
        elif st.button("重试处理", key=f"retry_task_{selected['taskId']}"):
            retried = retry_resume_task(selected["taskId"], token)
            if retried.ok:
                st.rerun()
            else:
                st.error(retried.get("message") or "重试暂未提交，请稍后再试。")
    elif task.get("state") == "SUPERSEDED":
        st.info("此任务已有更新的简历版本，请查看新版本的处理进度。")
    elif task.get("state") == "SUCCEEDED":
        observed = set(st.session_state.get("resume_completed_tasks", []))
        if selected["taskId"] not in observed:
            bump_cache_nonce("candidate_evaluations", "candidate_evaluation_detail", "recruitment_dashboard")
            observed.add(selected["taskId"])
            st.session_state["resume_completed_tasks"] = list(observed)
        if task.get("isCurrentVersion") is False:
            st.caption("当前展示已完成的历史版本，新的版本会单独处理。")
        result = task.get("result") or {}
        st.success(f"解析、评分和推荐已完成，匹配评分为 {result.get('matchScore', '待核对')}。")
        st.write(result.get("recommendation") or "推荐说明暂未生成。")
        with st.expander("查看结构化简历"):
            parsed = result.get("parsedResume") or {}
            st.write("候选人", parsed.get("candidateName") or "待核对")
            st.write("技能", format_resume_items(parsed.get("skills"), ["name", "evidence"]))
        if task.get("isCurrentVersion") and st.button("重新处理此版本", key=f"reprocess_task_{selected['taskId']}"):
            reprocessed = reprocess_resume_task(task["candidateId"], selected["taskId"], token)
            if reprocessed.ok:
                st.rerun()
            else:
                st.error(reprocessed.get("message") or "重新处理暂未提交，请稍后再试。")


if st.session_state.get("resume_async_mode"):
    render_background_tasks()
