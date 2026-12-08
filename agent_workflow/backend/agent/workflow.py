from __future__ import annotations

try:
    from langgraph.graph import END, StateGraph
except ModuleNotFoundError:
    END = "__end__"
    StateGraph = None

from .intent_recognizer import recognize_user_intent
from .intents import get_allowed_roles
from .state import AgentState
from .tool_router import route_after_tool_selection, run_selected_tool, select_tool


def recognize_intent(state: AgentState) -> AgentState:
    return recognize_user_intent(state)


def check_permission(state: AgentState) -> AgentState:
    user_role = state.get("user_role", "employee")
    intents = state.get("intents") or [state.get("intent", "unknown")]
    denied = []

    for intent in intents:
        allowed_roles = get_allowed_roles(intent)
        if allowed_roles and user_role not in allowed_roles:
            denied.append((intent, "当前账号没有该功能权限，请切换有权限的角色后再试。"))

    if denied:
        denied_text = "；".join(f"{intent}: {message}" for intent, message in denied)
        return {
            "auth_passed": False,
            "auth_message": denied_text,
            "final_answer": denied_text,
        }

    return {"auth_passed": True, "auth_message": "权限校验通过"}


def check_required_slots(state: AgentState) -> AgentState:
    missing_slots = state.get("missing_slots", [])
    if not missing_slots:
        return {}

    labels = {
        "leave_days": "请假天数",
        "leave_start_date": "开始日期",
        "jd_text": "岗位 JD 内容",
        "resume_text": "简历内容",
        "target_user_id": "查询对象",
        "candidate_name": "候选人",
        "interview_time": "面试时间",
        "interviewer": "面试官",
        "interview_method": "面试方式",
        "location_or_link": "面试地点/会议链接",
        "position": "岗位",
        "interview_round": "面试轮次",
        "report_type": "报表类型",
        "target_role": "目标身份",
        "question": "问题内容",
        "user_id": "用户编号",
    }
    missing_text = "、".join(labels.get(slot.split(".")[-1], slot) for slot in missing_slots)
    if state.get("intent") == "interview_schedule":
        return {
            "final_answer": f"请补充{missing_text}，我再帮你生成面试安排。",
        }
    return {
        "final_answer": f"还需要补充：{missing_text}。例如：请三天年假，从明天开始。",
    }


def generate_answer(state: AgentState) -> AgentState:
    if state.get("final_answer"):
        return {}

    tool_results = state.get("tool_results", [])
    if len(tool_results) > 1:
        answer = "；".join(_format_tool_answer(item["intent"], item.get("tool_result", {})) for item in tool_results)
        return {"final_answer": answer}

    intent = state.get("intent", "unknown")
    result = state.get("tool_result", {})
    return {"final_answer": _format_tool_answer(intent, result)}


def _format_tool_answer(intent: str, result: dict) -> str:
    if intent == "policy_query":
        source = result.get("source")
        return f"{result.get('answer')}（来源：{source}）"

    if intent == "leave_query":
        return (
            f"你当前剩余年假 {result.get('annual_leave_days', 0)} 天，"
            f"病假 {result.get('sick_leave_days', 0)} 天。"
        )

    if intent == "leave_apply":
        return (
            f"{result.get('message')} 申请编号：{result.get('request_id')}。"
            f"类型：{result.get('leave_type')}，"
            f"开始日期：{result.get('leave_start_date')}，"
            f"天数：{result.get('leave_days')} 天。"
        )

    if intent == "jd_parse":
        return _format_jd_parse_answer(result)

    if intent == "resume_parse":
        return _format_resume_parse_answer(result)

    if intent == "resume_match":
        return _format_resume_answer(result)

    if intent == "candidate_compare":
        return _format_candidate_compare_answer(result)

    if intent == "candidate_review_schedule":
        if not result.get("resume_found"):
            return result.get("message", "未找到候选人简历。")
        resume_answer = _format_resume_answer(result.get("resume_result", {}), result.get("candidate_name"))
        schedule_answer = _format_schedule_answer(result.get("schedule_result", {}))
        return f"{resume_answer} {schedule_answer}"

    if intent == "salary_query":
        if not result.get("allowed"):
            return f"薪资查询被拒绝：{result.get('reason')}"
        if not result.get("found", True):
            return result.get("message", "未找到工资条。")
        deductions = result.get("deductions", {})
        return (
            f"{result.get('month')} 工资条：基本工资 {result.get('base_salary')} 元，"
            f"绩效 {result.get('performance_bonus')} 元，"
            f"社保 {deductions.get('social_security')} 元，"
            f"公积金 {deductions.get('housing_fund')} 元，"
            f"个税 {deductions.get('tax')} 元，"
            f"实发工资 {result.get('net_salary')} 元。"
        )

    if intent == "interview_schedule":
        return _format_schedule_answer(result)

    if intent == "report_generate":
        return f"{result.get('title')}：{result.get('summary')}"

    if intent == "login":
        return result.get("message", "身份切换完成。")

    return "暂时无法识别你的需求，可以换一种说法，例如：我还有几天年假？"


def _format_resume_answer(result: dict, candidate_name: str | None = None) -> str:
    dimension_scores = result.get("dimension_scores", {})
    prefix = f"{candidate_name} " if candidate_name else ""
    analysis = result.get("resume_analysis", {})
    position_match = result.get("position_match", {})
    applied_position = result.get("applied_position") or position_match.get("position") or analysis.get("target_position") or "目标岗位"
    strengths = "；".join(analysis.get("strengths", [])[:2])
    risks = "；".join(analysis.get("risks", [])[:2])
    question_groups = result.get("question_groups", [])
    focus_text = "；".join(group.get("focus", "") for group in question_groups[:3])
    questions = []
    for group in question_groups[:3]:
        group_questions = group.get("questions", [])
        if group_questions:
            questions.append(f"{group.get('focus')}：{group_questions[0]}")
    question_text = "；".join(questions)
    return (
        f"{prefix}投递岗位：{applied_position}；"
        f"岗位匹配度：{position_match.get('score', result.get('score'))} 分（{position_match.get('level', '待评估')}）；"
        f"简历综合评分：{result.get('score')} 分；"
        f"技能匹配 {dimension_scores.get('skill_match', 0)} 分，"
        f"项目经验 {dimension_scores.get('project_experience', 0)} 分，"
        f"学历背景 {dimension_scores.get('education', 0)} 分，"
        f"实习/工作经历 {dimension_scores.get('internship_experience', 0)} 分，"
        f"关键词覆盖 {dimension_scores.get('keyword_coverage', 0)} 分。"
        f"{result.get('recommendation', '')}"
        f" 简历亮点：{strengths or '暂未识别出明显亮点'}。"
        f" 风险/缺口：{risks or '暂无明显风险'}。"
        f" 建议考察方向：{focus_text or '项目细节、个人贡献和岗位动机'}。"
        f" 面试追问示例：{question_text or '围绕项目细节、代码质量、团队协作和岗位动机继续追问'}。"
    )


def _format_jd_parse_answer(result: dict) -> str:
    return (
        f"岗位 JD 已解析：岗位为 {result.get('position', '待确认岗位')}；"
        f"必备技能：{'、'.join(result.get('required_skills', [])) or '未识别'}；"
        f"学历要求：{result.get('education_requirement', '未识别')}；"
        f"经验要求：{result.get('min_experience_years', 0)} 年及以上；"
        f"关键词：{'、'.join(result.get('keywords', [])) or '未识别'}。"
    )


def _format_resume_parse_answer(result: dict) -> str:
    return (
        f"简历已解析：技能栈：{'、'.join(result.get('skills', [])) or '未识别'}；"
        f"学历：{result.get('education', '未识别')}；"
        f"经验年限：{result.get('experience_years', 0)} 年；"
        f"项目关键词：{'、'.join(result.get('project_keywords', [])) or '未识别'}；"
        f"是否体现实习/实践经历：{'是' if result.get('has_internship') else '否'}。"
    )


def _format_candidate_compare_answer(result: dict) -> str:
    top_candidates = result.get("top_candidates", [])
    if not top_candidates:
        return "暂未找到可筛选的候选人，请先上传简历或补充候选人数据。"

    rows = []
    for item in top_candidates:
        rows.append(
            f"#{item.get('rank')} {item.get('name')}：{item.get('score')} 分，"
            f"{item.get('match_level')}，"
            f"{'建议面试' if item.get('recommended_for_interview') else '暂不优先'}"
        )
    return (
        f"{result.get('summary')} 目标岗位：{result.get('target_position')}。"
        f"排序结果：{'；'.join(rows)}。"
    )


def _format_schedule_answer(result: dict) -> str:
    if result.get("status") == "scheduled":
        if result.get("mode") == "direct_arrangement":
            return (
                f"{result.get('candidate_name')}的{result.get('interview_round', '面试')}已安排：\n\n"
                f"岗位：{result.get('position')}\n"
                f"时间：{result.get('interview_time')}\n"
                f"面试官：{result.get('interviewer')}\n"
                f"方式：{result.get('interview_method')}\n"
                f"地点/会议链接：{result.get('location_or_link')}"
            )
        return (
            f"已为 {result.get('candidate_name')} 安排面试："
            f"{result.get('start_time')} - {result.get('end_time')}，"
            f"面试官 {result.get('interviewer')}，地点 {result.get('room')}。"
        )
    return f"暂未找到可用面试时间：{result.get('conflict_reason')}"


class LinearAgentGraph:
    """Fallback executor used when langgraph is not installed locally."""

    def invoke(self, initial_state: AgentState) -> AgentState:
        state: AgentState = dict(initial_state)

        for node in (
            recognize_intent,
            check_permission,
            check_required_slots,
            select_tool,
        ):
            state.update(node(state))

        if route_after_tool_selection(state) == "run_tool":
            state.update(run_selected_tool(state))

        state.update(generate_answer(state))
        state["graph_runtime"] = "linear_fallback"
        return state


def build_hr_agent_graph():
    if StateGraph is None:
        return LinearAgentGraph()

    graph = StateGraph(AgentState)

    graph.add_node("recognize_intent", recognize_intent)
    graph.add_node("check_permission", check_permission)
    graph.add_node("check_required_slots", check_required_slots)
    graph.add_node("select_tool", select_tool)
    graph.add_node("run_tool", run_selected_tool)
    graph.add_node("generate_answer", generate_answer)

    graph.set_entry_point("recognize_intent")
    graph.add_edge("recognize_intent", "check_permission")
    graph.add_edge("check_permission", "check_required_slots")
    graph.add_edge("check_required_slots", "select_tool")
    graph.add_conditional_edges(
        "select_tool",
        route_after_tool_selection,
        {
            "run_tool": "run_tool",
            "generate_answer": "generate_answer",
        },
    )
    graph.add_edge("run_tool", "generate_answer")
    graph.add_edge("generate_answer", END)

    return graph.compile()


def run_agent(
    user_input: str,
    user_id: str = "u001",
    user_role: str = "employee",
    pending_state: AgentState | None = None,
    history: list[dict[str, str]] | None = None,
) -> AgentState:
    app = build_hr_agent_graph()
    initial_state: AgentState = {
        "user_input": user_input,
        "user_id": user_id,
        "user_role": user_role,
        "history": history or [],
    }
    if pending_state:
        initial_state.update(
            {
                "pending_intent": pending_state.get("pending_intent", "unknown"),
                "pending_slots": pending_state.get("pending_slots", {}),
                "pending_missing_slots": pending_state.get("pending_missing_slots", []),
            }
        )

    return app.invoke(initial_state)
