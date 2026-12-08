from __future__ import annotations

try:
    from src.api_client import ApiResult, BackendAPIError, _api_error, _backend_request, _friendly_error, _request, _sanitize_sensitive, _unwrap_result, logger, requests
except ModuleNotFoundError:
    from frontend.src.api_client import ApiResult, BackendAPIError, _api_error, _backend_request, _friendly_error, _request, _sanitize_sensitive, _unwrap_result, logger, requests



def get_recruitment_dashboard(token: str = "") -> ApiResult:
    if not token:
        return _api_error(
            "请先使用真实账号登录后再查看招聘统计。",
            error_type="missing_authentication",
            data=None,
        )

    result = _request("GET", "/api/dashboard/recruitment", token=token)
    if not result.ok:
        status_code = result.get("status_code")
        if status_code == 401:
            message = "登录状态已失效，请重新登录后查看招聘统计。"
        elif status_code == 403:
            message = "当前账号无权查看招聘统计。"
        else:
            message = "招聘统计加载失败，请稍后刷新重试。"
        return _api_error(
            message,
            error_type=result.get("error_type", "backend_error"),
            data=None,
            status_code=status_code,
        )

    data = result.get("data")
    count_fields = (
        "jobCount",
        "candidateCount",
        "recommendedCount",
        "pendingReviewCount",
        "notRecommendedCount",
        "interviewCount",
    )
    score_distribution = data.get("scoreDistribution") if isinstance(data, dict) else None
    if (
        not isinstance(data, dict)
        or any(field not in data for field in count_fields)
        or "averageScore" not in data
        or not isinstance(score_distribution, dict)
        or any(level not in score_distribution for level in ("high", "middle", "low"))
    ):
        return _api_error(
            "后端招聘统计格式异常，当前无法展示看板。",
            error_type="invalid_payload",
            data=None,
        )

    try:
        normalized = {
            **{field: int(data[field]) for field in count_fields},
            "averageScore": round(float(data["averageScore"]), 1),
            "scoreDistribution": {
                level: int(score_distribution[level])
                for level in ("high", "middle", "low")
            },
        }
    except (TypeError, ValueError):
        return _api_error(
            "后端招聘统计格式异常，当前无法展示看板。",
            error_type="invalid_payload",
            data=None,
        )

    numeric_values = [normalized[field] for field in count_fields]
    numeric_values.extend(normalized["scoreDistribution"].values())
    if any(value < 0 for value in numeric_values) or normalized["averageScore"] < 0:
        return _api_error(
            "后端招聘统计格式异常，当前无法展示看板。",
            error_type="invalid_payload",
            data=None,
        )

    return ApiResult(
        {
            "ok": True,
            "message": result.get("message", "操作成功"),
            "data": normalized,
            "dataSource": "backend",
            "error_type": "",
        }
    )
