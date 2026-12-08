from __future__ import annotations

import os


APP_TITLE = "智企云枢"
APP_SUBTITLE = "企业 HR Agent 平台"
APP_VERSION = "HR Agent Demo"

ROLE_OPTIONS = {
    "employee": "员工",
    "hr": "HR",
    "manager": "主管",
    "admin": "管理员",
}

ROLE_DESCRIPTIONS = {
    "employee": "查询企业制度、查看个人资料与招聘相关通知",
    "hr": "上传 JD/简历、查看候选人评分、管理面试安排",
    "manager": "查看候选人推荐、参与面试反馈和招聘决策",
    "admin": "管理岗位、用户权限和招聘统计看板",
}

DEMO_USERS = {
    "employee": {
        "id": 1,
        "backend_id": 1,
        "name": "张三",
        "department": "研发部",
        "employee_id": "1",
        "role": "employee",
    },
    "manager": {
        "id": 2,
        "backend_id": 2,
        "name": "王主管",
        "department": "研发部",
        "employee_id": "2",
        "role": "manager",
    },
    "hr": {
        "id": 3,
        "backend_id": 3,
        "name": "黄 HR",
        "department": "人力资源部",
        "employee_id": "3",
        "role": "hr",
    },
    "admin": {
        "id": 4,
        "backend_id": 4,
        "name": "系统管理员",
        "department": "平台运维组",
        "employee_id": "4",
        "role": "admin",
    },
}

BACKEND_BASE_URL = os.getenv("FRONTEND_BACKEND_BASE_URL") or os.getenv("BACKEND_BASE_URL", "http://localhost:8081")
AI_SERVICE_URL = os.getenv("FRONTEND_AI_SERVICE_URL") or os.getenv("AI_SERVICE_URL", "http://localhost:8000")
