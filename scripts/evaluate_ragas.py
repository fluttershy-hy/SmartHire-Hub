"""Evaluate the enterprise-policy RAG pipeline with Ragas 0.4 metrics."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from typing import Any, Callable


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = PROJECT_ROOT / "rag" / "evaluation_dataset.json"
DEFAULT_OUTPUT = PROJECT_ROOT / "docs" / "ragas_evaluation_results.json"
DEFAULT_APP_PYTHON = PROJECT_ROOT / ".venv" / "Scripts" / "python.exe"
METRIC_NAMES = (
    "faithfulness",
    "answer_relevancy",
    "context_precision",
    "context_recall",
)
DEFAULT_THRESHOLDS = {
    "faithfulness": 0.70,
    "answer_relevancy": 0.60,
    "context_precision": 0.60,
    "context_recall": 0.70,
    "source_hit_rate": 1.00,
}


def load_dataset(path: Path) -> list[dict[str, Any]]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list) or not rows:
        raise ValueError("Ragas 评测集必须是非空数组。")

    required = {"id", "question", "reference", "expectedSources"}
    seen_ids: set[str] = set()
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, dict) or not required.issubset(row):
            missing = required.difference(row if isinstance(row, dict) else {})
            raise ValueError(f"第 {index} 条评测数据缺少字段: {sorted(missing)}")
        if not all(str(row[key]).strip() for key in ("id", "question", "reference")):
            raise ValueError(f"第 {index} 条评测数据包含空文本字段。")
        if row["id"] in seen_ids:
            raise ValueError(f"评测数据 id 重复: {row['id']}")
        if not isinstance(row["expectedSources"], list) or not row["expectedSources"]:
            raise ValueError(f"第 {index} 条 expectedSources 必须是非空数组。")
        seen_ids.add(row["id"])
    return rows


def collect_rag_results(
    dataset: list[dict[str, Any]],
    answer_fn: Callable[[str], dict[str, Any]],
) -> list[dict[str, Any]]:
    collected: list[dict[str, Any]] = []
    for case in dataset:
        result = answer_fn(case["question"])
        retrieved_sources = sorted(
            {
                str(source.get("file_name", ""))
                for source in result.get("sources", [])
                if source.get("file_name")
            }
        )
        expected_sources = [str(item) for item in case["expectedSources"]]
        source_hit = all(item in retrieved_sources for item in expected_sources)
        collected.append(
            {
                **case,
                "response": str(result.get("answer", "")),
                "retrievedContexts": [str(item) for item in result.get("contexts", [])],
                "retrievedSources": retrieved_sources,
                "sourceHit": source_hit,
            }
        )
    return collected


def collect_with_application_python(
    dataset_path: Path, limit: int | None, answer_mode: str
) -> list[dict[str, Any]]:
    configured_python = os.getenv("RAGAS_APP_PYTHON", "").strip()
    app_python = Path(configured_python) if configured_python else DEFAULT_APP_PYTHON
    if not app_python.exists():
        raise RuntimeError(
            f"找不到应用 Python: {app_python}；请设置 RAGAS_APP_PYTHON。"
        )

    with tempfile.TemporaryDirectory(prefix="hr-ragas-") as temp_dir:
        collected_path = Path(temp_dir) / "collected.json"
        command = [
            str(app_python),
            str(Path(__file__).resolve()),
            "--collect-only",
            str(collected_path),
            "--dataset",
            str(dataset_path),
        ]
        if limit is not None:
            command.extend(["--limit", str(limit)])
        collection_env = os.environ.copy()
        if answer_mode == "fallback":
            # Keep the benchmark deterministic, avoid measuring a second judge
            # LLM, and rebuild retrieval from the current splitter instead of
            # reusing a potentially stale persistent vector index.
            collection_env["OPENAI_API_KEY"] = ""
            collection_env["DASHSCOPE_API_KEY"] = ""
        completed = subprocess.run(
            command,
            cwd=PROJECT_ROOT,
            env=collection_env,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        if completed.returncode != 0:
            detail = completed.stderr.strip() or completed.stdout.strip()
            raise RuntimeError(f"采集 RAG 输出失败: {detail}")
        return json.loads(collected_path.read_text(encoding="utf-8"))


def _load_environment() -> None:
    try:
        from dotenv import load_dotenv
    except ModuleNotFoundError:
        return
    load_dotenv(PROJECT_ROOT / ".env", override=False)


async def score_rows(
    rows: list[dict[str, Any]], selected_metrics: tuple[str, ...]
) -> list[dict[str, Any]]:
    try:
        from openai import AsyncOpenAI
        from ragas.embeddings import OpenAIEmbeddings
        from ragas.llms import llm_factory
        from ragas.metrics.collections import (
            AnswerRelevancy,
            ContextPrecision,
            ContextRecall,
            Faithfulness,
        )
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "缺少 Ragas 评测依赖，请先按 requirements-ragas.txt 创建隔离环境。"
        ) from exc

    _load_environment()
    explicit_key = os.getenv("RAGAS_API_KEY", "").strip()
    dashscope_key = os.getenv("DASHSCOPE_API_KEY", "").strip()
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    api_key = explicit_key or dashscope_key or openai_key
    if not api_key:
        raise RuntimeError("未配置 RAGAS_API_KEY、OPENAI_API_KEY 或 DASHSCOPE_API_KEY。")

    explicit_base = os.getenv("RAGAS_API_BASE", "").strip()
    if explicit_key:
        base_url = explicit_base or os.getenv("OPENAI_BASE_URL", "").strip()
    elif dashscope_key:
        base_url = explicit_base or os.getenv("DASHSCOPE_API_BASE", "").strip()
    else:
        base_url = explicit_base or os.getenv("OPENAI_BASE_URL", "").strip()
    base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
    model = (
        os.getenv("RAGAS_JUDGE_MODEL", "").strip()
        or ("qwen-plus" if dashscope_key and not explicit_key else "")
        or os.getenv("OPENAI_MODEL", "").strip()
        or "gpt-4o-mini"
    )
    timeout = float(os.getenv("RAGAS_TIMEOUT", "60"))
    max_retries = int(os.getenv("RAGAS_MAX_RETRIES", "1"))
    client = AsyncOpenAI(
        api_key=api_key,
        base_url=base_url,
        timeout=timeout,
        max_retries=max_retries,
    )
    judge = llm_factory(
        model=model,
        provider="openai",
        client=client,
        temperature=0,
        max_tokens=int(os.getenv("RAGAS_MAX_TOKENS", "4096")),
    )

    embedding_key = os.getenv("RAGAS_EMBEDDING_API_KEY", "").strip() or api_key
    embedding_base = (
        os.getenv("RAGAS_EMBEDDING_API_BASE", "").strip()
        or os.getenv("DASHSCOPE_API_BASE", "").strip()
        or base_url
    ).rstrip("/")
    embedding_client = AsyncOpenAI(
        api_key=embedding_key,
        base_url=embedding_base,
        timeout=timeout,
        max_retries=max_retries,
    )
    embeddings = OpenAIEmbeddings(
        client=embedding_client,
        model=os.getenv("RAGAS_EMBEDDING_MODEL", "text-embedding-v3"),
    )
    metrics = {
        "faithfulness": Faithfulness(llm=judge),
        "answer_relevancy": AnswerRelevancy(llm=judge, embeddings=embeddings),
        "context_precision": ContextPrecision(llm=judge),
        "context_recall": ContextRecall(llm=judge),
    }

    for row in rows:
        row["scores"] = {}
        row["scoreErrors"] = {}
        inputs = {
            "user_input": row["question"],
            "response": row["response"],
            "retrieved_contexts": row["retrievedContexts"],
            "reference": row["reference"],
        }
        for name in selected_metrics:
            metric = metrics[name]
            try:
                if name == "answer_relevancy":
                    score = await metric.ascore(
                        user_input=inputs["user_input"], response=inputs["response"]
                    )
                elif name == "faithfulness":
                    score = await metric.ascore(
                        user_input=inputs["user_input"],
                        response=inputs["response"],
                        retrieved_contexts=inputs["retrieved_contexts"],
                    )
                else:
                    score = await metric.ascore(
                        user_input=inputs["user_input"],
                        reference=inputs["reference"],
                        retrieved_contexts=inputs["retrieved_contexts"],
                    )
                row["scores"][name] = round(float(score.value), 4)
            except Exception as exc:  # Keep the rest of a costly evaluation useful.
                row["scores"][name] = None
                row["scoreErrors"][name] = f"{type(exc).__name__}: {exc}"
    return rows


def build_summary(rows: list[dict[str, Any]], metrics: tuple[str, ...]) -> dict[str, Any]:
    averages: dict[str, float | None] = {}
    for name in metrics:
        values = [row["scores"].get(name) for row in rows]
        numeric_values = [float(value) for value in values if value is not None]
        averages[name] = round(mean(numeric_values), 4) if numeric_values else None
    averages["source_hit_rate"] = round(
        sum(bool(row["sourceHit"]) for row in rows) / len(rows), 4
    )

    thresholds = {name: DEFAULT_THRESHOLDS[name] for name in (*metrics, "source_hit_rate")}
    threshold_results = {
        name: averages[name] is not None and averages[name] >= threshold
        for name, threshold in thresholds.items()
    }
    return {
        "caseCount": len(rows),
        "averages": averages,
        "thresholds": thresholds,
        "thresholdResults": threshold_results,
        "passed": all(threshold_results.values()),
    }


def print_report(report: dict[str, Any]) -> None:
    print("Ragas 评测结果")
    print(f"用例数: {report['summary']['caseCount']}")
    for name, value in report["summary"]["averages"].items():
        threshold = report["summary"]["thresholds"].get(name)
        status = "PASS" if report["summary"]["thresholdResults"].get(name) else "FAIL"
        print(f"- {name}: {value} (阈值 {threshold}) [{status}]")
    for row in report["cases"]:
        print(f"- {row['id']}: sourceHit={row['sourceHit']} scores={row['scores']}")
        if row["scoreErrors"]:
            print(f"  errors={row['scoreErrors']}")


async def evaluate(args: argparse.Namespace) -> int:
    rows = collect_with_application_python(args.dataset, args.limit, args.answer_mode)
    rows = await score_rows(rows, args.metrics)
    report = {
        "schemaVersion": 1,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "dataset": str(args.dataset.resolve().relative_to(PROJECT_ROOT)),
        "answerMode": args.answer_mode,
        "metrics": list(args.metrics),
        "summary": build_summary(rows, args.metrics),
        "cases": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print_report(report)
    print(f"完整结果: {args.output}")
    return 1 if args.fail_on_threshold and not report["summary"]["passed"] else 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="使用 Ragas 评测企业制度 RAG。")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--limit", type=int, help="只运行前 N 条，用于快速验证。")
    parser.add_argument(
        "--metrics",
        nargs="+",
        choices=METRIC_NAMES,
        default=list(METRIC_NAMES),
    )
    parser.add_argument("--fail-on-threshold", action="store_true")
    parser.add_argument(
        "--answer-mode",
        choices=("fallback", "live"),
        default="fallback",
        help="fallback 评测确定性抽取回答；live 同时启用被测链路的生成模型。",
    )
    parser.add_argument("--collect-only", type=Path, help=argparse.SUPPRESS)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    args.metrics = tuple(args.metrics)
    if args.limit is not None and args.limit <= 0:
        raise ValueError("--limit 必须是正整数。")
    if args.collect_only:
        sys.path.insert(0, str(PROJECT_ROOT))
        from rag.retriever import answer_policy_question

        dataset = load_dataset(args.dataset)
        if args.limit is not None:
            dataset = dataset[: args.limit]
        rows = collect_rag_results(dataset, answer_policy_question)
        args.collect_only.write_text(
            json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return 0
    return asyncio.run(evaluate(args))


if __name__ == "__main__":
    raise SystemExit(main())
