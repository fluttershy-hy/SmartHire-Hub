from __future__ import annotations

from typing import Any

from .intents import CORE_INTENTS, extract_slots, find_missing_slots
from .llm_intent_classifier import classify_intent
from .state import AgentState, Intent


MULTI_INTENT_ORDER: list[Intent] = [
    "login",
    "policy_query",
    "leave_query",
    "leave_apply",
    "salary_query",
    "jd_parse",
    "resume_parse",
    "candidate_compare",
    "resume_match",
    "candidate_review_schedule",
    "interview_schedule",
    "report_generate",
]


def recognize_user_intent(state: AgentState) -> AgentState:
    text = state.get("user_input", "")
    user_id = state.get("user_id", "u001")
    pending_intent = state.get("pending_intent")
    pending_missing_slots = state.get("pending_missing_slots", [])
    classification = classify_intent(text)
    detected_intent = classification.intent
    detected_confidence = classification.confidence
    detected_reason = classification.reason

    if (
        pending_intent
        and pending_missing_slots
        and not _should_interrupt_pending_intent(pending_intent, detected_intent, detected_confidence)
    ):
        intent = pending_intent
        confidence = 0.9
        source = "pending_context"
        reason = "继续补全上一轮缺失信息"
        slots = extract_slots(intent, text, user_id, state.get("pending_slots", {}))
    else:
        source = classification.source
        intent, confidence, reason = detected_intent, detected_confidence, detected_reason
        slots = extract_slots(intent, text, user_id)

    intents = _detect_multi_intents(text, intent, classification.candidates)
    intent_slots = {
        item: extract_slots(item, text, user_id, slots if item == intent else None)
        for item in intents
    }
    if intents and intents[0] != intent:
        intent = intents[0]
        slots = intent_slots[intent]
    missing_slots_by_intent = {
        item: find_missing_slots(item, intent_slots[item])
        for item in intents
    }
    missing_slots = find_missing_slots(intent, slots)
    if len(intents) > 1:
        missing_slots = [
            f"{item}.{slot}"
            for item in intents
            for slot in missing_slots_by_intent[item]
        ]
    waiting_for_slots = bool(missing_slots)
    pending_update: AgentState = {
        "waiting_for_slots": waiting_for_slots,
        "pending_intent": intent if waiting_for_slots else "unknown",
        "pending_slots": slots if waiting_for_slots else {},
        "pending_missing_slots": missing_slots if waiting_for_slots else [],
    }

    return {
        "intent": intent,
        "intents": intents,
        "intent_confidence": confidence,
        "intent_reason": reason,
        "slots": slots,
        "intent_slots": intent_slots,
        "missing_slots": missing_slots,
        "missing_slots_by_intent": missing_slots_by_intent,
        **pending_update,
        "trace": [
            {
                "node": "recognize_intent",
                "detail": f"{', '.join(intents)} / confidence={confidence:.2f} / source={source}",
            }
        ],
    }


def _detect_multi_intents(
    text: str,
    primary_intent: Intent,
    candidates: list[dict[str, Any]],
) -> list[Intent]:
    if primary_intent == "unknown":
        return ["unknown"]

    if primary_intent == "candidate_review_schedule":
        return ["candidate_review_schedule"]

    has_connector = any(word in text for word in ("并", "同时", "然后", "顺便", "再", "以及"))
    if not has_connector:
        return [primary_intent]

    candidate_intents = _detect_connector_intents(text)
    candidate_intents.add(primary_intent)

    if "leave_apply" in candidate_intents and "leave_query" in candidate_intents:
        candidate_intents.remove("leave_query")
    if "policy_query" in candidate_intents and "leave_apply" in candidate_intents and any(
        word in text for word in ("怎么", "如何", "流程", "政策", "规定")
    ):
        candidate_intents.remove("leave_apply")
    if "leave_apply" in candidate_intents and any(word in text for word in ("还有", "余额", "剩余", "几天")):
        candidate_intents.discard("leave_apply")
        candidate_intents.add("leave_query")
    if "report_generate" in candidate_intents and "leave_apply" in candidate_intents and any(
        word in text for word in ("报表", "统计", "报告", "看板", "漏斗")
    ):
        candidate_intents.remove("leave_apply")
    if "candidate_compare" in candidate_intents:
        candidate_intents.discard("resume_match")
        candidate_intents.discard("resume_parse")

    ordered = [intent for intent in MULTI_INTENT_ORDER if intent in candidate_intents]
    return ordered or [primary_intent]


def _detect_connector_intents(text: str) -> set[Intent]:
    if not any(word in text for word in ("并", "同时", "然后", "顺便", "再", "以及")):
        return set()

    detected: set[Intent] = set()
    lowered = text.lower()
    for intent, definition in CORE_INTENTS.items():
        if intent == "candidate_review_schedule":
            continue
        if intent == "interview_schedule" and not any(
            word in text for word in ("安排面试", "面试排期", "排期", "一面", "二面", "会议室")
        ):
            continue
        if any(keyword.lower() in lowered for keyword in definition.keywords):
            detected.add(intent)
    return detected


def _should_interrupt_pending_intent(
    pending_intent: str | None,
    detected_intent: str,
    detected_confidence: float,
) -> bool:
    if not pending_intent or detected_intent == "unknown":
        return False
    if detected_intent == pending_intent:
        return False
    return detected_confidence >= 0.65


def get_intent_debug_info(state: AgentState) -> dict[str, Any]:
    return {
        "intent": state.get("intent", "unknown"),
        "confidence": state.get("intent_confidence", 0),
        "reason": state.get("intent_reason", ""),
        "source": state.get("trace", [{}])[0].get("detail", ""),
        "slots": state.get("slots", {}),
        "missing_slots": state.get("missing_slots", []),
    }
