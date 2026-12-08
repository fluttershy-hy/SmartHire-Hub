from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .intents import get_tool_name
from .state import AgentState, Intent
from .tools import (
    candidate_compare_tool,
    candidate_review_schedule_tool,
    create_leave_request_tool,
    generate_report_tool,
    login_tool,
    parse_jd_tool,
    parse_resume_tool,
    query_leave_balance_tool,
    query_policy_tool,
    query_salary_tool,
    resume_match_tool,
    schedule_interview_tool,
)


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    handler: Callable[..., dict[str, Any]]


TOOL_REGISTRY: dict[str, ToolSpec] = {
    "query_policy_tool": ToolSpec("query_policy_tool", "查询公司制度、报销政策和请假流程。", query_policy_tool),
    "query_leave_balance_tool": ToolSpec("query_leave_balance_tool", "查询员工假勤余额。", query_leave_balance_tool),
    "create_leave_request_tool": ToolSpec("create_leave_request_tool", "生成请假申请单。", create_leave_request_tool),
    "parse_jd_tool": ToolSpec("parse_jd_tool", "解析岗位 JD 并提取结构化岗位要求。", parse_jd_tool),
    "parse_resume_tool": ToolSpec("parse_resume_tool", "解析简历并提取结构化能力信息。", parse_resume_tool),
    "resume_match_tool": ToolSpec("resume_match_tool", "计算简历和岗位要求的匹配分数。", resume_match_tool),
    "candidate_compare_tool": ToolSpec("candidate_compare_tool", "批量筛选候选人并返回排序结果。", candidate_compare_tool),
    "candidate_review_schedule_tool": ToolSpec(
        "candidate_review_schedule_tool",
        "查看候选人简历评分并生成面试排期。",
        candidate_review_schedule_tool,
    ),
    "query_salary_tool": ToolSpec("query_salary_tool", "查询工资条并执行薪资数据权限校验。", query_salary_tool),
    "schedule_interview_tool": ToolSpec("schedule_interview_tool", "安排面试。", schedule_interview_tool),
    "generate_report_tool": ToolSpec("generate_report_tool", "生成 HR 统计报表。", generate_report_tool),
    "login_tool": ToolSpec("login_tool", "切换当前演示账号身份。", login_tool),
}


def select_tool(state: AgentState) -> AgentState:
    if state.get("final_answer"):
        return {
            "route_target": "generate_answer",
            "route_reason": "已有最终回复，不再调用工具。",
        }

    intents = state.get("intents") or [state.get("intent", "unknown")]
    tool_calls = []
    for intent in intents:
        tool_name = get_tool_name(intent)
        if not tool_name:
            continue
        scoped_state = dict(state)
        scoped_state["slots"] = state.get("intent_slots", {}).get(intent, state.get("slots", {}))
        tool_calls.append(
            {
                "intent": intent,
                "tool_name": tool_name,
                "tool_args": build_tool_args(intent, scoped_state),
            }
        )

    if not tool_calls:
        return {
            "route_target": "generate_answer",
            "route_reason": "未知意图，没有可调用工具。",
        }

    return {
        "route_target": "run_tool",
        "route_reason": "；".join(
            f"意图 {call['intent']} 路由到工具 {call['tool_name']}" for call in tool_calls
        ),
        "tool_name": tool_calls[0]["tool_name"],
        "tool_args": tool_calls[0]["tool_args"],
        "tool_calls": tool_calls,
    }


def route_after_tool_selection(state: AgentState) -> str:
    return state.get("route_target", "generate_answer")


def run_selected_tool(state: AgentState) -> AgentState:
    tool_calls = state.get("tool_calls") or [
        {
            "intent": state.get("intent", "unknown"),
            "tool_name": state.get("tool_name", ""),
            "tool_args": state.get("tool_args", {}),
        }
    ]
    tool_results = []
    for call in tool_calls:
        tool_name = call.get("tool_name", "")
        tool_args = call.get("tool_args", {})
        result = _run_tool_by_name(tool_name, tool_args, state)
        tool_results.append(
            {
                "intent": call.get("intent", "unknown"),
                "tool_name": tool_name,
                "tool_args": tool_args,
                "tool_result": result,
            }
        )

    first = tool_results[0] if tool_results else {"tool_result": {}}
    return {
        "tool_result": first.get("tool_result", {}),
        "tool_results": tool_results,
    }


def _run_tool_by_name(tool_name: str, tool_args: dict[str, Any], state: AgentState) -> dict[str, Any]:
    tool = TOOL_REGISTRY.get(tool_name)
    if not tool:
        return {"error": "没有找到可用工具，请稍后再试。"}

    if tool_name == "query_policy_tool":
        return tool.handler(tool_args.get("question", ""))

    if tool_name == "query_leave_balance_tool":
        return tool.handler(tool_args.get("user_id", state.get("user_id", "u001")))

    if tool_name == "create_leave_request_tool":
        scoped_state = dict(state)
        scoped_state["slots"] = tool_args
        return tool.handler(scoped_state)

    if tool_name == "resume_match_tool":
        return tool.handler(tool_args.get("resume_text", ""))

    if tool_name == "parse_jd_tool":
        return tool.handler(tool_args.get("jd_text", state.get("user_input", "")))

    if tool_name == "parse_resume_tool":
        return tool.handler(tool_args.get("resume_text", state.get("user_input", "")))

    if tool_name == "candidate_compare_tool":
        return tool.handler(
            target_position=tool_args.get("target_position", ""),
            top_n=tool_args.get("top_n", 3),
        )

    if tool_name == "candidate_review_schedule_tool":
        return tool.handler(
            candidate_name=tool_args.get("candidate_name", "候选人A"),
            duration_minutes=tool_args.get("duration_minutes", 60),
        )

    if tool_name == "query_salary_tool":
        return tool.handler(
            tool_args.get("user_id", state.get("user_id", "u001")),
            state.get("user_role", "employee"),
            tool_args.get("target_user_id", state.get("user_id", "u001")),
            tool_args.get("salary_month", "2026-07"),
        )

    if tool_name == "schedule_interview_tool":
        return tool.handler(
            candidate_name=tool_args.get("candidate_name", "候选人A"),
            duration_minutes=tool_args.get("duration_minutes", 60),
            position=tool_args.get("position", ""),
            interview_round=tool_args.get("interview_round", "一面"),
            interview_time=tool_args.get("interview_time", ""),
            interviewer=tool_args.get("interviewer", ""),
            interview_method=tool_args.get("interview_method", ""),
            location_or_link=tool_args.get("location_or_link", ""),
        )

    if tool_name == "generate_report_tool":
        return tool.handler(tool_args.get("report_type", "hr_summary"))

    if tool_name == "login_tool":
        return tool.handler(tool_args.get("target_role", "employee"))

    return {}


def build_tool_args(intent: Intent, state: AgentState) -> dict[str, Any]:
    slots = state.get("slots", {})
    user_input = state.get("user_input", "")

    if intent == "policy_query":
        return {"question": slots.get("question", user_input)}

    if intent == "leave_query":
        return {"user_id": slots.get("user_id", state.get("user_id", "u001"))}

    if intent == "leave_apply":
        return {
            "user_id": slots.get("user_id", state.get("user_id", "u001")),
            "leave_days": slots.get("leave_days"),
            "leave_start_date": slots.get("leave_start_date"),
            "leave_type": slots.get("leave_type", "年假"),
            "reason": slots.get("reason", user_input),
        }

    if intent == "resume_match":
        return {"resume_text": slots.get("resume_text", user_input)}

    if intent == "jd_parse":
        return {"jd_text": slots.get("jd_text", user_input)}

    if intent == "resume_parse":
        return {"resume_text": slots.get("resume_text", user_input)}

    if intent == "candidate_compare":
        return {
            "target_position": slots.get("target_position", ""),
            "top_n": slots.get("top_n", 3),
        }

    if intent == "candidate_review_schedule":
        return {
            "candidate_name": slots.get("candidate_name", "候选人A"),
            "duration_minutes": slots.get("duration_minutes", 60),
        }

    if intent == "salary_query":
        return {
            "user_id": slots.get("user_id", state.get("user_id", "u001")),
            "target_user_id": slots.get("target_user_id", state.get("user_id", "u001")),
            "salary_month": slots.get("salary_month", "2026-07"),
        }

    if intent == "interview_schedule":
        return {
            "candidate_name": slots.get("candidate_name", ""),
            "position": slots.get("position", ""),
            "interview_round": slots.get("interview_round", "一面"),
            "interview_time": slots.get("interview_time", ""),
            "interviewer": slots.get("interviewer", ""),
            "interview_method": slots.get("interview_method", ""),
            "location_or_link": slots.get("location_or_link", ""),
            "duration_minutes": slots.get("duration_minutes", 60),
        }

    if intent == "report_generate":
        return {"report_type": slots.get("report_type", "hr_summary")}

    if intent == "login":
        return {"target_role": slots.get("target_role", "employee")}

    return {}
