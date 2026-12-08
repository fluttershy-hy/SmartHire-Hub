from __future__ import annotations

from datetime import date


METRICS = [
    {"label": "今日接收简历", "value": "24", "delta": "+8"},
    {"label": "待解析简历", "value": "6", "delta": "-3"},
    {"label": "高匹配候选人", "value": "9", "delta": "+4"},
    {"label": "待安排面试", "value": "5", "delta": "+2"},
]

JOB_POSITIONS = [
    {
        "position": "AI 应用实习生",
        "department": "智能应用组",
        "headcount": 3,
        "location": "武汉",
        "salary": "180-220 元/天",
        "status": "招聘中",
        "required_skills": "Python、FastAPI、RAG、LangGraph",
        "bonus_skills": "大模型应用、向量数据库、Agent 项目经验",
    },
    {
        "position": "Java 后端实习生",
        "department": "研发中心",
        "headcount": 4,
        "location": "武汉",
        "salary": "150-200 元/天",
        "status": "招聘中",
        "required_skills": "Java、Spring Boot、MySQL、RESTful API",
        "bonus_skills": "权限系统、流程审批、接口联调经验",
    },
    {
        "position": "前端开发实习生",
        "department": "体验技术组",
        "headcount": 2,
        "location": "武汉",
        "salary": "150-200 元/天",
        "status": "招聘中",
        "required_skills": "Vue3、TypeScript、组件化、接口对接",
        "bonus_skills": "可视化看板、交互设计、工程化经验",
    },
    {
        "position": "产品助理",
        "department": "产品运营组",
        "headcount": 1,
        "location": "武汉",
        "salary": "120-180 元/天",
        "status": "待开放",
        "required_skills": "需求分析、原型设计、数据整理、沟通协作",
        "bonus_skills": "HR 系统、招聘流程、答辩材料整理",
    },
]

CANDIDATES = [
    {
        "name": "张明",
        "position": "Java 后端实习生",
        "score": 88,
        "match_level": "高匹配",
        "recommendation": "建议面试",
        "education": "本科",
        "major": "软件工程",
        "school": "武汉大学",
        "experience": "2 个项目",
        "source": "校园招聘",
        "status": "待面试",
        "phone": "138****2607",
        "email": "zhangming@example.com",
        "skills": "Java、Spring Boot、MySQL、Redis",
        "projects": ["校园招聘管理系统（负责 Spring Boot 接口、岗位匹配和 MySQL 表设计）"],
        "internships": ["企业后端开发实习（参与接口联调与数据库设计）"],
        "reason": "后端基础扎实，有企业系统开发和数据库设计经历。",
        "risk": "简历中接口压测和线上部署经验描述较少。",
    },
    {
        "name": "李佳",
        "position": "前端开发实习生",
        "score": 86,
        "match_level": "高匹配",
        "recommendation": "建议进入一面",
        "education": "本科",
        "major": "计算机科学与技术",
        "school": "华中科技大学",
        "experience": "1 段实习",
        "source": "内推",
        "status": "待 HR 确认",
        "phone": "136****0718",
        "email": "lijia@example.com",
        "skills": "Vue3、React、TypeScript、ECharts",
        "projects": ["招聘数据看板（负责 Vue3 组件化、ECharts 图表和接口兜底）"],
        "internships": ["前端开发实习（参与招聘后台页面迭代）"],
        "reason": "组件化和可视化经验较好，适合前端展示与看板开发。",
        "risk": "大型项目协作经验仍需面试进一步确认。",
    },
    {
        "name": "王然",
        "position": "AI 应用实习生",
        "score": 91,
        "match_level": "高匹配",
        "recommendation": "优先推荐",
        "education": "硕士",
        "major": "人工智能",
        "school": "武汉大学",
        "experience": "3 个项目",
        "source": "招聘网站",
        "status": "已推荐",
        "phone": "159****1024",
        "email": "wangran@example.com",
        "skills": "Python、FastAPI、RAG、LangGraph",
        "projects": ["企业知识库问答助手（负责 RAG 检索、LangGraph 工作流和评测优化）"],
        "internships": ["AI 应用实习（参与知识库评测与服务部署）"],
        "reason": "有 Agent 知识库项目经验，技术栈与 AI 应用岗位高度一致。",
        "risk": "模型评估和上线运维经验需要继续追问。",
    },
    {
        "name": "陈露",
        "position": "AI 应用实习生",
        "score": 75,
        "match_level": "中匹配",
        "recommendation": "可作为备选",
        "education": "本科",
        "major": "数据科学",
        "school": "中南财经政法大学",
        "experience": "1 个项目",
        "source": "宣讲会",
        "status": "待评分复核",
        "phone": "137****0821",
        "email": "chenlu@example.com",
        "skills": "Python、SQL、数据分析、Prompt",
        "projects": ["客服文本分析项目（负责 SQL 数据清洗与提示词实验）"],
        "internships": [],
        "reason": "数据处理能力较好，具备 AI 应用入门基础。",
        "risk": "Agent 工程经验不足，建议补充项目细节。",
    },
]

RESUME_QUEUE = [
    {
        "序号": 1,
        "文件名": "wangran_resume.pdf",
        "文件类型": "PDF",
        "大小KB": 842.5,
        "目标岗位": "AI 应用实习生",
        "来源": "招聘网站",
        "状态": "已接收",
        "下一步": "等待解析",
    },
    {
        "序号": 2,
        "文件名": "lijia_resume.docx",
        "文件类型": "DOCX",
        "大小KB": 518.0,
        "目标岗位": "前端开发实习生",
        "来源": "内推",
        "状态": "已接收",
        "下一步": "等待评分",
    },
    {
        "序号": 3,
        "文件名": "chenlu_resume.md",
        "文件类型": "MD",
        "大小KB": 126.8,
        "目标岗位": "AI 应用实习生",
        "来源": "宣讲会",
        "状态": "待 HR 确认",
        "下一步": "补充联系方式",
    },
]

SCORE_RULES = [
    {"维度": "技能匹配", "分值": 30, "说明": "候选人技能与岗位必备技能的重合度"},
    {"维度": "项目经验", "分值": 25, "说明": "是否有与岗位相关的项目实践"},
    {"维度": "实习/工作经历", "分值": 20, "说明": "是否具备真实团队或企业环境经验"},
    {"维度": "学历背景", "分值": 15, "说明": "专业、学历与岗位要求的匹配情况"},
    {"维度": "关键词覆盖", "分值": 10, "说明": "岗位 JD 核心关键词覆盖情况"},
]

INTERVIEW_ROWS = [
    {
        "候选人": "王然",
        "岗位": "AI 应用实习生",
        "面试时间": "2026-07-12 15:00",
        "面试官": "张经理",
        "方式": "线上",
        "状态": "已安排",
    },
    {
        "候选人": "张明",
        "岗位": "Java 后端实习生",
        "面试时间": "待确认",
        "面试官": "刘主管",
        "方式": "线下",
        "状态": "待安排",
    },
    {
        "候选人": "李佳",
        "岗位": "前端开发实习生",
        "面试时间": "待确认",
        "面试官": "黄 HR",
        "方式": "线上",
        "状态": "待 HR 确认",
    },
]

INTERVIEW_QUESTIONS = {
    "AI 应用实习生": [
        "请介绍你在 Agent 知识库项目中负责的模块。",
        "LangGraph 在你的项目中承担了什么作用？",
        "RAG 检索效果不好时，你会如何优化？",
        "请描述一次你处理模型输出不稳定问题的经历。",
    ],
    "Java 后端实习生": [
        "请介绍你做过的 Spring Boot 项目结构。",
        "你如何设计一个简历上传接口？",
        "MySQL 索引失效时通常有哪些原因？",
        "请说明一次接口联调问题的排查过程。",
    ],
    "前端开发实习生": [
        "请介绍你做过的组件化设计。",
        "你如何处理接口失败时的页面兜底？",
        "ECharts 看板如何保证数据可读性？",
        "请说明一次页面性能或布局问题的优化过程。",
    ],
}

RECRUITMENT_FUNNEL = [
    {"阶段": "简历投递", "人数": 120, "转化率": "100%"},
    {"阶段": "初筛通过", "人数": 60, "转化率": "50%"},
    {"阶段": "一面", "人数": 35, "转化率": "58.3%"},
    {"阶段": "二面", "人数": 18, "转化率": "51.4%"},
    {"阶段": "Offer", "人数": 8, "转化率": "44.4%"},
    {"阶段": "入职", "人数": 5, "转化率": "62.5%"},
]

SOURCE_DISTRIBUTION = [
    {"来源": "校园招聘", "人数": 48},
    {"来源": "招聘网站", "人数": 36},
    {"来源": "内推", "人数": 24},
    {"来源": "宣讲会", "人数": 12},
]

SCORE_DISTRIBUTION = [
    {"分数区间": "90-100", "人数": 6},
    {"分数区间": "80-89", "人数": 14},
    {"分数区间": "70-79", "人数": 18},
    {"分数区间": "60-69", "人数": 9},
    {"分数区间": "60 以下", "人数": 5},
]

DAILY_RESUME_TREND = [
    {"日期": "07-05", "接收简历": 12},
    {"日期": "07-06", "接收简历": 16},
    {"日期": "07-07", "接收简历": 21},
    {"日期": "07-08", "接收简历": 18},
    {"日期": "07-09", "接收简历": 24},
]

RECRUITMENT_DOCS = [
    {"name": "AI 应用实习生 JD.docx", "type": "岗位 JD", "status": "已入库"},
    {"name": "招聘流程说明.pdf", "type": "招聘制度", "status": "已入库"},
    {"name": "面试评分规则.docx", "type": "评价标准", "status": "待解析"},
]

POLICY_DOCS = RECRUITMENT_DOCS

CHAT_EXAMPLES = [
    "帮我筛选适合 AI 应用实习生的候选人",
    "总结王然这份简历的优势和风险",
    "给张明生成 Java 后端实习生面试问题",
    "安排李佳明天下午三点线上面试",
]

LEGACY_LEAVE_REQUESTS = [
    {
        "id": "L-20260707-001",
        "applicant": "张同学",
        "type": "年假",
        "start": "2026-07-20",
        "days": 1,
        "status": "待主管审批",
    },
    {
        "id": "L-20260706-003",
        "applicant": "陈同学",
        "type": "事假",
        "start": "2026-07-18",
        "days": 0.5,
        "status": "已通过",
    },
]

LEGACY_EXPENSE_REQUESTS = [
    {"id": "E-001", "name": "差旅报销", "amount": 320.0, "status": "待审批"},
    {"id": "E-002", "name": "办公用品", "amount": 89.5, "status": "已通过"},
]

LEAVE_REQUESTS = LEGACY_LEAVE_REQUESTS
EXPENSE_REQUESTS = LEGACY_EXPENSE_REQUESTS


def build_leave_payload(reason: str = "个人事务") -> dict:
    return {
        "userId": 1,
        "startTime": date(2026, 7, 20).isoformat(),
        "endTime": date(2026, 7, 20).isoformat(),
        "reason": reason,
    }


def mock_agent_reply(message: str) -> dict:
    if "面试" in message or "安排" in message:
        return {
            "intent": "interview_schedule",
            "summary": "已识别到面试安排需求，建议先确认候选人、岗位、时间、面试官和面试方式。",
            "steps": [
                "识别招聘意图：面试安排",
                "校验当前身份是否具备招聘管理权限",
                "提取候选人、岗位、时间和面试方式",
                "生成面试安排建议",
            ],
            "result": "可为李佳安排前端开发实习生一面，建议时间为明天下午 15:00，方式为线上面试。",
            "payload": {
                "candidateName": "李佳",
                "targetPosition": "前端开发实习生",
                "interviewTime": "明天 15:00",
                "interviewer": "黄 HR",
                "interviewMode": "线上",
                "nextAction": "确认面试官和会议链接",
            },
        }

    if "问题" in message or "面试题" in message:
        return {
            "intent": "interview_question",
            "summary": "已根据岗位和简历生成面试问题。",
            "steps": ["读取岗位能力要求", "提取候选人项目经历", "生成技术问题和追问问题"],
            "result": "建议重点追问项目职责、技术深度、协作经历和问题排查能力。",
            "payload": {
                "targetPosition": "Java 后端实习生",
                "questionCount": 4,
                "focus": "Spring Boot 项目结构、接口设计、数据库设计、联调排查",
            },
        }

    if "漏斗" in message or "统计" in message or "报表" in message:
        return {
            "intent": "recruitment_report",
            "summary": "已生成招聘漏斗分析。",
            "steps": ["汇总各阶段候选人数量", "计算阶段转化率", "识别流失较高环节", "生成改进建议"],
            "result": "当前初筛阶段流失较明显，建议优化 JD 描述并扩大高匹配简历来源。",
            "payload": {
                "resumeCount": 120,
                "screenPassCount": 60,
                "offerCount": 8,
                "riskStage": "初筛",
            },
        }

    if "对比" in message or "比较" in message:
        return {
            "intent": "candidate_compare",
            "summary": "已对候选人进行对比。",
            "steps": ["读取候选人评分", "比较技能与项目经验", "识别推荐优先级"],
            "result": "王然更适合 AI 应用实习生岗位，张明更适合 Java 后端实习生岗位。",
            "payload": {
                "firstCandidate": "王然",
                "secondCandidate": "张明",
                "recommendation": "按岗位分别推进面试",
            },
        }

    if "JD" in message or "岗位" in message:
        return {
            "intent": "jd_parse",
            "summary": "已识别到岗位 JD 分析需求。",
            "steps": ["提取岗位名称", "提取必备技能", "提取加分项", "生成筛选标准"],
            "result": "AI 应用实习生岗位重点关注 Python、FastAPI、RAG、LangGraph 和 Agent 项目经验。",
            "payload": {
                "targetPosition": "AI 应用实习生",
                "requiredSkills": "Python、FastAPI、RAG、LangGraph",
                "scoreThreshold": 80,
            },
        }

    if "简历" in message or "候选人" in message or "筛选" in message or "匹配" in message or "评分" in message:
        return {
            "intent": "resume_match",
            "summary": "已完成候选人与岗位的匹配分析。",
            "steps": [
                "识别招聘意图：简历匹配",
                "校验 HR 招聘权限",
                "抽取候选人技能、学历和项目经历",
                "按岗位 JD 计算匹配评分",
                "生成推荐理由和风险提示",
            ],
            "result": "王然与 AI 应用实习生岗位匹配度较高，综合评分 91 分，建议优先进入面试。",
            "payload": {
                "candidateName": "王然",
                "targetPosition": "AI 应用实习生",
                "matchScore": 91,
                "matchLevel": "高匹配",
                "recommendation": "优先推荐",
            },
        }

    return {
        "intent": "recruitment_assistant",
        "summary": "我可以协助 HR 完成简历筛选、岗位匹配、面试安排和招聘数据分析。",
        "steps": ["识别用户问题", "判断招聘业务场景", "生成下一步建议"],
        "result": "你可以告诉我候选人姓名、目标岗位或想完成的招聘任务。",
        "payload": {},
    }
