from __future__ import annotations

import unittest

from rag.retriever import (
    _deduplicate_sections,
    _is_chinese_response,
    _query_evidence_boost,
    answer_policy_question,
    get_policy_retriever,
)
from rag.splitter import Chunk, PolicySplitter
from rag.vector_store import InMemoryVectorStore, SearchResult, tokenize


class InMemoryVectorStoreTests(unittest.TestCase):
    def test_response_language_guard_rejects_english_answers(self) -> None:
        self.assertTrue(_is_chinese_response("请根据公司制度提交请假申请。"))
        self.assertFalse(_is_chinese_response("Please submit the leave request according to company policy."))

    def test_tokenize_supports_chinese_and_english(self) -> None:
        tokens = tokenize("年假申请 Python_RAG")

        self.assertIn("年假", tokens)
        self.assertIn("申请", tokens)
        self.assertIn("python_rag", tokens)

    def test_search_ranks_relevant_chunk_first(self) -> None:
        store = InMemoryVectorStore()
        store.add_texts(
            [
                Chunk("员工申请年假应提前提交请假审批。", {"file_name": "annual_leave_policy"}),
                Chunk("候选人面试评分包括专业能力和沟通能力。", {"file_name": "resume_interview_score"}),
            ]
        )

        results = store.search("年假怎么申请？", top_k=2)

        self.assertTrue(results)
        self.assertEqual(results[0].metadata["file_name"], "annual_leave_policy")

    def test_splitter_keeps_numbered_clause_text_searchable(self) -> None:
        chunks = PolicySplitter(min_chunk_size=1).split(
            "第四章 各类假期规定\n一、病假\n1、因病不能上班须请病假。\n二、事假\n1、因私事不能出勤须请事假。"
        )

        combined = "\n".join(chunk.text for chunk in chunks)
        self.assertIn("一、病假", combined)
        self.assertIn("1、因病不能上班须请病假。", combined)
        self.assertIn("二、事假", combined)
        self.assertIn("1、因私事不能出勤须请事假。", combined)

    def test_generic_evidence_boost_prefers_question_focus(self) -> None:
        proof = SearchResult(
            text="病假必须提供三级甲等医院病假证明。",
            metadata={"file_name": "attendance", "section_title": "病假证明"},
            score=1.0,
        )
        process = SearchResult(
            text="病假申请需要提交审批。",
            metadata={"file_name": "attendance", "section_title": "请假审批"},
            score=1.0,
        )

        self.assertGreater(
            _query_evidence_boost("病假需要提交什么证明？", proof),
            _query_evidence_boost("病假需要提交什么证明？", process),
        )

    def test_section_deduplication_keeps_highest_ranked_chunk(self) -> None:
        results = [
            SearchResult("第一条", 3.0, {"file_name": "policy", "section_title": "审批"}),
            SearchResult("重复条款", 2.0, {"file_name": "policy", "section_title": "审批"}),
            SearchResult("另一章节", 1.0, {"file_name": "policy", "section_title": "待遇"}),
        ]

        selected = _deduplicate_sections(results)

        self.assertEqual([item.text for item in selected], ["第一条", "另一章节"])


class PolicyRetrieverIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        get_policy_retriever.cache_clear()

    def test_policy_queries_return_expected_sources(self) -> None:
        cases = [
            ("公司年假怎么申请？", "annual_leave_policy"),
            ("病假需要什么证明？", "attendance_process"),
            ("工资和个税如何计算？", "salary_calc_rule"),
            ("候选人面试评分标准是什么？", "resume_interview_score"),
        ]

        for question, expected_source in cases:
            with self.subTest(question=question):
                result = answer_policy_question(question)
                source_names = {source["file_name"] for source in result["sources"]}
                self.assertIn(expected_source, source_names)
                self.assertEqual(result["sources"][0]["file_name"], expected_source)
                self.assertTrue(result["contexts"])
                self.assertTrue(result["answer"].startswith("根据知识库检索结果："))

    def test_leave_type_question_returns_categories_instead_of_unrelated_sentences(self) -> None:
        result = answer_policy_question("公司请假有哪些类型？")

        self.assertIn("公司请假类型包括", result["answer"])
        for category in ("年假", "病假", "事假", "婚假", "丧假", "生育假", "调休"):
            self.assertIn(category, result["answer"])
        self.assertNotIn("批准人", result["answer"])
        self.assertEqual(len(result["contexts"]), 1)
        self.assertTrue(any("各类假期规定" in context for context in result["contexts"]))
        self.assertEqual(
            {source["file_name"] for source in result["sources"]},
            {"attendance_process", "annual_leave_policy"},
        )

    def test_salary_component_list_uses_complete_summary_evidence(self) -> None:
        result = answer_policy_question("工资由哪些部分组成？")

        self.assertEqual(len(result["contexts"]), 1)
        self.assertIn("薪资主要由", result["contexts"][0])
        self.assertIn("个人扣款", result["contexts"][0])

    def test_candidate_dimension_list_uses_scoring_table(self) -> None:
        result = answer_policy_question("候选人面试评分包括哪些维度？")

        self.assertEqual(len(result["contexts"]), 1)
        self.assertIn("评分维度", result["contexts"][0])
        self.assertIn("技能匹配度", result["contexts"][0])
        self.assertIn("关键词覆盖", result["contexts"][0])

    def test_sick_leave_proof_ranks_direct_evidence_first(self) -> None:
        result = answer_policy_question("病假需要提交什么证明？")

        self.assertTrue(result["contexts"])
        self.assertIn("证明", result["contexts"][0])
        self.assertIn("三级甲等", result["contexts"][0])

    def test_missing_policy_does_not_return_an_unrelated_process(self) -> None:
        result = answer_policy_question("报销需要走什么审批流程？")

        self.assertEqual(result["sources"], [])
        self.assertEqual(result["contexts"], [])
        self.assertIn("暂未检索到", result["answer"])


if __name__ == "__main__":
    unittest.main()
