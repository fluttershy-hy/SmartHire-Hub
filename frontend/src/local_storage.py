from __future__ import annotations

import json
from pathlib import Path
from typing import Any

try:
    from src.api_client import logger
except ModuleNotFoundError:
    from frontend.src.api_client import logger


def local_storage_error(file_name: str, error: str, exc: Exception) -> dict:
    logger.warning("Local storage operation failed for %s: %s", file_name, exc.__class__.__name__)
    return {
        "file_name": file_name,
        "error": error,
        "message": "本地文件暂时不可写，已保留页面演示数据。",
    }


def append_jsonl_records(metadata_path: Path, records: list[dict]) -> list[dict]:
    if not records:
        return []

    try:
        metadata_path.parent.mkdir(parents=True, exist_ok=True)
        with metadata_path.open("a", encoding="utf-8") as handle:
            for record in records:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    except (OSError, TypeError, ValueError) as exc:
        return [local_storage_error(metadata_path.name, "metadata_write_failed", exc)]
    return []


def load_json_list(path: Path, default: list[dict] | None = None) -> list[dict]:
    fallback = default or []
    if not path.exists():
        return list(fallback)

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return list(fallback)

    return data if isinstance(data, list) else list(fallback)


def write_json_file(path: Path, data: Any, error_type: str) -> dict:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except (OSError, TypeError, ValueError) as exc:
        return {
            "ok": False,
            **local_storage_error(path.name, error_type, exc),
        }
    return {"ok": True}
