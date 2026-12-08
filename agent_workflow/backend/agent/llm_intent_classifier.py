from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Any

from .intents import CORE_INTENTS
from .state import Intent


RULE_ACCEPT_THRESHOLD = 0.75
RULE_FALLBACK_THRESHOLD = 0.60
LLM_ACCEPT_THRESHOLD = 0.65
WEAK_SINGLE_KEYWORDS = {
    "interview_schedule": {"候选人", "安排"},
    "login": {"使用", "身份", "账号"},
    "policy_query": {"流程", "规定"},
}


@dataclass(frozen=True)
class IntentClassification:
    intent: Intent
    confidence: float
    reason: str
    source: str
    candidates: list[dict[str, Any]]


def classify_intent(text: str) -> IntentClassification:
    """Classify intent with rules first, optional LLM second, and a confidence fallback."""
    rule_result = classify_intent_by_rules(text)
    if rule_result.confidence >= RULE_ACCEPT_THRESHOLD and not _is_ambiguous(rule_result.candidates):
        return rule_result

    llm_result = classify_intent_by_llm(text, rule_result.candidates)
    if llm_result and llm_result.confidence >= LLM_ACCEPT_THRESHOLD:
        return llm_result

    if rule_result.confidence >= RULE_FALLBACK_THRESHOLD:
        fallback_reason = rule_result.reason
        if llm_result:
            fallback_reason += f"；LLM 置信度不足（{llm_result.confidence:.2f}）"
        else:
            fallback_reason += "；LLM 分类器未启用，采用规则兜底"
        return IntentClassification(
            intent=rule_result.intent,
            confidence=min(rule_result.confidence, 0.69),
            reason=fallback_reason,
            source="rule_fallback",
            candidates=rule_result.candidates,
        )

    return IntentClassification(
        intent="unknown",
        confidence=rule_result.confidence,
        reason="规则和 LLM 分类器均未给出足够置信度，请补充更明确的业务需求",
        source="confidence_fallback",
        candidates=rule_result.candidates,
    )


def classify_intent_by_rules(text: str) -> IntentClassification:
    normalized = text.strip()
    if not normalized:
        return IntentClassification("unknown", 0.0, "输入为空", "rule", [])

    lowered = normalized.lower()
    if (
        any(word in normalized for word in ("批量", "多份", "候选人排序", "候选人对比", "排名"))
        or re.search(r"(?:top|TOP|Top)\s*\d+", normalized)
        or re.search(r"前\s*\d+\s*(?:名|个|位)?", normalized)
    ) and any(word in normalized for word in ("简历", "候选人", "筛选")):
        return IntentClassification(
            intent="candidate_compare",
            confidence=0.96,
            reason="命中批量候选人筛选/排序表达",
            source="rule",
            candidates=[
                {
                    "intent": "candidate_compare",
                    "score": 4,
                    "matched_keywords": ["批量", "候选人", "排序"],
                    "display_name": CORE_INTENTS["candidate_compare"].display_name,
                }
            ],
        )

    if (
        ("JD" in normalized or "jd" in lowered or "岗位" in normalized)
        and any(word in normalized for word in ("解析", "提取", "创建", "新增", "录入"))
        and "简历" not in normalized
    ):
        return IntentClassification(
            intent="jd_parse",
            confidence=0.94,
            reason="命中岗位 JD 解析表达",
            source="rule",
            candidates=[
                {
                    "intent": "jd_parse",
                    "score": 3,
                    "matched_keywords": ["岗位", "JD", "解析"],
                    "display_name": CORE_INTENTS["jd_parse"].display_name,
                }
            ],
        )

    if (
        "简历" in normalized
        and any(word in normalized for word in ("解析", "提取", "结构化"))
        and not any(word in normalized for word in ("匹配", "筛选", "评分", "排序", "Top", "top", "TOP"))
    ):
        return IntentClassification(
            intent="resume_parse",
            confidence=0.94,
            reason="命中简历结构化解析表达",
            source="rule",
            candidates=[
                {
                    "intent": "resume_parse",
                    "score": 3,
                    "matched_keywords": ["简历", "解析"],
                    "display_name": CORE_INTENTS["resume_parse"].display_name,
                }
            ],
        )

    if "简历" in normalized and ("面试" in normalized or "安排" in normalized or "排期" in normalized):
        return IntentClassification(
            intent="candidate_review_schedule",
            confidence=0.96,
            reason="同时命中简历查看与面试排期，使用组合意图",
            source="rule",
            candidates=[
                {
                    "intent": "candidate_review_schedule",
                    "score": 3,
                    "matched_keywords": ["简历", "面试"],
                    "display_name": CORE_INTENTS["candidate_review_schedule"].display_name,
                }
            ],
        )

    candidates: list[dict[str, Any]] = []
    for intent, definition in CORE_INTENTS.items():
        hits = [keyword for keyword in definition.keywords if keyword.lower() in lowered]
        if hits:
            candidates.append(
                {
                    "intent": intent,
                    "score": len(hits),
                    "matched_keywords": hits,
                    "display_name": definition.display_name,
                }
            )

    if not candidates:
        return IntentClassification("unknown", 0.2, "未命中核心意图关键词", "rule", [])

    candidates.sort(key=lambda item: item["score"], reverse=True)
    best = candidates[0]
    confidence = min(0.95, 0.55 + best["score"] * 0.15)
    matched_keywords = set(best.get("matched_keywords", []))
    if best["score"] == 1 and matched_keywords <= WEAK_SINGLE_KEYWORDS.get(best["intent"], set()):
        confidence = 0.45
        reason = f"仅命中弱关键词，暂不直接调用 {best['intent']}"
    elif _is_ambiguous(candidates):
        confidence = min(confidence, 0.68)
        reason = f"规则命中多个接近意图，暂选 {best['intent']}"
    else:
        reason = f"规则命中 {best['score']} 个关键词"

    return IntentClassification(
        intent=best["intent"],
        confidence=confidence,
        reason=reason,
        source="rule",
        candidates=candidates[:3],
    )


def classify_intent_by_llm(
    text: str,
    rule_candidates: list[dict[str, Any]] | None = None,
) -> IntentClassification | None:
    if not _llm_enabled():
        return None

    try:
        payload = _call_llm_classifier(text, rule_candidates or [])
    except Exception:
        return None
    if not payload:
        return None

    intent = payload.get("intent")
    if intent not in CORE_INTENTS and intent != "unknown":
        return None

    confidence = _safe_confidence(payload.get("confidence"))
    reason = str(payload.get("reason") or "LLM 分类器返回结果")
    return IntentClassification(
        intent=intent,
        confidence=confidence,
        reason=reason,
        source="llm",
        candidates=rule_candidates or [],
    )


def _llm_enabled() -> bool:
    enabled = os.getenv("HR_AGENT_INTENT_LLM_ENABLED", "").lower() in {"1", "true", "yes", "on"}
    return enabled and bool(os.getenv("OPENAI_API_KEY"))


def _call_llm_classifier(text: str, rule_candidates: list[dict[str, Any]]) -> dict[str, Any] | None:
    import requests

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None

    base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.getenv("HR_AGENT_INTENT_MODEL", os.getenv("OPENAI_MODEL", "gpt-4o-mini"))
    intent_options = {
        intent: {
            "name": definition.display_name,
            "keywords": list(definition.keywords[:6]),
        }
        for intent, definition in CORE_INTENTS.items()
    }

    response = requests.post(
        f"{base_url}/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "temperature": 0,
            "max_tokens": int(os.getenv("HR_AGENT_INTENT_MAX_TOKENS", "160")),
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "你是企业人力资源 Agent 的意图分类器。"
                        "只输出一行 JSON："
                        '{"intent":"...","confidence":0.0,"reason":"..."}。'
                        "不要解释，不要 Markdown。"
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "user_input": text,
                            "intent_options": intent_options,
                            "rule_candidates": rule_candidates,
                            "allowed_intents": list(CORE_INTENTS) + ["unknown"],
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
        },
        timeout=float(os.getenv("HR_AGENT_INTENT_TIMEOUT", "30")),
    )
    response.raise_for_status()
    content = response.json()["choices"][0]["message"]["content"]
    return _parse_json_object(content)


def _parse_json_object(content: str) -> dict[str, Any] | None:
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", content, flags=re.S)
        if not match:
            return None
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return None


def _safe_confidence(value: Any) -> float:
    try:
        confidence = float(value)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(1.0, confidence))


def _is_ambiguous(candidates: list[dict[str, Any]]) -> bool:
    if len(candidates) < 2:
        return False
    return candidates[0]["score"] == candidates[1]["score"]
