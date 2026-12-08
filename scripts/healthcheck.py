from __future__ import annotations

import sys

import requests


def main() -> None:
    try:
        response = requests.get("http://127.0.0.1:8501", timeout=3)
        response.raise_for_status()
    except Exception as exc:
        print(f"healthcheck failed: {exc}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
