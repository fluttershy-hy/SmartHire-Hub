from __future__ import annotations

import pandas as pd
import streamlit as st

from src.agent_api import ask_agent, confirm_agent_action
from src.config import APP_TITLE
from src.state import (
    expire_and_redirect,
    init_session_state,
    initial_chat_messages,
    require_authenticated_user,
)
from src.styles import apply_global_styles, hero, section_header, sidebar_user_summary


INTENT_LABELS = {
    "resume_match": "简历岗位匹配",
    "resume_parse": "简历解析",
    "jd_parse": "岗位 JD 分析",
    "interview_schedule": "面试安排",
    "interview_question": "面试题生成",
    "candidate_compare": "候选人对比",
    "recruitment_report": "招聘报表",
    "recruitment_assistant": "招聘咨询",
    "policy_query": "企业制度问答",
    "leave_apply": "请假申请",
}

FIELD_LABELS = {
    "candidateName": "候选人",
    "targetPosition": "目标岗位",
    "matchScore": "匹配评分",
    "matchLevel": "匹配等级",
    "recommendation": "推荐结论",
    "interviewTime": "面试时间",
    "interviewer": "面试官",
    "interviewMode": "面试方式",
    "nextAction": "下一步",
    "requiredSkills": "必备技能",
    "scoreThreshold": "建议分数线",
    "questionCount": "问题数量",
    "focus": "追问重点",
    "resumeCount": "简历数量",
    "screenPassCount": "初筛通过",
    "offerCount": "Offer 数",
    "riskStage": "关注阶段",
    "firstCandidate": "候选人一",
    "secondCandidate": "候选人二",
    "agent": "处理助手",
    "source": "知识来源",
    "sources": "引用章节",
    "retrievalMode": "检索方式",
}

RETRYABLE_AGENT_ERROR_TYPES = {
    "backend_error",
    "connection_error",
    "http_error",
    "invalid_json",
    "invalid_payload",
    "invalid_response",
    "request_error",
    "timeout",
    "unknown_error",
}


st.set_page_config(
    page_title=f"AI 招聘助手 | {APP_TITLE}",
    page_icon="💬",
    layout="wide",
    initial_sidebar_state="expanded",
)
init_session_state()
require_authenticated_user()
apply_global_styles()
sidebar_user_summary("pages/2_AI_Chat.py")


FIELD_LABELS.update({
    "interviewDate": "面试日期", "startTime": "开始时间", "durationMinutes": "时长（分钟）",
    "operation": "操作", "request": "请求内容",
})

def start_new_chat() -> None:
    st.session_state.agent_pending_context = {}
    st.session_state["agent_approval"] = None
    st.session_state.agent_last_state = {}
    st.session_state.agent_chat_in_flight = False
    st.session_state.chat_messages = initial_chat_messages()


def ensure_chat_messages() -> None:
    messages = st.session_state.get("chat_messages")
    if not isinstance(messages, list) or not messages:
        start_new_chat()
    elif not any(
        message.get("role") == "user"
        for message in messages
        if isinstance(message, dict)
    ):
        st.session_state.chat_messages = initial_chat_messages()


def build_chat_reply(message: str, history: list[dict] | None = None) -> dict:
    if st.session_state.get("auth_mode") != "real":
        return {
            "ok": False,
            "message": "请先使用真实账号登录后再调用 AI 助手。",
            "intent": "unknown",
            "summary": "",
            "result": "",
            "steps": [],
            "payload": {},
            "agent_state": {},
            "pending_context": {},
        }

    reply = ask_agent(
        message,
        user_id=st.session_state.user.get("backend_id", st.session_state.user.get("id", 0)),
        user_role=st.session_state.role,
        pending_state=st.session_state.get("agent_pending_context", {}),
        history=history if history is not None else st.session_state.chat_messages,
        token=st.session_state.get("token", ""),
    )
    if reply.get("error_type") == "authentication_error":
        expire_and_redirect("登录状态已失效，请重新登录后再使用 AI 招聘助手。")

    if not reply.get("ok"):
        return reply

    intent = str(reply.get("intent") or "unknown")
    backend_state = reply.get("agent_state") if isinstance(reply.get("agent_state"), dict) else {}
    last_state = {"intent": INTENT_LABELS.get(intent, "招聘处理")}
    for field in ("intent_confidence", "auth_message", "route_reason", "missing_slots"):
        value = backend_state.get(field)
        if value not in (None, "", []):
            last_state[field] = value
    st.session_state.agent_last_state = last_state

    pending_context = reply.get("pending_context")
    st.session_state.agent_pending_context = pending_context if isinstance(pending_context, dict) else {}
    approval = reply.get("approval")
    st.session_state["agent_approval"] = (
        {**approval, "display": reply.get("payload", {})} if isinstance(approval, dict) else None
    )
    return reply


def submit_message(message: str) -> None:
    ensure_chat_messages()
    previous_history = list(st.session_state.chat_messages)
    st.session_state.chat_messages.append({"role": "user", "content": message})
    reply = build_chat_reply(message, history=previous_history)
    ensure_chat_messages()
    st.session_state.chat_messages.append({"role": "assistant", "content": reply})


def retry_failed_message(message_index: int) -> None:
    messages = st.session_state.chat_messages
    if not 0 < message_index < len(messages):
        return

    previous_message = messages[message_index - 1]
    user_message = str(previous_message.get("content") or "").strip()
    if previous_message.get("role") != "user" or not user_message:
        return

    previous_history = list(messages[: message_index - 1])
    reply = build_chat_reply(user_message, history=previous_history)
    messages[message_index] = {"role": "assistant", "content": reply}


def format_value(value) -> str:
    if value is None:
        return "-"
    if isinstance(value, bool):
        return "是" if value else "否"
    if isinstance(value, dict):
        return "；".join(
            f"{FIELD_LABELS.get(item_key, item_key)}：{format_value(item_value)}"
            for item_key, item_value in value.items()
        )
    if isinstance(value, list):
        items = []
        for item in value:
            if isinstance(item, dict) and item.get("fileName"):
                file_name = item["fileName"]
                section = item.get("sectionTitle") or ""
                items.append(f"{file_name} · {section}" if section else str(file_name))
            else:
                items.append(format_value(item))
        return "、".join(items)
    return str(value)


def _question_text(question) -> str:
    if isinstance(question, dict):
        return str(question.get("问题") or question.get("question") or format_value(question))
    return str(question)


def _question_focus(question) -> str:
    if not isinstance(question, dict):
        return ""
    return str(question.get("追问方向") or question.get("focus") or "")


def business_table_height(row_count: int) -> int:
    return min(360, max(120, 44 + row_count * 40))


def render_business_table(data: dict, table_key: str) -> None:
    rows = [
        {"项目": FIELD_LABELS.get(key, key), "内容": format_value(value)}
        for key, value in data.items()
        if key != "questions" and value not in ({}, [], None, "")
    ]
    if rows:
        st.dataframe(
            pd.DataFrame(rows),
            width="stretch",
            hide_index=True,
            height=business_table_height(len(rows)),
            row_height=40,
            key=table_key,
            column_config={
                "项目": st.column_config.TextColumn("项目", width="small"),
                "内容": st.column_config.TextColumn("内容", width="large"),
            },
        )
    elif not data.get("questions"):
        st.caption("当前回复没有附加业务字段。")

    questions = data.get("questions")
    if isinstance(questions, list) and questions:
        st.markdown("**面试问题**")
        for number, question in enumerate(questions, start=1):
            st.markdown(f"**问题 {number}**")
            st.write(_question_text(question))
            focus = _question_focus(question)
            if focus:
                st.caption(f"追问方向：{focus}")


def render_chat_message(message: dict, message_index: int) -> None:
    role = "user" if message.get("role") == "user" else "assistant"
    avatar = ":material/person:" if role == "user" else ":material/smart_toy:"
    with st.chat_message(role, avatar=avatar):
        content = message.get("content", "")
        if not isinstance(content, dict):
            st.markdown(str(content))
            return
        if content.get("ok") is False:
            error_message = str(content.get("message") or "AI 服务请求失败").strip()
            st.error(error_message)
            error_type = str(content.get("error_type") or "")
            if error_type in RETRYABLE_AGENT_ERROR_TYPES:
                if st.button(
                    "重新发送",
                    icon=":material/refresh:",
                    key=f"retry_agent_message_{message_index}",
                    disabled=st.session_state.get("agent_chat_in_flight", False),
                ):
                    st.session_state.agent_chat_in_flight = True
                    try:
                        with st.spinner("正在重新发送，请稍候……"):
                            retry_failed_message(message_index)
                    finally:
                        st.session_state.agent_chat_in_flight = False
                    st.rerun()
            return

        intent = str(content.get("intent") or "")
        if intent in INTENT_LABELS:
            st.caption(INTENT_LABELS[intent])

        summary = str(content.get("summary") or "").strip()
        result = str(content.get("result") or "").strip()
        if summary:
            st.markdown(summary)
        if result and result != summary:
            st.markdown("**处理结果**")
            st.write(result)

        steps = content.get("steps") or []
        if steps:
            with st.expander("处理过程", expanded=False):
                for number, step in enumerate(steps, start=1):
                    st.markdown(f"{number}. {step}")

        payload = content.get("payload")
        if isinstance(payload, dict) and payload:
            with st.expander("业务详情", expanded=False):
                render_business_table(payload, f"chat_business_details_{message_index}")


def pending_context_notice() -> str:
    pending_context = st.session_state.get("agent_pending_context")
    if not isinstance(pending_context, dict) or not pending_context:
        return ""
    missing_slots = st.session_state.get("agent_last_state", {}).get("missing_slots") or []
    if missing_slots:
        labels = [FIELD_LABELS.get(str(slot), str(slot)) for slot in missing_slots]
        return "当前任务等待补充：" + "、".join(labels)
    return "当前任务等待补充信息，请继续回答上一条提问。"


ensure_chat_messages()
if "agent_chat_in_flight" not in st.session_state:
    st.session_state.agent_chat_in_flight = False

hero("AI 招聘助手", "围绕当前账号权限处理制度与招聘问题，并保留本次会话上下文。")
user_message_count = sum(
    1 for message in st.session_state.chat_messages if message.get("role") == "user"
)
history_col, clear_col = st.columns([0.82, 0.18], gap="small", vertical_alignment="bottom")
with history_col:
    section_header("对话记录", f"{user_message_count} 轮对话")
with clear_col:
    st.button(
        "新建对话",
        icon=":material/add_comment:",
        width="stretch",
        disabled=user_message_count == 0 and not st.session_state.get("agent_pending_context"),
        help="清除当前会话上下文并开始新对话",
        on_click=start_new_chat,
    )

pending_notice = pending_context_notice()
if pending_notice:
    st.info(pending_notice)

for index, chat_message in enumerate(st.session_state.chat_messages):
    render_chat_message(chat_message, index)

prompt_placeholder = "补充当前任务所需信息" if pending_notice else "输入制度或招聘问题"
prompt = st.chat_input(
    prompt_placeholder,
    key="recruitment_chat_prompt",
    max_chars=2000,
    disabled=st.session_state.get("agent_chat_in_flight", False),
)

if prompt and prompt.strip():
    if st.session_state.get("agent_chat_in_flight", False):
        st.warning("AI 助手正在处理上一条消息，请稍候。")
    else:
        st.session_state.agent_chat_in_flight = True
        try:
            with st.spinner("AI 助手正在处理，请稍候..."):
                submit_message(prompt.strip())
        finally:
            st.session_state.agent_chat_in_flight = False
        st.rerun()


approval = st.session_state.get("agent_approval")
if isinstance(approval, dict) and approval.get("approvalId"):
    st.info("请核对待执行方案。确认后将提交执行。")
    render_business_table(approval.get("display", {}), f"approval_details_{approval['approvalId']}")
    if st.button("确认执行方案", key=f"approve_{approval['approvalId']}"):
        confirmation = confirm_agent_action(
            approval["approvalId"], approval["version"], token=st.session_state.get("token", "")
        )
        if confirmation.ok:
            st.session_state["agent_approval"] = None
            data = confirmation.get("data") or {}
            st.session_state.chat_messages.append({
                "role": "assistant", "content": {
                    "ok": True, "summary": data.get("reply", "已执行。"), "payload": data.get("payload", {})
                }
            })
            st.rerun()
        else:
            st.error(confirmation.get("message", "操作暂未完成，请稍后重试。"))
