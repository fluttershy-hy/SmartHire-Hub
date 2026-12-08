from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .state import Intent


@dataclass(frozen=True)
class IntentDefinition:
    intent: Intent
    display_name: str
    description: str
    keywords: tuple[str, ...]
    required_slots: tuple[str, ...]
    tool_name: str
    allowed_roles: tuple[str, ...]


CORE_INTENTS: dict[Intent, IntentDefinition] = {
    "policy_query": IntentDefinition(
        intent="policy_query",
        display_name="政策制度问答",
        description="回答公司制度、报销政策、请假流程等问题。",
        keywords=("报销", "制度", "政策", "流程", "规定", "怎么走", "怎么申请", "如何申请", "申请流程"),
        required_slots=("question",),
        tool_name="query_policy_tool",
        allowed_roles=("employee", "hr", "manager", "admin"),
    ),
    "leave_query": IntentDefinition(
        intent="leave_query",
        display_name="假期余额查询",
        description="查询员工剩余年假、病假等假勤余额。",
        keywords=("还有几天", "剩余", "假期余额", "年假余额", "年假还有", "请假余额"),
        required_slots=("user_id",),
        tool_name="query_leave_balance_tool",
        allowed_roles=("employee", "hr", "manager", "admin"),
    ),
    "leave_apply": IntentDefinition(
        intent="leave_apply",
        display_name="请假申请",
        description="根据请假天数、开始日期和原因生成请假申请单。",
        keywords=("请假", "休假", "请年假", "年假", "调休", "病假"),
        required_slots=("user_id", "leave_days", "leave_start_date"),
        tool_name="create_leave_request_tool",
        allowed_roles=("employee", "hr", "manager", "admin"),
    ),
    "salary_query": IntentDefinition(
        intent="salary_query",
        display_name="薪资查询",
        description="查询本人或授权范围内员工的工资条、扣款和实发金额。",
        keywords=("工资", "薪资", "工资条", "扣款", "社保", "公积金", "个税", "实发", "薪水"),
        required_slots=("user_id", "target_user_id"),
        tool_name="query_salary_tool",
        allowed_roles=("employee", "hr", "manager", "admin"),
    ),
    "jd_parse": IntentDefinition(
        intent="jd_parse",
        display_name="岗位 JD 解析",
        description="从岗位 JD 文本中提取岗位名称、必备技能、学历经验要求和关键词。",
        keywords=("解析JD", "解析 jd", "解析岗位", "岗位JD", "岗位 JD", "JD解析", "jd_parse", "提取JD", "新增岗位", "创建岗位"),
        required_slots=("jd_text",),
        tool_name="parse_jd_tool",
        allowed_roles=("hr", "admin"),
    ),
    "resume_parse": IntentDefinition(
        intent="resume_parse",
        display_name="简历解析",
        description="从候选人简历文本中提取技能、学历、项目经历和实习经历。",
        keywords=("解析简历", "简历解析", "提取简历", "resume_parse", "候选人信息提取"),
        required_slots=("resume_text",),
        tool_name="parse_resume_tool",
        allowed_roles=("hr", "admin"),
    ),
    "resume_match": IntentDefinition(
        intent="resume_match",
        display_name="简历岗位匹配",
        description="对简历和岗位要求进行初步匹配评分。",
        keywords=("简历", "岗位匹配", "匹配度", "筛选", "jd", "JD"),
        required_slots=("resume_text",),
        tool_name="resume_match_tool",
        allowed_roles=("hr", "admin"),
    ),
    "candidate_compare": IntentDefinition(
        intent="candidate_compare",
        display_name="候选人批量筛选",
        description="对已上传或内置候选人进行批量评分、排序并返回 Top N。",
        keywords=("批量筛选", "批量简历", "候选人排序", "候选人对比", "Top", "top", "TOP", "排名", "排序", "多份简历", "筛选Top"),
        required_slots=(),
        tool_name="candidate_compare_tool",
        allowed_roles=("hr", "admin"),
    ),
    "candidate_review_schedule": IntentDefinition(
        intent="candidate_review_schedule",
        display_name="候选人简历评估与面试排期",
        description="查看候选人简历评分，并在适合时生成面试安排。",
        keywords=("候选人简历", "简历并安排", "看看候选人简历", "查看候选人简历", "安排面试"),
        required_slots=("candidate_name",),
        tool_name="candidate_review_schedule_tool",
        allowed_roles=("hr", "admin"),
    ),
    "interview_schedule": IntentDefinition(
        intent="interview_schedule",
        display_name="面试排期",
        description="根据候选人、面试官和会议室可用时间生成面试安排。",
        keywords=("面试", "排期", "安排", "一面", "二面", "面试官", "会议室", "候选人"),
        required_slots=("candidate_name", "interview_time", "interviewer"),
        tool_name="schedule_interview_tool",
        allowed_roles=("hr", "admin"),
    ),
    "report_generate": IntentDefinition(
        intent="report_generate",
        display_name="报表生成",
        description="生成招聘、假勤和流程审批相关统计报表。",
        keywords=("报表", "统计", "看板", "漏斗", "汇总", "生成报告", "数据报告"),
        required_slots=("report_type",),
        tool_name="generate_report_tool",
        allowed_roles=("hr", "manager", "admin"),
    ),
    "login": IntentDefinition(
        intent="login",
        display_name="身份登录/切换",
        description="根据用户自然语言切换员工、HR、主管或管理员身份。",
        keywords=("登录", "切换身份", "切换到", "使用", "身份", "账号", "进入系统"),
        required_slots=("target_role",),
        tool_name="login_tool",
        allowed_roles=("employee", "hr", "manager", "admin"),
    ),
}


CHINESE_DIGITS = {
    "一": 1,
    "二": 2,
    "两": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
    "十": 10,
}


def detect_intent(text: str) -> tuple[Intent, float, str]:
    normalized = text.strip()
    if not normalized:
        return "unknown", 0.0, "输入为空"

    scores: list[tuple[Intent, int]] = []
    for intent, definition in CORE_INTENTS.items():
        score = sum(1 for keyword in definition.keywords if keyword.lower() in normalized.lower())
        if score:
            scores.append((intent, score))

    if not scores:
        return "unknown", 0.2, "未命中核心意图关键词"

    scores.sort(key=lambda item: item[1], reverse=True)
    intent, score = scores[0]
    confidence = min(0.95, 0.55 + score * 0.15)
    return intent, confidence, f"命中 {score} 个关键词"


def extract_slots(
    intent: Intent,
    text: str,
    user_id: str,
    base_slots: dict[str, Any] | None = None,
) -> dict[str, Any]:
    slots: dict[str, Any] = dict(base_slots or {})

    if intent in {"policy_query", "unknown"}:
        slots["question"] = text

    if intent in {"leave_query", "leave_apply", "salary_query"}:
        slots["user_id"] = user_id

    if intent == "leave_apply":
        leave_days = _extract_leave_days(text)
        if leave_days is not None:
            slots["leave_days"] = leave_days
        leave_start_date = _extract_leave_start_date(text)
        if leave_start_date:
            slots["leave_start_date"] = leave_start_date
        if "病假" in text:
            slots["leave_type"] = "病假"
        elif "调休" in text:
            slots["leave_type"] = "调休"
        elif "leave_type" not in slots:
            slots["leave_type"] = "年假"
        slots["reason"] = text

    if intent == "resume_match":
        slots["resume_text"] = text

    if intent == "jd_parse":
        slots["jd_text"] = text

    if intent == "resume_parse":
        slots["resume_text"] = text

    if intent == "candidate_compare":
        target_position = _extract_interview_position(text, None)
        if target_position:
            slots["target_position"] = target_position
        top_n = _extract_top_n(text)
        if top_n:
            slots["top_n"] = top_n

    if intent == "candidate_review_schedule":
        slots["candidate_name"] = _extract_candidate_name(text) or "候选人A"
        duration = _extract_duration_minutes(text)
        if duration:
            slots["duration_minutes"] = duration

    if intent == "salary_query":
        slots["target_user_id"] = _extract_target_user_id(text, user_id)
        month = _extract_month(text)
        if month:
            slots["salary_month"] = month

    if intent == "interview_schedule":
        candidate_name = _extract_candidate_name(text)
        if candidate_name:
            slots["candidate_name"] = candidate_name
        position = _extract_interview_position(text, slots.get("candidate_name"))
        if position:
            slots["position"] = position
        interview_round = _extract_interview_round(text)
        if interview_round:
            slots["interview_round"] = interview_round
        interview_time = _extract_interview_time(text)
        if interview_time:
            slots["interview_time"] = interview_time
        interviewer = _extract_interviewer(text)
        if interviewer:
            slots["interviewer"] = interviewer
        interview_method = _extract_interview_method(text)
        if interview_method:
            slots["interview_method"] = interview_method
        location_or_link = _extract_interview_location_or_link(text)
        if location_or_link:
            slots["location_or_link"] = location_or_link
        duration = _extract_duration_minutes(text)
        if duration:
            slots["duration_minutes"] = duration

    if intent == "report_generate":
        slots["report_type"] = _extract_report_type(text)

    if intent == "login":
        target_role = _extract_target_role(text)
        if target_role:
            slots["target_role"] = target_role

    return slots


def find_missing_slots(intent: Intent, slots: dict[str, Any]) -> list[str]:
    definition = CORE_INTENTS.get(intent)
    if not definition:
        return []

    return [slot for slot in definition.required_slots if not slots.get(slot)]


def get_tool_name(intent: Intent) -> str:
    definition = CORE_INTENTS.get(intent)
    return definition.tool_name if definition else ""


def get_allowed_roles(intent: Intent) -> tuple[str, ...]:
    definition = CORE_INTENTS.get(intent)
    return definition.allowed_roles if definition else ()


def _extract_leave_days(text: str) -> int | None:
    digit_match = re.search(r"(\d+)\s*天", text)
    if digit_match:
        return int(digit_match.group(1))

    chinese_match = re.search(r"([一二两三四五六七八九十])\s*天", text)
    if chinese_match:
        return CHINESE_DIGITS.get(chinese_match.group(1))

    return None


def _extract_leave_start_date(text: str) -> str | None:
    iso_match = re.search(r"(20\d{2}[-/.]\d{1,2}[-/.]\d{1,2})", text)
    if iso_match:
        return iso_match.group(1).replace("/", "-").replace(".", "-")

    month_day_match = re.search(r"(\d{1,2})\s*月\s*(\d{1,2})\s*[日号]?", text)
    if month_day_match:
        month = int(month_day_match.group(1))
        day = int(month_day_match.group(2))
        return f"{month:02d}月{day:02d}日"

    dash_match = re.search(r"(\d{1,2})[-/.](\d{1,2})", text)
    if dash_match:
        month = int(dash_match.group(1))
        day = int(dash_match.group(2))
        return f"{month:02d}-{day:02d}"

    if "后天" in text:
        return "后天"
    if "明天" in text:
        return "明天"
    if "今天" in text:
        return "今天"

    return None


def _extract_target_user_id(text: str, default_user_id: str) -> str:
    employee_match = re.search(r"([A-Za-z]{1,3}\d{3,6})", text)
    if employee_match:
        return employee_match.group(1).upper()

    if "李四" in text or "下属" in text:
        return "E202608"
    if "张三" in text or "张同学" in text:
        return "E202607"
    if "自己" in text or "本人" in text or "我" in text:
        return default_user_id

    return default_user_id


def _extract_month(text: str) -> str | None:
    year_month_match = re.search(r"(20\d{2})[-/.年](\d{1,2})月?", text)
    if year_month_match:
        year = int(year_month_match.group(1))
        month = int(year_month_match.group(2))
        return f"{year:04d}-{month:02d}"

    month_match = re.search(r"(\d{1,2})\s*月", text)
    if month_match:
        month = int(month_match.group(1))
        return f"2026-{month:02d}"

    if "上月" in text or "上个月" in text:
        return "2026-06"
    if "本月" in text or "这个月" in text or "当月" in text:
        return "2026-07"

    return None


def _extract_candidate_name(text: str) -> str:
    candidate_match = re.search(r"候选人\s*([A-Za-z0-9]+)", text)
    if candidate_match:
        return "候选人" + candidate_match.group(1)

    return ""


def _extract_interview_position(text: str, candidate_name: str | None = None) -> str:
    if "AI" in text or "大模型" in text or "RAG" in text or "Agent" in text:
        return "AI 应用实习生"
    if "Java" in text or "后端" in text:
        return "Java 后端实习生"
    if "前端" in text or "Vue" in text or "React" in text:
        return "前端开发实习生"
    if candidate_name == "候选人A":
        return "AI 应用实习生"
    if candidate_name == "候选人B":
        return "Java 后端实习生"
    return ""


def _extract_interview_round(text: str) -> str:
    if "终面" in text:
        return "终面"
    if "三面" in text or "第三轮" in text:
        return "三面"
    if "二面" in text or "第二轮" in text:
        return "二面"
    if "一面" in text or "第一轮" in text or "初面" in text:
        return "一面"
    return "一面" if "面试" in text else ""


def _extract_interview_time(text: str) -> str:
    weekday_match = re.search(r"(本周|下周)?(周[一二三四五六日天])\s*(上午|下午|晚上|中午)?\s*(\d{1,2})\s*[点:：](\d{1,2})?", text)
    if weekday_match:
        prefix = weekday_match.group(1) or ""
        weekday = weekday_match.group(2)
        period = weekday_match.group(3) or ""
        hour = int(weekday_match.group(4))
        minute = int(weekday_match.group(5) or 0)
        if period == "下午" and hour < 12:
            hour += 12
        return f"{prefix}{weekday} {hour:02d}:{minute:02d}"

    date_time_match = re.search(
        r"((?:20\d{2}[-/.年])?\d{1,2}\s*[月/-]\s*\d{1,2}\s*[日号]?)\s*(上午|下午|晚上|中午)?\s*(\d{1,2})\s*[点:：](\d{1,2})?",
        text,
    )
    if date_time_match:
        date_text = re.sub(r"\s+", "", date_time_match.group(1))
        period = date_time_match.group(2) or ""
        hour = int(date_time_match.group(3))
        minute = int(date_time_match.group(4) or 0)
        if period == "下午" and hour < 12:
            hour += 12
        return f"{date_text} {hour:02d}:{minute:02d}"

    relative_match = re.search(r"(今天|明天|后天)\s*(上午|下午|晚上|中午)?\s*(\d{1,2})\s*[点:：](\d{1,2})?", text)
    if relative_match:
        day = relative_match.group(1)
        period = relative_match.group(2) or ""
        hour = int(relative_match.group(3))
        minute = int(relative_match.group(4) or 0)
        if period == "下午" and hour < 12:
            hour += 12
        return f"{day} {hour:02d}:{minute:02d}"

    return ""


def _extract_interviewer(text: str) -> str:
    patterns = [
        r"面试官(?:是|为|：|:)?\s*([\u4e00-\u9fffA-Za-z0-9 ]{2,12})",
        r"由\s*([\u4e00-\u9fffA-Za-z0-9 ]{2,12})\s*面试",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            value = match.group(1).strip(" ，,。；;")
            value = re.split(r"(线上|线下|腾讯会议|会议室|时间|地点|方式)", value)[0].strip()
            if value and value not in {"一面", "二面", "三面", "终面", "面试"}:
                return value
    return ""


def _extract_interview_method(text: str) -> str:
    if "腾讯会议" in text:
        return "线上腾讯会议"
    if "飞书" in text:
        return "线上飞书会议"
    if "钉钉" in text:
        return "线上钉钉会议"
    if "线上" in text or "远程" in text:
        return "线上面试"
    if "线下" in text or "会议室" in text or "现场" in text:
        return "线下面试"
    return ""


def _extract_interview_location_or_link(text: str) -> str:
    url_match = re.search(r"https?://\S+", text)
    if url_match:
        return url_match.group(0).rstrip("，,。；;")
    if "腾讯会议" in text:
        meeting_match = re.search(r"腾讯会议(?:链接|号|：|:)?\s*([A-Za-z0-9:/._-]{4,})", text)
        if meeting_match:
            return f"腾讯会议 {meeting_match.group(1)}"
        return "腾讯会议链接待生成"
    room_match = re.search(r"(会议室\s*[A-Za-z0-9一二三四五六七八九十号室-]*)", text)
    if room_match:
        return room_match.group(1).strip()
    location_match = re.search(r"(地点|地址)(?:是|为|：|:)?\s*([^，,。；;]+)", text)
    if location_match:
        return location_match.group(2).strip()
    return ""


def _extract_duration_minutes(text: str) -> int | None:
    minute_match = re.search(r"(\d+)\s*分钟", text)
    if minute_match:
        return int(minute_match.group(1))

    hour_match = re.search(r"(\d+)\s*(小时|个小时)", text)
    if hour_match:
        return int(hour_match.group(1)) * 60

    return None


def _extract_top_n(text: str) -> int | None:
    match = re.search(r"(?:Top|top|TOP)\s*(\d+)", text)
    if match:
        return int(match.group(1))

    chinese_match = re.search(r"前\s*(\d+)\s*(?:名|个|位)?", text)
    if chinese_match:
        return int(chinese_match.group(1))

    return None


def _extract_report_type(text: str) -> str:
    if "招聘" in text or "漏斗" in text or "候选人" in text:
        return "recruiting"
    if "请假" in text or "假勤" in text or "考勤" in text:
        return "leave"
    return "hr_summary"


def _extract_target_role(text: str) -> str | None:
    lowered = text.lower()
    if "hr" in lowered or "人事" in text or "招聘" in text:
        return "hr"
    if "主管" in text or "经理" in text or "manager" in lowered:
        return "manager"
    if "管理员" in text or "admin" in lowered:
        return "admin"
    if "员工" in text or "employee" in lowered:
        return "employee"
    return None
