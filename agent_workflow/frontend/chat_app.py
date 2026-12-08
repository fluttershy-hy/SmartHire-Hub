from __future__ import annotations

import sys
import warnings
from pathlib import Path

import streamlit as st

warnings.simplefilter("ignore")

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.agent.workflow import run_agent


ROLE_OPTIONS = {
    "员工": "employee",
    "HR": "hr",
    "管理员": "admin",
}

QUICK_QUESTIONS = [
    "我还有几天年假？",
    "我要请假",
    "我想请三天年假。",
    "公司报销政策是什么？",
    "帮我看这份 Java 简历和岗位匹配度，里面有 Spring 和 SQL 项目经验。",
]


def init_session_state() -> None:
    if "messages" not in st.session_state:
        st.session_state.messages = [
            {
                "role": "assistant",
                "content": "你好，我是智聘云枢 HR Agent。可以帮你处理假勤、制度咨询和简历匹配。",
            }
        ]
    if "last_trace" not in st.session_state:
        st.session_state.last_trace = {
            "intent": "-",
            "tool_name": "-",
            "user_role": "employee",
        }
    if "pending_context" not in st.session_state:
        st.session_state.pending_context = {}


def send_message(message: str, user_id: str, user_role: str) -> None:
    st.session_state.messages.append({"role": "user", "content": message})
    result = run_agent(
        message,
        user_id=user_id,
        user_role=user_role,
        pending_state=st.session_state.pending_context,
        history=st.session_state.messages,
    )

    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": result.get("final_answer", "暂时没有生成回复。"),
        }
    )
    if result.get("waiting_for_slots"):
        st.session_state.pending_context = {
            "pending_intent": result.get("pending_intent", result.get("intent", "unknown")),
            "pending_slots": result.get("pending_slots", result.get("slots", {})),
            "pending_missing_slots": result.get("pending_missing_slots", result.get("missing_slots", [])),
        }
    else:
        st.session_state.pending_context = {}

    st.session_state.last_trace = {
        "intent": result.get("intent", "-"),
        "intent_confidence": result.get("intent_confidence", 0),
        "intent_reason": result.get("intent_reason", "-"),
        "tool_name": result.get("tool_name", "无"),
        "route_reason": result.get("route_reason", "-"),
        "user_role": user_role,
        "missing_slots": result.get("missing_slots", []),
        "waiting_for_slots": result.get("waiting_for_slots", False),
    }


def render_sidebar() -> tuple[str, str]:
    with st.sidebar:
        st.title("智聘云枢")
        selected_role = st.radio("身份", list(ROLE_OPTIONS.keys()), horizontal=True)
        user_id = st.text_input("用户编号", value="u001")

        st.divider()
        st.subheader("快捷输入")
        for index, question in enumerate(QUICK_QUESTIONS):
            if st.button(question, key=f"quick_{index}", use_container_width=True):
                send_message(question, user_id, ROLE_OPTIONS[selected_role])
                st.rerun()

        st.divider()
        st.subheader("流程状态")
        trace = st.session_state.last_trace
        st.write(f"身份：{trace.get('user_role', '-')}")
        st.write(f"意图：{trace.get('intent', '-')}")
        st.write(f"置信度：{trace.get('intent_confidence', 0):.2f}")
        st.write(f"原因：{trace.get('intent_reason', '-')}")
        st.write(f"工具：{trace.get('tool_name', '-')}")
        st.write(f"路由：{trace.get('route_reason', '-')}")
        missing_slots = trace.get("missing_slots", [])
        st.write(f"缺失信息：{'、'.join(missing_slots) if missing_slots else '无'}")
        st.write(f"等待补充：{'是' if trace.get('waiting_for_slots') else '否'}")

        if st.button("清空对话", use_container_width=True):
            st.session_state.messages = []
            st.session_state.pending_context = {}
            st.session_state.last_trace = {
                "intent": "-",
                "intent_confidence": 0,
                "intent_reason": "-",
                "tool_name": "-",
                "route_reason": "-",
                "user_role": ROLE_OPTIONS[selected_role],
                "missing_slots": [],
                "waiting_for_slots": False,
            }
            st.rerun()

    return user_id, ROLE_OPTIONS[selected_role]


def render_chat() -> None:
    st.title("HR Agent 聊天")
    st.caption("LangGraph 工作流：意图识别 / 权限校验 / 多轮补全 / 工具路由 / 回复生成")

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.write(message["content"])


def main() -> None:
    st.set_page_config(page_title="智聘云枢 HR Agent", layout="wide")
    init_session_state()
    user_id, user_role = render_sidebar()
    render_chat()

    prompt = st.chat_input("输入你的问题")
    if prompt:
        send_message(prompt, user_id, user_role)
        st.rerun()


if __name__ == "__main__":
    main()
