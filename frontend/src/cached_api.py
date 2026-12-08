from __future__ import annotations

import hashlib
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from datetime import datetime

import streamlit as st

from src.api_client import ApiResult
from src import candidate_api, dashboard_api, interview_api, jobs_api, status_api


MAX_CONCURRENT_TALENT_POOL_REQUESTS = 4


def token_scope(token: str) -> str:
    if not token:
        return "anonymous"
    return hashlib.sha256(token.encode("utf-8")).hexdigest()[:16]


@st.cache_data(ttl=15, show_spinner=False)
def cached_backend_health(refresh_nonce: int) -> dict:
    return status_api.backend_health()


@st.cache_data(ttl=30, show_spinner=False)
def cached_recruitment_dashboard(token_scope_value: str, refresh_nonce: int, _token: str) -> ApiResult:
    return dashboard_api.get_recruitment_dashboard(_token)


@st.cache_data(ttl=45, show_spinner=False)
def cached_backend_jobs(token_scope_value: str, refresh_nonce: int, _token: str) -> ApiResult:
    return jobs_api.list_backend_jobs(_token)


@st.cache_data(ttl=30, show_spinner=False)
def cached_candidate_evaluations(
    job_id: int | str,
    token_scope_value: str,
    refresh_nonce: int,
    _token: str,
) -> ApiResult:
    return candidate_api.list_candidate_evaluations(job_id, token=_token)


@st.cache_data(ttl=30, show_spinner=False)
def cached_talent_pool_candidates(
    job_ids: tuple[int | str, ...],
    token_scope_value: str,
    refresh_nonce: int,
    _token: str,
) -> ApiResult:
    if not job_ids:
        return ApiResult(
            {
                "ok": True,
                "message": "人才储备池加载成功",
                "data": [],
                "dataSource": "backend",
                "loadedJobCount": 0,
                "requestedJobCount": 0,
                "partialFailures": [],
            }
        )

    queued_jobs = iter(enumerate(job_ids))
    worker_count = min(len(job_ids), MAX_CONCURRENT_TALENT_POOL_REQUESTS)
    in_flight: dict[Future, tuple[int, int | str]] = {}
    job_results: dict[int, tuple[int | str, ApiResult]] = {}
    terminal_result: ApiResult | None = None

    def submit_next(executor: ThreadPoolExecutor) -> bool:
        try:
            index, job_id = next(queued_jobs)
        except StopIteration:
            return False
        future = executor.submit(candidate_api.list_candidate_evaluations, job_id, token=_token)
        in_flight[future] = (index, job_id)
        return True

    with ThreadPoolExecutor(
        max_workers=worker_count,
        thread_name_prefix="talent-pool",
    ) as executor:
        for _ in range(worker_count):
            submit_next(executor)

        while in_flight:
            completed_futures, _ = wait(tuple(in_flight), return_when=FIRST_COMPLETED)
            for future in completed_futures:
                index, job_id = in_flight.pop(future)
                result = future.result()
                job_results[index] = (job_id, result)
                if result.get("error_type") == "authentication_error" or result.get("status_code") in {
                    401,
                    403,
                }:
                    terminal_result = result

            if terminal_result is not None:
                for future in in_flight:
                    future.cancel()
                break

            for _ in completed_futures:
                submit_next(executor)

    if terminal_result is not None:
        return terminal_result

    rows: list[dict] = []
    seen_candidate_ids: set[str] = set()
    partial_failures: list[dict] = []

    for index in range(len(job_ids)):
        job_id, result = job_results[index]
        if not result.ok:
            partial_failures.append(
                {
                    "jobId": job_id,
                    "message": result.get("message") or "候选人数据加载失败",
                    "statusCode": result.get("status_code"),
                }
            )
            continue

        for row in result.get("data") or []:
            candidate_id = str(row.get("候选人ID", "")).strip()
            if not candidate_id or candidate_id in seen_candidate_ids:
                continue
            seen_candidate_ids.add(candidate_id)
            rows.append(row)

    loaded_job_count = len(job_ids) - len(partial_failures)
    if not loaded_job_count:
        first_failure = partial_failures[0]
        message = (
            first_failure["message"]
            if len(partial_failures) == 1
            else f"{len(partial_failures)} 个岗位的候选人数据均加载失败，请刷新重试。"
        )
        return ApiResult(
            {
                "ok": False,
                "message": message,
                "data": None,
                "dataSource": "backend",
                "error_type": "backend_error",
                "partialFailures": partial_failures,
            }
        )

    return ApiResult(
        {
            "ok": True,
            "message": "人才储备池部分加载成功" if partial_failures else "人才储备池加载成功",
            "data": rows,
            "dataSource": "backend",
            "loadedJobCount": loaded_job_count,
            "requestedJobCount": len(job_ids),
            "partialFailures": partial_failures,
        }
    )


@st.cache_data(ttl=45, show_spinner=False)
def cached_candidate_evaluation_detail(
    candidate_id: int | str,
    token_scope_value: str,
    refresh_nonce: int,
    _token: str,
) -> ApiResult:
    return candidate_api.get_candidate_evaluation_detail(candidate_id, token=_token)


@st.cache_data(ttl=20, show_spinner=False)
def cached_interview_schedules(
    job_id: int | str,
    token_scope_value: str,
    refresh_nonce: int,
    _token: str,
) -> ApiResult:
    return interview_api.list_interview_schedules(job_id, token=_token)


@st.cache_data(ttl=30, show_spinner=False)
def cached_interviewers(token_scope_value: str, refresh_nonce: int, _token: str) -> ApiResult:
    return interview_api.list_interviewers(token=_token)


@st.cache_data(ttl=30, show_spinner=False)
def cached_interview_rooms(token_scope_value: str, refresh_nonce: int, _token: str) -> ApiResult:
    return interview_api.list_interview_rooms(token=_token)


@st.cache_data(ttl=30, show_spinner=False)
def cached_integration_status(refresh_nonce: int) -> dict[str, object]:
    return {
        "rows": status_api.get_integration_status(),
        "checked_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
