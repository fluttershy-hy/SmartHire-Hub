from __future__ import annotations

import os
import unittest
from unittest.mock import Mock, patch

from agent_workflow.backend.agent import llm_intent_classifier as classifier


class IntentClassifierTests(unittest.TestCase):
    def test_rules_handle_empty_and_explicit_recruiting_requests(self) -> None:
        self.assertEqual(classifier.classify_intent_by_rules("   ").intent, "unknown")
        self.assertEqual(classifier.classify_intent_by_rules("请批量筛选候选人并给出 Top 3").intent, "candidate_compare")
        self.assertEqual(classifier.classify_intent_by_rules("请解析这个岗位 JD").intent, "jd_parse")
        self.assertEqual(classifier.classify_intent_by_rules("请解析简历中的项目经历").intent, "resume_parse")
        self.assertEqual(classifier.classify_intent_by_rules("查看候选人简历并安排面试").intent, "candidate_review_schedule")

    def test_single_non_weak_rule_uses_confidence_fallback_when_llm_is_disabled(self) -> None:
        with patch.dict(os.environ, {"HR_AGENT_INTENT_LLM_ENABLED": "", "OPENAI_API_KEY": ""}, clear=False):
            result = classifier.classify_intent("面试")

        self.assertEqual(result.intent, "interview_schedule")
        self.assertEqual(result.source, "rule_fallback")
        self.assertIn("未启用", result.reason)

    def test_classify_uses_llm_result_for_ambiguous_rule(self) -> None:
        llm_result = classifier.IntentClassification(
            intent="report_generate",
            confidence=0.91,
            reason="模型根据完整语义识别为报表请求",
            source="llm",
            candidates=[],
        )
        with patch.object(classifier, "classify_intent_by_rules", return_value=classifier.IntentClassification(
            intent="policy_query", confidence=0.68, reason="规则歧义", source="rule", candidates=[]
        )), patch.object(classifier, "classify_intent_by_llm", return_value=llm_result):
            result = classifier.classify_intent("把这些情况整理一下")

        self.assertEqual(result, llm_result)

    def test_llm_disabled_and_invalid_payload_are_rejected(self) -> None:
        with patch.dict(os.environ, {"HR_AGENT_INTENT_LLM_ENABLED": "false", "OPENAI_API_KEY": "key"}, clear=False):
            self.assertIsNone(classifier.classify_intent_by_llm("安排面试"))

        with patch.dict(os.environ, {"HR_AGENT_INTENT_LLM_ENABLED": "true", "OPENAI_API_KEY": "key"}, clear=False), patch.object(
            classifier, "_call_llm_classifier", return_value={"intent": "delete_database", "confidence": 1}
        ):
            self.assertIsNone(classifier.classify_intent_by_llm("安排面试"))

    def test_llm_response_parser_and_confidence_are_safe(self) -> None:
        self.assertEqual(classifier._parse_json_object('{"intent":"jd_parse"}')["intent"], "jd_parse")
        self.assertEqual(classifier._parse_json_object("结果：{\"intent\":\"jd_parse\"}"), {"intent": "jd_parse"})
        self.assertIsNone(classifier._parse_json_object("not json"))
        self.assertEqual(classifier._safe_confidence("bad"), 0.0)
        self.assertEqual(classifier._safe_confidence(3), 1.0)
        self.assertEqual(classifier._safe_confidence(-1), 0.0)

    def test_llm_http_call_uses_bounded_request_and_parses_json(self) -> None:
        response = Mock()
        response.json.return_value = {
            "choices": [{"message": {"content": '{"intent":"interview_schedule","confidence":0.88,"reason":"ok"}'}}]
        }
        with patch.dict(
            os.environ,
            {"OPENAI_API_KEY": "test-key", "OPENAI_BASE_URL": "https://example.test/v1/", "HR_AGENT_INTENT_TIMEOUT": "2"},
            clear=False,
        ), patch("requests.post", return_value=response) as post:
            result = classifier._call_llm_classifier("安排面试", [])

        self.assertEqual(result["intent"], "interview_schedule")
        response.raise_for_status.assert_called_once()
        self.assertEqual(post.call_args.kwargs["timeout"], 2.0)
        self.assertEqual(post.call_args.args[0], "https://example.test/v1/chat/completions")


if __name__ == "__main__":
    unittest.main()
