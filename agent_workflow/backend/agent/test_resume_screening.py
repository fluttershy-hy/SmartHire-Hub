from __future__ import annotations

import unittest
from unittest.mock import Mock, patch
import json
import os

from agent_workflow.backend.agent import tools
from agent_workflow.backend.agent.resume_screening import (
    ResumeContractError,
    ScreeningStatus,
    build_explanation,
    calculate_resume_score,
    validate_explain_response,
    validate_parse_response,
)
from agent_workflow.backend.agent.tools import parse_resume_tool, score_resume_tool


class ResumeScreeningTests(unittest.TestCase):
    def setUp(self) -> None:
        self.job = {
            "requiredSkills": ["Java", "Spring Boot", "MySQL"],
            "preferredSkills": ["Redis"],
            "keywords": ["接口开发", "数据库设计"],
            "educationRequirement": "本科",
            "minExperienceYears": 0,
        }
        self.resume = {
            "skills": [{"name": "Java"}, {"name": "Spring Boot"}, {"name": "MySQL"}],
            "projects": [
                {
                    "name": "招聘系统",
                    "description": "负责接口开发和数据库设计",
                    "technologies": ["Java", "Spring Boot", "MySQL"],
                }
            ],
            "internships": [{"company": "示例公司", "position": "后端实习生"}],
            "education": [{"degree": "本科", "major": "软件工程"}],
            "certificates": [],
        }

    def test_parse_response_rejects_agent_owned_score(self) -> None:
        with self.assertRaisesRegex(ResumeContractError, "forbidden"):
            validate_parse_response(
                {"candidateId": 1001},
                {"candidateId": 1001, "skills": [], "finalScore": 98},
            )

    def test_backend_score_ignores_protected_attributes(self) -> None:
        clean = calculate_resume_score(self.job, self.resume)
        with_personal_data = calculate_resume_score(
            self.job,
            {**self.resume, "gender": "女", "age": 20, "birthplace": "武汉"},
        )

        self.assertEqual(clean.to_dict(), with_personal_data.to_dict())
        self.assertEqual(clean.screeningStatus, ScreeningStatus.RECOMMENDED)
        self.assertGreaterEqual(clean.finalScore, 75)

    def test_low_information_resume_requires_manual_review(self) -> None:
        result = calculate_resume_score(self.job, {"gender": "男", "age": 19})

        self.assertEqual(result.screeningStatus, ScreeningStatus.PENDING_REVIEW)
        self.assertEqual(result.finalScore, 0)

    def test_explanation_cannot_change_backend_outcome_or_use_protected_language(self) -> None:
        score = calculate_resume_score(self.job, self.resume).to_dict()
        response = build_explanation(1001, score)

        self.assertEqual(response["candidateId"], 1001)
        with self.assertRaisesRegex(ResumeContractError, "job-related"):
            validate_explain_response(
                {"candidateId": 1001},
                {
                    "candidateId": 1001,
                    "recommendationReason": "因为候选人是女生，所以适合该岗位。",
                    "riskNotes": [],
                    "interviewSuggestions": [],
                },
            )

    def test_existing_resume_tool_delegates_final_score_to_backend_service(self) -> None:
        result = score_resume_tool(
            {
                "position": "Java 后端开发实习生",
                "required_skills": ["Java", "Spring Boot", "MySQL"],
                "keywords": ["Java", "Spring Boot", "MySQL"],
                "education_requirement": "本科",
                "min_experience_years": 0,
            },
            {
                "skills": ["Java", "Spring Boot", "MySQL"],
                "project_keywords": ["Java", "Spring Boot", "MySQL"],
                "education": "本科",
                "has_internship": True,
            },
        )

        self.assertEqual(result["screening_status"], "RECOMMENDED")
        self.assertEqual(result["score"], 97)

    def test_interview_questions_are_grounded_in_resume_project_and_skills(self) -> None:
        resume = parse_resume_tool(
            "技能栈：Python、LangGraph、RAG\n"
            "项目经历：智能客服知识库系统，使用 LangGraph 编排工具调用并优化检索召回。\n"
            "实习经历：AI 应用实习，负责知识库评测。"
        )
        result = score_resume_tool(
            {
                "position": "AI 应用实习生",
                "required_skills": ["Python", "LangGraph", "RAG"],
                "keywords": ["Agent", "知识库", "检索"],
                "education_requirement": "本科",
                "min_experience_years": 0,
            },
            resume,
        )

        questions = [
            question
            for question_set in result["interview_question_sets"].values()
            for question in question_set
        ]
        self.assertTrue(any("智能客服知识库系统" in question for question in questions))
        self.assertTrue(any("LangGraph" in question for question in questions))
        self.assertTrue(any("AI 应用实习" in question for question in questions))
        self.assertIn("LangGraph", result["interview_question_sets"]["technical_questions"][0])
        self.assertFalse(any("Agent 知识库项目中负责哪些模块" in question for question in questions))

    def test_interview_questions_quote_specific_project_claim_and_skill_gap(self) -> None:
        result = score_resume_tool(
            {
                "position": "AI application engineer",
                "required_skills": ["Python", "LangGraph", "Redis"],
                "keywords": ["retrieval", "evaluation"],
                "education_requirement": "bachelor",
                "min_experience_years": 0,
            },
            {
                "skills": ["Python", "LangGraph"],
                "projects": ["Support Copilot v2: used LangGraph for tool orchestration and retrieval recall evaluation"],
                "internships": [],
                "has_internship": False,
                "education": "bachelor",
            },
        )

        question_sets = result["interview_question_sets"]
        questions = [question for rows in question_sets.values() for question in rows]

        self.assertTrue(any("Support Copilot v2" in question for question in questions))
        self.assertTrue(any("tool orchestration" in question for question in questions))
        self.assertTrue(any("Redis" in question for question in question_sets["risk_followup_questions"]))

    def test_llm_generation_can_replace_draft_angle_when_every_question_keeps_resume_anchor(self) -> None:
        original = {
            "technical_questions": ["Support Copilot v2 uses LangGraph for routing."],
            "project_questions": ["Explain your Support Copilot v2 ownership."],
            "behavioral_questions": ["How did you collaborate on Support Copilot v2?"],
            "risk_followup_questions": ["What is your LangGraph depth?"],
        }
        refined_payload = {
            "questionSets": {
                "technical_questions": ["在 Support Copilot v2 中，LangGraph 的路由链路由你如何设计并验证？"],
                "project_questions": ["请结合 Support Copilot v2 说明你的独立职责和验收证据。"],
                "behavioral_questions": ["在 Support Copilot v2 的协作中，你如何同步依赖与风险？"],
                "risk_followup_questions": ["请结合 Support Copilot v2 说明你对 LangGraph 的实际掌握深度。"],
            }
        }
        resume = {
            "skills": ["LangGraph"],
            "projects": ["Support Copilot v2: LangGraph routing and retrieval evaluation"],
            "internships": [],
        }
        with patch.object(tools, "_question_llm_enabled", return_value=True), patch.object(
            tools, "_call_question_refinement_llm", return_value=refined_payload
        ):
            questions, mode = tools._refine_interview_question_sets_with_llm(
                original, {"position": "AI engineer"}, resume, ["LangGraph"], [], {"risks": []}
            )

        self.assertEqual(mode, "llm_generated")
        self.assertEqual(questions, refined_payload["questionSets"])

    def test_llm_generation_prompt_contains_resume_evidence_job_requirements_and_drafts(self) -> None:
        response = Mock()
        response.json.return_value = {
            "choices": [{"message": {"content": '{"questionSets":{"technical_questions":["请结合 Support Copilot v2 中的 LangGraph 路由，说明你如何验证异常分支。"]}}'}}]
        }
        questions = {"technical_questions": ["Support Copilot v2 uses LangGraph for routing."]}
        resume = {
            "skills": ["LangGraph"],
            "projects": ["Support Copilot v2: LangGraph routing and retrieval evaluation"],
            "internships": [],
        }

        with patch.dict(
            os.environ,
            {
                "OPENAI_API_KEY": "test-key",
                "OPENAI_BASE_URL": "https://llm.example/v1",
                "HR_AGENT_QUESTION_MODEL": "test-model",
            },
            clear=False,
        ), patch("requests.post", return_value=response) as post:
            payload = tools._call_question_refinement_llm(
                questions,
                {"position": "AI engineer", "required_skills": ["LangGraph"], "responsibilities": ["构建检索链路"]},
                resume,
                ["LangGraph"],
                ["Redis"],
                {"risks": ["Redis 经验待核实"]},
            )

        self.assertIsNotNone(payload)
        request_body = post.call_args.kwargs["json"]
        user_payload = json.loads(request_body["messages"][1]["content"])
        self.assertEqual(user_payload["task"], "generate_evidence_grounded_interview_questions")
        self.assertEqual(user_payload["draftQuestionSets"], questions)
        self.assertEqual(user_payload["jobRequirements"]["requiredSkills"], ["LangGraph"])
        self.assertIn("Support Copilot v2", user_payload["resumeEvidence"]["projects"][0])
        self.assertIn("重新组织更具针对性的", request_body["messages"][0]["content"])

    def test_llm_refinement_rejects_question_without_resume_evidence(self) -> None:
        original = {
            "technical_questions": ["Support Copilot v2 uses LangGraph for routing."],
            "project_questions": ["Explain Support Copilot v2 ownership."],
            "behavioral_questions": ["How did you collaborate on Support Copilot v2?"],
            "risk_followup_questions": ["What is your LangGraph depth?"],
        }
        ungrounded_payload = {
            "questionSets": {category: ["Please describe your Kubernetes production deployment."] for category in original}
        }
        resume = {"skills": ["LangGraph"], "projects": ["Support Copilot v2: LangGraph routing"], "internships": []}
        with patch.object(tools, "_question_llm_enabled", return_value=True), patch.object(
            tools, "_call_question_refinement_llm", return_value=ungrounded_payload
        ):
            questions, mode = tools._refine_interview_question_sets_with_llm(
                original, {"position": "AI engineer"}, resume, ["LangGraph"], [], {"risks": []}
            )

        self.assertEqual(mode, "rule_fallback")
        self.assertEqual(questions, original)


if __name__ == "__main__":
    unittest.main()
