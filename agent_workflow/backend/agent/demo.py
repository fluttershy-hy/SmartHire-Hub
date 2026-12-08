from __future__ import annotations

import argparse
import warnings

warnings.simplefilter("ignore")

from .workflow import run_agent


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the minimal HR LangGraph workflow.")
    parser.add_argument("message", nargs="?", default="我还有几天年假？")
    parser.add_argument("--user-id", default="u001")
    parser.add_argument("--role", default="employee", choices=["employee", "hr", "admin"])
    args = parser.parse_args()

    result = run_agent(args.message, user_id=args.user_id, user_role=args.role)
    print("识别意图:", result.get("intent"))
    print("置信度:", f"{result.get('intent_confidence', 0):.2f}")
    print("识别原因:", result.get("intent_reason", "-"))
    print("缺失信息:", "、".join(result.get("missing_slots", [])) or "无")
    print("等待补充:", "是" if result.get("waiting_for_slots") else "否")
    print("调用工具:", result.get("tool_name", "无"))
    print("路由原因:", result.get("route_reason", "-"))
    print("最终回复:", result.get("final_answer"))


if __name__ == "__main__":
    main()
