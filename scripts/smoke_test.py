from __future__ import annotations

import json
import os
import sys
from tempfile import TemporaryDirectory
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
AGENT_ROOT = ROOT / "agent_workflow"

for path in (ROOT, AGENT_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))


def main() -> None:
    runtime_dir = TemporaryDirectory()
    original_database_path = os.environ.get("HR_AGENT_DB_PATH")
    os.environ["HR_AGENT_DB_PATH"] = str(Path(runtime_dir.name) / "hr_agent.db")

    import backend.agent.llm_intent_classifier as intent_classifier
    from backend.agent.workflow import run_agent
    from frontend.src.api import ask_agent, upload_files
    from rag.retriever import answer_policy_question

    low_confidence = intent_classifier.classify_intent("帮我处理一下")
    assert low_confidence.intent == "unknown"
    assert low_confidence.source == "confidence_fallback"

    original_call_llm = intent_classifier._call_llm_classifier
    original_enabled = os.environ.get("HR_AGENT_INTENT_LLM_ENABLED")
    original_key = os.environ.get("OPENAI_API_KEY")
    os.environ["HR_AGENT_INTENT_LLM_ENABLED"] = "1"
    os.environ["OPENAI_API_KEY"] = "test-key"
    intent_classifier._call_llm_classifier = lambda text, candidates: {
        "intent": "resume_match",
        "confidence": 0.86,
        "reason": "候选人情况更接近简历筛选",
    }
    try:
        llm_classified = intent_classifier.classify_intent("帮我看看候选人情况")
        assert llm_classified.intent == "resume_match"
        assert llm_classified.source == "llm"
    finally:
        intent_classifier._call_llm_classifier = original_call_llm
        if original_enabled is None:
            os.environ.pop("HR_AGENT_INTENT_LLM_ENABLED", None)
        else:
            os.environ["HR_AGENT_INTENT_LLM_ENABLED"] = original_enabled
        if original_key is None:
            os.environ.pop("OPENAI_API_KEY", None)
        else:
            os.environ["OPENAI_API_KEY"] = original_key

    rag_result = answer_policy_question("公司年假怎么申请？")
    assert rag_result["sources"], "RAG should return at least one source"

    workflow_result = run_agent("公司年假怎么申请？", user_role="employee")
    assert workflow_result["intent"] == "policy_query"
    assert workflow_result["tool_name"] == "query_policy_tool"
    assert workflow_result["tool_result"].get("retrieval_mode") == "rag"

    pending_leave = run_agent("我要请假", user_id="E202607", user_role="employee")
    interrupted = run_agent(
        "公司报销政策是什么？",
        user_id="E202607",
        user_role="employee",
        pending_state=pending_leave,
    )
    assert interrupted["intent"] == "policy_query"
    assert interrupted["tool_name"] == "query_policy_tool"

    first = ask_agent("我要请假", user_id="E202607", user_role="employee")
    assert first["pending_context"], "First leave message should wait for slots"

    second = ask_agent(
        "三天，从明天开始",
        user_id="E202607",
        user_role="employee",
        pending_state=first["pending_context"],
        history=[
            {"role": "user", "content": "我要请假"},
            {"role": "assistant", "content": first},
        ],
    )
    assert second["payload"]["tool_result"].get("status") == "pending_approval"
    json.dumps(second["agent_state"], ensure_ascii=False)

    salary = run_agent("我这个月工资条有哪些扣款？", user_id="E202607", user_role="employee")
    assert salary["intent"] == "salary_query"
    assert salary["tool_name"] == "query_salary_tool"
    assert salary["tool_result"].get("allowed") is True
    assert salary["tool_result"].get("net_salary") == 11580

    denied_salary = run_agent("查询李四这个月工资", user_id="E202607", user_role="employee")
    assert denied_salary["intent"] == "salary_query"
    assert denied_salary["tool_result"].get("allowed") is False

    manager_salary = run_agent("查询E202608这个月工资", user_id="M001", user_role="manager")
    assert manager_salary["tool_result"].get("allowed") is True
    assert manager_salary["tool_result"].get("target_user_id") == "E202608"

    manager_self_salary = run_agent("我的七月工资", user_id="2", user_role="manager")
    assert manager_self_salary["tool_result"].get("allowed") is True
    assert manager_self_salary["tool_result"].get("found") is True
    assert manager_self_salary["tool_result"].get("target_user_id") == "2"

    hr_salary = run_agent("查询E202607这个月工资", user_id="HR001", user_role="hr")
    assert hr_salary["intent"] == "salary_query"
    assert hr_salary.get("auth_passed") is True
    assert hr_salary["tool_result"].get("allowed") is True
    assert hr_salary["tool_result"].get("target_user_id") == "E202607"

    schedule = run_agent("帮我安排候选人A明天下午和面试官一面", user_id="HR001", user_role="hr")
    assert schedule["intent"] == "interview_schedule"
    assert schedule["waiting_for_slots"] is True
    assert "面试时间" in schedule["final_answer"]
    assert "面试官" in schedule["final_answer"]

    direct_schedule = run_agent(
        "帮候选人A安排一面，时间是周五下午3点，面试官是张经理，线上腾讯会议。",
        user_id="HR001",
        user_role="hr",
    )
    assert direct_schedule["intent"] == "interview_schedule"
    assert direct_schedule["tool_result"].get("mode") == "direct_arrangement"
    assert direct_schedule["tool_result"].get("candidate_name") == "候选人A"
    assert direct_schedule["tool_result"].get("position") == "AI 应用实习生"
    assert direct_schedule["tool_result"].get("interview_round") == "一面"
    assert direct_schedule["tool_result"].get("interview_time") == "周五 15:00"
    assert direct_schedule["tool_result"].get("interviewer") == "张经理"
    assert direct_schedule["tool_result"].get("interview_method") == "线上腾讯会议"
    assert "候选人A的一面已安排" in direct_schedule["final_answer"]

    missing_schedule = run_agent("帮候选人A安排一面", user_id="HR001", user_role="hr")
    assert missing_schedule["intent"] == "interview_schedule"
    assert missing_schedule["waiting_for_slots"] is True
    assert "面试时间" in missing_schedule["final_answer"]
    assert "面试官" in missing_schedule["final_answer"]

    completed_schedule = run_agent(
        "时间是周五下午3点，面试官是张经理，线上腾讯会议",
        user_id="HR001",
        user_role="hr",
        pending_state=missing_schedule,
    )
    assert completed_schedule["tool_result"].get("mode") == "direct_arrangement"
    assert completed_schedule["tool_result"].get("candidate_name") == "候选人A"

    report = run_agent("生成本月招聘漏斗和请假统计报表", user_id="HR001", user_role="hr")
    assert report["intent"] == "report_generate"
    assert report["tool_name"] == "generate_report_tool"

    multi = run_agent("我还有几天年假，并生成本月请假统计报表", user_id="M001", user_role="manager")
    assert multi["intents"] == ["leave_query", "report_generate"]
    assert [call["tool_name"] for call in multi["tool_calls"]] == [
        "query_leave_balance_tool",
        "generate_report_tool",
    ]
    assert len(multi["tool_results"]) == 2

    candidate_multi = run_agent("我想看看候选人简历并安排面试", user_id="HR001", user_role="hr")
    assert candidate_multi["intent"] == "candidate_review_schedule"
    assert candidate_multi["tool_name"] == "candidate_review_schedule_tool"
    assert candidate_multi["tool_result"]["resume_found"] is True

    login = run_agent("切换到 HR 身份", user_id="E202607", user_role="employee")
    assert login["intent"] == "login"
    assert login["tool_name"] == "login_tool"
    assert login["tool_result"].get("success") is True
    assert login["tool_result"].get("target_role") == "hr"

    resume = run_agent(
        "候选人本科，熟悉 Python SQL LangGraph RAG，有 Agent 知识库项目和实习经历，匹配 AI 应用实习生 JD 吗？",
        user_id="HR001",
        user_role="hr",
    )
    assert resume["intent"] == "resume_match"
    resume_result = resume["tool_result"]
    assert resume_result["score"] >= 75
    assert set(resume_result["dimension_scores"]) == {
        "skill_match",
        "project_experience",
        "education",
        "internship_experience",
        "keyword_coverage",
    }
    assert resume_result["recommended_for_interview"] is True
    assert resume_result["applied_position"]
    assert resume_result["position_match"]["score"] >= 75
    assert resume_result["position_match"]["level"] in {"高匹配", "较匹配", "可培养", "暂不匹配"}
    assert resume_result["matched_items"]["skills"]
    assert resume_result["gap_items"]
    assert resume_result["resume_analysis"]["strengths"]
    assert resume_result["interview_questions"]
    assert resume_result["question_groups"]
    question_sets = resume_result["interview_question_sets"]
    assert question_sets["technical_questions"]
    assert question_sets["project_questions"]
    assert question_sets["behavioral_questions"]
    assert question_sets["risk_followup_questions"]
    assert any("LangGraph" in question for question in question_sets["technical_questions"])
    assert any("RAG" in question for question in question_sets["technical_questions"])
    assert any("工具调用链" in question for question in question_sets["technical_questions"])
    focus_set = set(resume_result["interview_focus"])
    assert "团队协作" in focus_set
    assert "代码能力：清晰、可维护" in focus_set
    assert "项目能力：架构、难点、优化、成果" in focus_set

    class FakeUpload:
        def __init__(self, name: str, content: bytes) -> None:
            self.name = name
            self._content = content
            self.size = len(content)

        def getvalue(self) -> bytes:
            return self._content

    with TemporaryDirectory() as tmp_dir:
        upload_result = upload_files(
            [
                FakeUpload(
                    "resume.txt",
                    "姓名：候选人A\n学历：本科\n专业：软件工程\n学校：测试大学\n技能栈：Python、SQL、LangGraph、RAG\n项目经历：Agent知识库项目\n实习经历：AI应用实习经历\n求职意向：AI应用实习生\n电话：13800138000".encode("utf-8"),
                ),
                FakeUpload(
                    "resume_b.txt",
                    "姓名：候选人B\n学历：本科\n专业：市场营销\n学校：测试学院\n项目经历：校园活动策划\n求职意向：AI应用实习生".encode("utf-8"),
                ),
                FakeUpload("blocked.exe", b"bad"),
            ],
            upload_type="候选人简历",
            user_id="HR001",
            user_role="hr",
            target_position="AI 应用实习生",
            storage_root=Path(tmp_dir),
            parsed_resume_data_path=Path(tmp_dir) / "parsed_resumes.json",
        )
        assert len(upload_result["files"]) == 2
        assert upload_result["files"][0]["file_name"] == "resume.txt"
        parsed_resume = upload_result["files"][0]["parsed_resume"]
        assert parsed_resume["name"] == "候选人A"
        assert parsed_resume["education"] == "本科"
        assert parsed_resume["major"] == "软件工程"
        assert "Python" in parsed_resume["skills"]
        assert parsed_resume["projects"]
        assert parsed_resume["internships"]
        assert parsed_resume["target_position"] == "AI 应用实习生"
        assert upload_result["files"][0]["resume_analysis"]["status"] == "analyzed"
        assert upload_result["files"][0]["resume_analysis"]["applied_position"]
        assert upload_result["files"][0]["resume_analysis"]["position_match"]
        assert upload_result["files"][0]["resume_analysis"]["interview_questions"]
        uploaded_sets = upload_result["files"][0]["resume_analysis"]["interview_question_sets"]
        assert uploaded_sets["technical_questions"]
        assert uploaded_sets["project_questions"]
        assert uploaded_sets["behavioral_questions"]
        assert uploaded_sets["risk_followup_questions"]
        ranking = upload_result["candidate_ranking"]
        assert len(ranking) == 2
        assert ranking[0]["match_score"] >= ranking[1]["match_score"]
        assert ranking[0]["name"] == "候选人A"
        assert ranking[0]["rank"] == 1
        assert ranking[0]["interview_question_sets"]["technical_questions"]
        assert len(upload_result["errors"]) == 1
        assert Path(upload_result["files"][0]["saved_path"]).exists()

    if original_database_path is None:
        os.environ.pop("HR_AGENT_DB_PATH", None)
    else:
        os.environ["HR_AGENT_DB_PATH"] = original_database_path
    runtime_dir.cleanup()
    print("Smoke test passed")


if __name__ == "__main__":
    main()
