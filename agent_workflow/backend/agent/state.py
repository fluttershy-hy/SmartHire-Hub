from typing import Any, Literal, TypedDict


Intent = Literal[
    "policy_query",
    "leave_query",
    "leave_apply",
    "salary_query",
    "jd_parse",
    "resume_parse",
    "resume_match",
    "candidate_compare",
    "candidate_review_schedule",
    "interview_schedule",
    "report_generate",
    "login",
    "unknown",
]

UserRole = Literal["employee", "hr", "manager", "admin"]


class ChatMessage(TypedDict):
    role: Literal["user", "assistant", "system"]
    content: str


class TraceStep(TypedDict):
    node: str
    detail: str


class AgentState(TypedDict, total=False):
    user_input: str
    user_id: str
    user_role: UserRole
    history: list[ChatMessage]
    intent: Intent
    intents: list[Intent]
    intent_confidence: float
    intent_reason: str
    slots: dict[str, Any]
    intent_slots: dict[str, dict[str, Any]]
    missing_slots: list[str]
    missing_slots_by_intent: dict[str, list[str]]
    waiting_for_slots: bool
    pending_intent: Intent
    pending_slots: dict[str, Any]
    pending_missing_slots: list[str]
    auth_passed: bool
    auth_message: str
    route_target: str
    route_reason: str
    tool_name: str
    tool_args: dict[str, Any]
    tool_result: dict[str, Any]
    tool_calls: list[dict[str, Any]]
    tool_results: list[dict[str, Any]]
    final_answer: str
    trace: list[TraceStep]
