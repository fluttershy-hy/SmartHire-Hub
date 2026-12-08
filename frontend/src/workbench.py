from __future__ import annotations

from collections import Counter
from typing import Any, Sequence


TALENT_POOL_SORT_OPTIONS = (
    "评分从高到低",
    "评分从低到高",
    "候选人姓名",
)


def candidate_search_blob(candidate: dict[str, Any]) -> str:
    return " ".join(
        str(candidate.get(field, ""))
        for field in ["name", "position", "school", "source", "recommendation", "skills", "status", "reason", "risk"]
    ).lower()


def filter_candidates(
    candidates: Sequence[dict[str, Any]],
    query: str = "",
    position: str = "全部岗位",
    status: str = "全部状态",
) -> list[dict[str, Any]]:
    normalized_query = query.strip().lower()
    rows = sorted(candidates, key=lambda item: item.get("score", 0), reverse=True)

    if normalized_query:
        rows = [candidate for candidate in rows if normalized_query in candidate_search_blob(candidate)]
    if position != "全部岗位":
        rows = [candidate for candidate in rows if candidate.get("position") == position]
    if status != "全部状态":
        rows = [candidate for candidate in rows if candidate.get("status") == status]

    return rows


def talent_pool_search_blob(candidate: dict[str, Any]) -> str:
    return " ".join(
        str(candidate.get(field, ""))
        for field in ["候选人", "目标岗位", "推荐摘要", "匹配等级", "推荐结论"]
    ).casefold()


def talent_pool_candidate_labels(candidates: Sequence[dict[str, Any]]) -> list[str]:
    names = [str(candidate.get("候选人") or "未命名候选人").strip() for candidate in candidates]
    name_counts = Counter(name.casefold() for name in names)

    labels: list[str] = []
    for candidate, name in zip(candidates, names):
        if name_counts[name.casefold()] == 1:
            labels.append(name)
            continue

        candidate_id = str(candidate.get("候选人ID", "")).strip() or "-"
        labels.append(f"{name}（ID {candidate_id}）")
    return labels


def duplicate_candidate_name_keys(candidates: Sequence[dict[str, Any]]) -> set[str]:
    names = [
        str(candidate.get("候选人") or "").strip().casefold()
        for candidate in candidates
    ]
    name_counts = Counter(name for name in names if name)
    return {name for name, count in name_counts.items() if count > 1}


def filter_talent_pool_candidates(
    candidates: Sequence[dict[str, Any]],
    *,
    query: str = "",
    position: str = "全部岗位",
    score_range: tuple[float, float] = (0, 100),
    match_level: str = "全部等级",
    recommendation: str = "全部结论",
    sort_by: str = TALENT_POOL_SORT_OPTIONS[0],
) -> list[dict[str, Any]]:
    normalized_query = query.strip().casefold()
    minimum_score, maximum_score = sorted((float(score_range[0]), float(score_range[1])))
    rows: list[dict[str, Any]] = []

    for candidate in candidates:
        if normalized_query and normalized_query not in talent_pool_search_blob(candidate):
            continue
        if position != "全部岗位" and candidate.get("目标岗位") != position:
            continue
        if match_level != "全部等级" and candidate.get("匹配等级") != match_level:
            continue
        if recommendation != "全部结论" and candidate.get("推荐结论") != recommendation:
            continue

        score = _talent_pool_score(candidate)
        if score is None:
            if (minimum_score, maximum_score) != (0.0, 100.0):
                continue
        elif not minimum_score <= score <= maximum_score:
            continue
        rows.append(candidate)

    if sort_by == "评分从低到高":
        return sorted(
            rows,
            key=lambda item: (
                _talent_pool_score(item) is None,
                _talent_pool_score(item) if _talent_pool_score(item) is not None else float("inf"),
                str(item.get("候选人", "")).casefold(),
            ),
        )
    if sort_by == "候选人姓名":
        return sorted(
            rows,
            key=lambda item: (
                str(item.get("候选人", "")).casefold(),
                _talent_pool_score(item) is None,
                -(_talent_pool_score(item) or 0),
            ),
        )
    return sorted(
        rows,
        key=lambda item: (
            _talent_pool_score(item) is None,
            -(_talent_pool_score(item) or 0),
            str(item.get("候选人", "")).casefold(),
        ),
    )


def _talent_pool_score(candidate: dict[str, Any]) -> float | None:
    value = candidate.get("综合评分")
    if value in (None, "", "-"):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
