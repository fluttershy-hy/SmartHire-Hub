from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Callable


PROJECT_ROOT = Path(__file__).resolve().parents[2]
_AGENT_WORKFLOW_ROOT = PROJECT_ROOT / "agent_workflow"


def _load_tool(name: str) -> Callable[..., dict[str, Any]] | None:
    if _AGENT_WORKFLOW_ROOT.exists() and str(_AGENT_WORKFLOW_ROOT) not in sys.path:
        sys.path.insert(0, str(_AGENT_WORKFLOW_ROOT))
    try:
        from backend.agent import tools
    except Exception:
        return None
    tool = getattr(tools, name, None)
    return tool if callable(tool) else None


def score_resume_for_questions(candidate_text: str, job_payload: dict[str, Any]) -> dict[str, Any] | None:
    parse_resume_tool = _load_tool("parse_resume_tool")
    score_resume_tool = _load_tool("score_resume_tool")
    if parse_resume_tool is None or score_resume_tool is None:
        return None
    try:
        resume = parse_resume_tool(candidate_text)
        return score_resume_tool(job_payload, resume)
    except Exception:
        return None


def analyze_resume_match(scoring_text: str) -> dict[str, Any] | None:
    resume_match_tool = _load_tool("resume_match_tool")
    if resume_match_tool is None:
        return None
    try:
        return resume_match_tool(scoring_text)
    except Exception:
        return None
