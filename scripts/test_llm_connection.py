from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import requests


ROOT = Path(__file__).resolve().parents[1]


def load_dotenv() -> None:
    env_path = ROOT / ".env"
    if not env_path.exists():
        return

    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def main() -> int:
    load_dotenv()

    base_url = os.getenv("OPENAI_BASE_URL", "").rstrip("/")
    model = os.getenv("HR_AGENT_INTENT_MODEL") or os.getenv("OPENAI_MODEL", "")
    api_key = os.getenv("OPENAI_API_KEY", "")

    print(f"env_file={(ROOT / '.env').exists()}")
    print(f"llm_enabled={os.getenv('HR_AGENT_INTENT_LLM_ENABLED', '')}")
    print(f"base_url={base_url}")
    print(f"model={model}")
    max_tokens = int(os.getenv("HR_AGENT_INTENT_MAX_TOKENS", "120"))

    print(f"api_key_present={bool(api_key)}")
    print(f"max_tokens={max_tokens}")

    if not base_url or not model or not api_key:
        print("result=missing_config")
        return 2

    response = requests.post(
        f"{base_url}/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "temperature": 0,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": "只返回 JSON，不要返回 Markdown。"},
                {
                    "role": "user",
                    "content": '返回 {"intent":"unknown","confidence":0.5,"reason":"test"}',
                },
            ],
        },
        timeout=30,
    )

    print(f"status={response.status_code}")
    print(f"body={response.text[:800]}")
    if response.ok:
        data = response.json()
        content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        print(f"content={content}")
        try:
            json.loads(content)
        except json.JSONDecodeError:
            print("result=connected_but_non_json")
        else:
            print("result=ok")
        return 0

    print("result=http_error")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
