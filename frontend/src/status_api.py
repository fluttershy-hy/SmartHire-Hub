from __future__ import annotations

from typing import Any, Callable
from urllib.parse import urlsplit, urlunsplit

try:
    from src.config import AI_SERVICE_URL, BACKEND_BASE_URL
except ModuleNotFoundError:
    from frontend.src.config import AI_SERVICE_URL, BACKEND_BASE_URL
try:
    from src.api_client import logger, requests
except ModuleNotFoundError:
    from frontend.src.api_client import logger, requests


HEALTH_TIMEOUT_SECONDS = 2.0


def _safe_service_url(base_url: str) -> str:
    """Return a display-safe service URL without credentials, query, or fragment."""
    parsed = urlsplit(base_url)
    if not parsed.scheme or not parsed.netloc:
        return base_url.split("?", 1)[0].split("#", 1)[0]
    hostname = parsed.hostname or ""
    port = f":{parsed.port}" if parsed.port else ""
    return urlunsplit((parsed.scheme, f"{hostname}{port}", parsed.path.rstrip("/"), "", ""))


def _normalize_status_text(value: Any) -> str:
    return str(value or "").strip().upper()


def _validate_backend_health(body: Any) -> tuple[bool, str]:
    if not isinstance(body, dict):
        return False, "后端健康接口返回结构异常。"

    code = body.get("code", 200)
    if code not in (0, 200):
        return False, "后端健康接口返回失败状态。"

    data = body.get("data")
    if not isinstance(data, dict):
        return False, "后端健康接口返回结构异常。"

    if _normalize_status_text(data.get("status")) in {"UP", "OK", "HEALTHY"}:
        return True, "后端健康接口返回正常。"
    return False, "后端健康接口返回状态异常。"


def _validate_agent_health(body: Any) -> tuple[bool, str]:
    if not isinstance(body, dict):
        return False, "Agent 健康接口返回结构异常。"

    if _normalize_status_text(body.get("status")) in {"OK", "UP", "HEALTHY"}:
        return True, "Agent 健康接口返回正常。"
    return False, "Agent 健康接口返回状态异常。"


def _health_row(
    *,
    service: str,
    base_url: str,
    path: str,
    validate: Callable[[Any], tuple[bool, str]],
) -> dict:
    display_url = _safe_service_url(base_url)
    url = f"{base_url.rstrip('/')}{path}"
    try:
        response = requests.request("GET", url, timeout=HEALTH_TIMEOUT_SECONDS)
        response.raise_for_status()
    except requests.exceptions.Timeout:
        logger.info("Health check timed out for %s", service)
        return {
            "service": service,
            "url": display_url,
            "status": "超时",
            "summary": "健康检查请求超时。",
            "next_step": "确认服务负载或稍后刷新重试。",
        }
    except requests.exceptions.ConnectionError:
        logger.info("Health check connection failed for %s", service)
        return {
            "service": service,
            "url": display_url,
            "status": "不可用",
            "summary": "服务端口当前不可连接。",
            "next_step": "确认服务进程、端口和本机网络。",
        }
    except requests.exceptions.HTTPError as exc:
        status_code = exc.response.status_code if exc.response is not None else None
        logger.info("Health check returned HTTP error for %s: %s", service, status_code)
        suffix = f"HTTP {status_code}" if status_code else "非成功 HTTP 状态"
        return {
            "service": service,
            "url": display_url,
            "status": "返回异常",
            "summary": f"健康接口返回{suffix}。",
            "next_step": "联系对应服务负责人检查健康接口。",
        }
    except requests.exceptions.RequestException:
        logger.info("Health check request failed for %s", service)
        return {
            "service": service,
            "url": display_url,
            "status": "不可用",
            "summary": "健康检查请求未完成。",
            "next_step": "确认服务是否已启动并可访问。",
        }

    try:
        body = response.json()
    except ValueError:
        logger.info("Health check returned invalid JSON for %s", service)
        return {
            "service": service,
            "url": display_url,
            "status": "返回异常",
            "summary": "健康接口返回格式异常。",
            "next_step": "联系对应服务负责人修正健康接口响应。",
        }

    ok, summary = validate(body)
    if ok:
        return {
            "service": service,
            "url": display_url,
            "status": "正常",
            "summary": summary,
            "next_step": "无需处理。",
        }
    return {
        "service": service,
        "url": display_url,
        "status": "返回异常",
        "summary": summary,
        "next_step": "联系对应服务负责人检查返回结构。",
    }


def backend_health() -> dict:
    row = _health_row(
        service="Spring Boot 后端",
        base_url=BACKEND_BASE_URL,
        path="/api/system/health",
        validate=_validate_backend_health,
    )
    if row["status"] == "正常":
        return {"ok": True, "title": "Spring Boot 后端"}
    return {"ok": False, "error": row["summary"]}


def get_integration_status() -> list[dict]:
    return [
        _health_row(
            service="Spring Boot 后端",
            base_url=BACKEND_BASE_URL,
            path="/api/system/health",
            validate=_validate_backend_health,
        ),
        _health_row(
            service="AI Agent 工作流",
            base_url=AI_SERVICE_URL,
            path="/health",
            validate=_validate_agent_health,
        ),
    ]
