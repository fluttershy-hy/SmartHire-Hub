from __future__ import annotations

from typing import Any, Callable

try:
    from src.api_client import ApiResult, _friendly_error, _request
except ModuleNotFoundError:
    from frontend.src.api_client import ApiResult, _friendly_error, _request


AGENT_REQUEST_TIMEOUT = 30.0


def send_agent_message(
    user_id: int,
    message: str,
    token: str = "",
    user_role: str = "employee",
    history: list[dict] | None = None,
    pending_context: dict | None = None,
    request_func: Callable[..., ApiResult] | None = None,
) -> ApiResult:
    """Call the backend orchestrator and preserve its real tool trace."""
    request_func = request_func or _request
    result = request_func(
        "POST",
        "/api/agent/chat",
        timeout=AGENT_REQUEST_TIMEOUT,
        token=token,
        json={
            "userId": user_id,
            "message": message,
            "userRole": user_role,
            "history": _compact_chat_history(history or []),
            "conversationId": (pending_context or {}).get("conversationId"),
        },
    )
    if not result.ok:
        return ApiResult(
            {
                "ok": False,
                "message": result.get("message", _friendly_error()),
                "data": None,
                "error_type": result.get("error_type", "backend_error"),
                "status_code": result.get("status_code"),
            }
        )

    data = result.get("data")
    if not isinstance(data, dict) or not isinstance(data.get("reply"), str) or not data.get("reply", "").strip():
        return ApiResult(
            {
                "ok": False,
                "message": "后端 Agent 返回格式不正确",
                "data": None,
                "error_type": "invalid_response",
            }
        )

    backend_state = data.get("agentState", {})
    if not isinstance(backend_state, dict):
        backend_state = {}
    intent = data.get("intent") or "unknown"
    normalized = {
        "intent": intent,
        "intents": data.get("intents") or [intent],
        "summary": data.get("summary") or data["reply"],
        "final_answer": data["reply"],
        "steps": data.get("steps", []),
        "payload": data.get("payload", {}),
        "tool_calls": [
            {"tool_name": call.get("toolName", ""), "status": call.get("status", "")}
            for call in data.get("toolCalls", [])
            if isinstance(call, dict)
        ],
        "tool_results": data.get("toolResults", []),
        "missing_slots": data.get("missingSlots", []),
        "waiting_for_slots": data.get("status") == "WAITING_FOR_INFO",
        "agent_state": {
            **backend_state,
            "route_reason": backend_state.get("routeReason", backend_state.get("route_reason", "")),
            "auth_message": backend_state.get("authMessage", backend_state.get("auth_message", "")),
            "missing_slots": data.get("missingSlots", []),
        },
        "pending_context": {"conversationId": data["conversationId"]} if data.get("conversationId") else data.get("pendingContext", {}),
    }
    formatted = _format_agent_reply(normalized)
    return ApiResult(
        {
            "ok": True,
            "message": result.get("message", "成功"),
            "data": {
                **data,
                "agent": data.get("agent", ""),
                "reply": data["reply"],
                **formatted,
            },
        }
    )


def ask_agent(
    message: str,
    user_id: int | str = 0,
    user_role: str = "employee",
    pending_state: dict | None = None,
    history: list[dict] | None = None,
    token: str = "",
    *,
    request_func: Callable[..., ApiResult] | None = None,
) -> dict:
    request_func = request_func or _request
    try:
        numeric_user_id = int(user_id)
    except (TypeError, ValueError):
        numeric_user_id = 0
    if numeric_user_id <= 0:
        return _agent_error("缺少真实登录用户 ID。")

    response = send_agent_message(
        numeric_user_id,
        message,
        token=token,
        user_role=user_role,
        history=history,
        pending_context=pending_state,
        request_func=request_func,
    )
    if response.ok:
        return {"ok": True, **(response.get("data") or {})}
    return _agent_error(
        response.get("message", _friendly_error()),
        error_type=response.get("error_type", "backend_error"),
        status_code=response.get("status_code"),
    )


def _agent_error(message: str, error_type: str = "backend_error", status_code: int | None = None) -> dict:
    return {
        "ok": False,
        "message": message,
        "error_type": error_type,
        "status_code": status_code,
        "intent": "unknown",
        "intents": [],
        "summary": "",
        "steps": [],
        "result": "",
        "payload": {},
        "agent_state": {},
        "pending_context": {},
    }


def _format_agent_reply(result: dict) -> dict:
    missing_slots = result.get("missing_slots", [])
    intents = result.get("intents") or [result.get("intent", "unknown")]
    pending_context = result.get("pending_context", {})
    if result.get("waiting_for_slots") and not pending_context:
        pending_context = {"pending_intent": result.get("intent", "unknown"), "pending_missing_slots": missing_slots}

    steps = list(result.get("steps") or [])
    if result.get("tool_calls"):
        steps.append("调用工具：" + "、".join(call.get("tool_name", "") for call in result["tool_calls"]))
    if missing_slots:
        steps.append("待补充信息：" + "、".join(str(item) for item in missing_slots))

    final_answer = result.get("final_answer") or result.get("result") or result.get("summary") or ""
    payload = result.get("payload")
    if not isinstance(payload, dict):
        payload = {"tool_calls": result.get("tool_calls", []), "tool_results": result.get("tool_results", [])}
    return {
        "intent": result.get("intent", "unknown"),
        "intents": intents,
        "summary": result.get("summary") or final_answer,
        "steps": steps,
        "result": final_answer,
        "payload": payload,
        "agent_state": result.get("agent_state", _json_safe_agent_state(result)),
        "pending_context": pending_context,
    }


def _compact_chat_history(history: list[dict]) -> list[dict[str, str]]:
    compact: list[dict[str, str]] = []
    for message in history[-12:]:
        content = message.get("content", "")
        text = str(content.get("summary") or content.get("result") or "") if isinstance(content, dict) else str(content)
        if text:
            compact.append({"role": str(message.get("role", "user")), "content": text[:500]})
    return compact


def _json_safe_agent_state(state: dict) -> dict:
    return _json_safe_value({key: value for key, value in state.items() if key != "history"})


def _json_safe_value(value: Any, seen: set[int] | None = None) -> Any:
    if seen is None:
        seen = set()
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if id(value) in seen:
        return "<circular-reference>"
    seen.add(id(value))
    if isinstance(value, dict):
        return {str(key): _json_safe_value(item, seen) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe_value(item, seen) for item in value]
    return str(value)


def confirm_agent_action(approval_id: str, version: str, token: str = "") -> ApiResult:
    return _request(
        "POST", f"/api/agent/approvals/{approval_id}/confirm",
        timeout=AGENT_REQUEST_TIMEOUT, token=token, json={"version": version},
    )
