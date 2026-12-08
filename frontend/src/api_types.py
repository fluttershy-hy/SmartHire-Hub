from __future__ import annotations

from typing import Any, TypedDict


class BackendUserView(TypedDict, total=False):
    id: int | str
    backend_id: int | str | None
    username: str
    employee_id: str
    name: str
    department: str
    role: str


class BackendJobView(TypedDict, total=False):
    id: str
    backend_id: int
    job_name: str
    responsibilities: str
    required_skills: list[str]
    bonus_items: list[str]
    education_requirement: str
    experience_requirement: str
    headcount: int
    location: str
    salary_range: str
    status: str


class CandidateEvaluationRowView(TypedDict, total=False):
    候选人ID: int | str
    岗位ID: int | str
    候选人: str
    目标岗位: str
    综合评分: float | None
    匹配等级: str
    推荐结论: str
    技能分: Any
    项目分: Any
    实践分: Any
    教育分: Any
    推荐摘要: str
    当前状态: str


class CandidateEvaluationDetailView(TypedDict, total=False):
    candidateId: int | str
    candidateName: str
    phone: str
    email: str
    jobTitle: str
    finalScore: float | None
    matchLevel: str
    screeningStatus: str
    scoreItems: list[dict[str, Any]]
    recommendationSummary: str
    risks: list[str]
    jobRequiredSkills: list[str]
    jobPreferredSkills: list[str]
    skills: list[str]
    education: list[str]
    projects: list[str]
    internships: list[str]


class RecruitmentDashboardView(TypedDict):
    jobCount: int
    candidateCount: int
    recommendedCount: int
    pendingReviewCount: int
    notRecommendedCount: int
    interviewCount: int
    averageScore: float
    scoreDistribution: dict[str, int]


class LeaveView(TypedDict, total=False):
    id: int | str | None
    leaveId: int | str | None
    userId: int | str | None
    applicant: str
    leaveType: str
    startTime: Any
    endTime: Any
    dateRange: str
    days: Any
    reason: Any
    status: Any
    statusText: str
    createTime: Any


class PendingLeaveWorkflowView(LeaveView, total=False):
    workflowId: int | str | None
    businessType: str
    businessId: int | str | None
    state: Any
    stateText: str
    currentApproverId: int | str | None


class WorkflowStatusView(TypedDict, total=False):
    workflowId: int | str | None
    state: Any
    stateText: str
