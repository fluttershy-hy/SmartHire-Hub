from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

FRONTEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = FRONTEND_DIR.parent
for path in (str(FRONTEND_DIR), str(REPO_ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

from src.agent_api import ask_agent
from src.api_client import ApiResult
from src.interview_api import generate_personalized_interview_questions


def agent_question_response(
    candidate_name: str,
    target_position: str,
    questions: list[str],
) -> ApiResult:
    return ApiResult(
        {
            "ok": True,
            "message": "success",
            "data": {
                "agent": "RecruitmentAgent",
                "intent": "interview_question",
                "status": "SUCCESS",
                "reply": f"已为候选人{candidate_name}生成面试题。",
                "summary": "面试题已生成。",
                "payload": {
                    "candidateName": candidate_name,
                    "targetPosition": target_position,
                    "questions": questions,
                },
                "toolCalls": [],
                "toolResults": [],
            },
        }
    )


class PersonalizedInterviewQuestionTests(unittest.TestCase):
    def test_api_facade_generates_questions_without_recursive_candidate_lookup(self) -> None:
        from src import api

        with patch.object(
            api,
            "_request",
            return_value=agent_question_response(
                "殷嘉忆",
                "全栈开发工程师",
                ["请介绍一个最相关的项目。"],
            ),
        ) as request_mock:
            result = api.generate_personalized_interview_questions(
                "殷嘉忆",
                "全栈开发工程师",
                ["项目职责"],
                candidate_id=99,
                token="test-token",
                user_id=3,
                user_role="hr",
            )

        self.assertTrue(result.ok)
        self.assertTrue(result["data"]["questions"])
        self.assertEqual(request_mock.call_args.args[:2], ("POST", "/api/agent/chat"))

    def test_questions_use_real_backend_agent_payload(self) -> None:
        from src import interview_api

        with patch.object(
            interview_api,
            "_request",
            return_value=agent_question_response(
                "殷嘉忆",
                "全栈开发工程师",
                ["请说明一个关键技术决策。"],
            ),
        ) as request_mock:
            result = generate_personalized_interview_questions(
                "殷嘉忆",
                "全栈开发工程师",
                ["项目职责"],
                candidate_id=99,
                token="test-token",
                user_id=3,
                user_role="hr",
            )

        self.assertTrue(result.ok)
        self.assertEqual(result["data"]["source"], "backend_agent")
        request_payload = request_mock.call_args.kwargs["json"]
        self.assertEqual(request_payload["userId"], 3)
        self.assertIn("殷嘉忆", request_payload["message"])
        self.assertIn("全栈开发工程师", request_payload["message"])
        self.assertIn("项目职责", request_payload["message"])

    def test_backend_agent_failure_does_not_generate_local_questions(self) -> None:
        from src import interview_api

        failed = ApiResult(
            {
                "ok": False,
                "message": "后端 Agent 不可用",
                "data": None,
                "error_type": "connection_error",
            }
        )
        with patch.object(interview_api, "_request", return_value=failed):
            result = generate_personalized_interview_questions(
                "张明",
                "Java 后端实习生",
                ["项目职责"],
                candidate_id=99,
                token="test-token",
                user_id=3,
                user_role="hr",
            )

        self.assertFalse(result.ok)
        self.assertEqual(result["data"]["questions"], [])
        self.assertEqual(result["error_type"], "connection_error")

    def test_questions_preserve_backend_agent_result_without_local_rewriting(self) -> None:
        from src import interview_api

        backend_questions = [
            "请说明校园招聘管理系统中 RESTful API 的设计取舍。",
            "该项目出现接口故障时，你如何定位问题？",
        ]
        with patch.object(
            interview_api,
            "_request",
            return_value=agent_question_response(
                "张明",
                "Java 后端实习生",
                backend_questions,
            ),
        ):
            result = generate_personalized_interview_questions(
                "张明",
                "Java 后端实习生",
                ["项目职责", "问题排查"],
                candidate_id=42,
                token="test-token",
                user_id=3,
                user_role="hr",
            )

        self.assertTrue(result.ok)
        rows = result["data"]["questions"]
        self.assertEqual([row["问题"] for row in rows], backend_questions)
        self.assertTrue(all(set(row) == {"问题"} for row in rows))

    def test_chat_returns_only_backend_agent_reply(self) -> None:
        from src import agent_api

        backend_reply = ApiResult(
            {
                "ok": True,
                "message": "success",
                "data": {"agent": "BackendAgent", "reply": "真实后端回复"},
            }
        )
        with patch.object(agent_api, "_request", return_value=backend_reply):
            reply = ask_agent("总结王然这份简历的优势和风险", user_id=3, user_role="hr")

        self.assertTrue(reply["ok"])
        self.assertEqual(reply["result"], "真实后端回复")
        self.assertNotIn("企业知识库问答助手", str(reply))

    def test_chat_backend_failure_has_no_local_candidate_answer(self) -> None:
        from src import agent_api

        failed = ApiResult(
            {
                "ok": False,
                "message": "后端 Agent 不可用",
                "data": None,
                "error_type": "connection_error",
            }
        )
        with patch.object(agent_api, "_request", return_value=failed):
            reply = ask_agent("总结王然这份简历的优势和风险", user_id=3, user_role="hr")

        self.assertFalse(reply["ok"])
        self.assertEqual(reply["message"], "后端 Agent 不可用")
        self.assertEqual(reply["result"], "")
        self.assertNotIn("王然", str(reply))

    def test_chat_page_loads_without_mock_prompt_data(self) -> None:
        app = AppTest.from_file(str(FRONTEND_DIR / "pages" / "2_AI_Chat.py"))
        app.session_state["user"] = {
            "id": 3,
            "backend_id": 3,
            "employee_id": "hr",
            "name": "李 HR",
            "role": "hr",
        }
        app.session_state["token"] = "real-token"
        app.session_state["auth_mode"] = "real"
        app.run(timeout=30)

        self.assertEqual(app.chat_input[0].placeholder, "输入制度或招聘问题")
        self.assertEqual(len(app.text_input), 0)
        self.assertEqual(len(app.exception), 0)
        self.assertFalse(any("总结王然这份简历" in (item.value or "") for item in app.markdown))

    def test_chat_structured_reply_is_not_duplicated_and_uses_real_pending_slots(self) -> None:
        app = AppTest.from_file(str(FRONTEND_DIR / "pages" / "2_AI_Chat.py"))
        app.session_state["user"] = {
            "id": 3,
            "backend_id": 3,
            "employee_id": "hr",
            "name": "李 HR",
            "role": "hr",
        }
        app.session_state["token"] = "real-token"
        app.session_state["auth_mode"] = "real"
        app.session_state["chat_messages"] = [
            {"role": "assistant", "content": "你好，我是 AI 招聘助手。"},
            {"role": "user", "content": "筛选候选人"},
            {
                "role": "assistant",
                "content": {
                    "ok": True,
                    "intent": "resume_match",
                    "summary": "候选人筛选完成。",
                    "result": "候选人筛选完成。",
                    "steps": [],
                    "payload": {},
                },
            },
        ]
        app.session_state["agent_pending_context"] = {"pending_intent": "resume_match"}
        app.session_state["agent_last_state"] = {
            "missing_slots": ["candidateName", "targetPosition"]
        }
        app.run(timeout=30)

        self.assertEqual(len(app.exception), 0, f"AI chat page raised exceptions: {app.exception}")
        markdown_values = [str(element.value) for element in app.markdown]
        self.assertEqual(markdown_values.count("候选人筛选完成。"), 1)
        self.assertIn(
            "当前任务等待补充：候选人、目标岗位",
            [element.value for element in app.info],
        )
        clear_button = next(element for element in app.button if element.label == "新建对话")
        self.assertFalse(clear_button.disabled)
        self.assertEqual(app.chat_input[0].placeholder, "补充当前任务所需信息")

    def test_chat_retry_replaces_failed_reply_and_reuses_pending_context(self) -> None:
        from src import agent_api

        app = AppTest.from_file(str(FRONTEND_DIR / "pages" / "2_AI_Chat.py"))
        app.session_state["user"] = {
            "id": 3,
            "backend_id": 3,
            "employee_id": "hr",
            "name": "李 HR",
            "role": "hr",
        }
        app.session_state["token"] = "real-token"
        app.session_state["auth_mode"] = "real"
        app.session_state["chat_messages"] = [
            {"role": "assistant", "content": "你好，我是 AI 招聘助手。"},
            {"role": "user", "content": "筛选候选人"},
            {
                "role": "assistant",
                "content": {
                    "ok": False,
                    "message": "Agent 服务暂不可用",
                    "error_type": "connection_error",
                },
            },
        ]
        pending_context = {
            "pending_intent": "resume_match",
            "candidateName": "张明",
        }
        app.session_state["agent_pending_context"] = pending_context
        app.session_state["agent_last_state"] = {"missing_slots": ["targetPosition"]}
        successful_reply = {
            "ok": True,
            "intent": "resume_match",
            "summary": "候选人筛选已恢复。",
            "result": "候选人筛选已恢复。",
            "steps": [],
            "payload": {},
            "agent_state": {},
            "pending_context": {},
        }

        with patch.object(agent_api, "ask_agent", return_value=successful_reply) as ask_mock:
            app.run(timeout=30)
            retry_button = next(element for element in app.button if element.label == "重新发送")
            retry_button.click()
            app.run(timeout=30)

        self.assertEqual(len(app.exception), 0, f"AI chat retry raised exceptions: {app.exception}")
        self.assertEqual(ask_mock.call_count, 1)
        self.assertEqual(ask_mock.call_args.args[0], "筛选候选人")
        self.assertEqual(ask_mock.call_args.kwargs["pending_state"], pending_context)
        self.assertEqual(
            ask_mock.call_args.kwargs["history"],
            [{"role": "assistant", "content": "你好，我是 AI 招聘助手。"}],
        )
        self.assertEqual(len(app.session_state["chat_messages"]), 3)
        self.assertEqual(
            app.session_state["chat_messages"][2]["content"]["summary"],
            "候选人筛选已恢复。",
        )

    def test_chat_renders_interview_questions_without_nested_cards(self) -> None:
        source = (FRONTEND_DIR / "pages" / "2_AI_Chat.py").read_text(encoding="utf-8")

        self.assertIn('if key != "questions"', source)
        self.assertNotIn("with st.container(border=True):", source)
        self.assertIn("st.write(_question_text(question))", source)
        self.assertIn('st.caption(f"追问方向：{focus}")', source)
        self.assertNotIn("st.divider()", source)


if __name__ == "__main__":
    unittest.main()
