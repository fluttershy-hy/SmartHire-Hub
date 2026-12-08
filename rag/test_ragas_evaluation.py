from __future__ import annotations

import unittest

from scripts.evaluate_ragas import (
    DEFAULT_DATASET,
    build_summary,
    collect_rag_results,
    load_dataset,
)


class RagasEvaluationHarnessTests(unittest.TestCase):
    def test_dataset_has_unique_complete_cases(self) -> None:
        dataset = load_dataset(DEFAULT_DATASET)

        self.assertGreaterEqual(len(dataset), 6)
        self.assertEqual(len(dataset), len({case["id"] for case in dataset}))
        self.assertTrue(all(case["expectedSources"] for case in dataset))

    def test_collector_preserves_ragas_fields_and_source_hit(self) -> None:
        dataset = [
            {
                "id": "example",
                "question": "问题",
                "reference": "参考答案",
                "expectedSources": ["policy"],
            }
        ]

        rows = collect_rag_results(
            dataset,
            lambda _: {
                "answer": "回答",
                "contexts": ["检索片段"],
                "sources": [{"file_name": "policy"}],
            },
        )

        self.assertEqual(rows[0]["response"], "回答")
        self.assertEqual(rows[0]["retrievedContexts"], ["检索片段"])
        self.assertTrue(rows[0]["sourceHit"])

    def test_summary_fails_when_a_metric_is_below_threshold(self) -> None:
        rows = [
            {
                "sourceHit": True,
                "scores": {"faithfulness": 0.4},
            }
        ]

        summary = build_summary(rows, ("faithfulness",))

        self.assertFalse(summary["passed"])
        self.assertFalse(summary["thresholdResults"]["faithfulness"])
        self.assertTrue(summary["thresholdResults"]["source_hit_rate"])


if __name__ == "__main__":
    unittest.main()
