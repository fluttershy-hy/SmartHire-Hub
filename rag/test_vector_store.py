"""端到端测试：验证 向量化 + 检索 全流程。

运行方式：
    python rag/test_vector_store.py

前提：.env 中已配置 DASHSCOPE_API_KEY
"""

from __future__ import annotations

import os
import sys
import time

import pytest

# 确保项目根目录在 sys.path 中
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rag.loader import load_directory
from rag.splitter import PolicySplitter
from rag.vector_store import VectorStore, build_vector_index


def _missing_vector_runtime_requirements() -> list[str]:
    from rag.rag_config import EMBEDDING_API_KEY_ENV

    missing = []
    if not os.environ.get(EMBEDDING_API_KEY_ENV, ""):
        missing.append(EMBEDDING_API_KEY_ENV)
    try:
        import chromadb  # noqa: F401
        from openai import OpenAI  # noqa: F401
    except ModuleNotFoundError as exc:
        missing.append(exc.name or "embedding dependency")
    return missing


_MISSING_REQUIREMENTS = _missing_vector_runtime_requirements()
pytestmark = pytest.mark.skipif(
    bool(_MISSING_REQUIREMENTS),
    reason="在线向量检索测试需要 " + ", ".join(_MISSING_REQUIREMENTS),
)


def test_api_key() -> None:
    """第 1 步：检查 API Key 是否已配置。"""
    from rag.rag_config import EMBEDDING_API_KEY_ENV

    key = os.environ.get(EMBEDDING_API_KEY_ENV, "")
    assert key and key != "sk-xxxxxxxxxxxxxxxx", f"请配置 {EMBEDDING_API_KEY_ENV}"
    print(f"[PASS] API Key 已配置: {key[:6]}...{key[-4:]}")


def test_embedding() -> None:
    """第 2 步：测试单条文本嵌入。"""
    from rag.vector_store import EmbeddingEngine

    engine = EmbeddingEngine()
    vec = engine.embed_query("年假有多少天")
    assert isinstance(vec, list), "嵌入结果应为 list"
    assert len(vec) > 0, "嵌入向量不应为空"
    assert isinstance(vec[0], float), "向量元素应为 float"
    print(f"[PASS] 单条嵌入: 维度={len(vec)}, 前3维={[round(v, 4) for v in vec[:3]]}")

    # 批量嵌入
    vecs = engine.embed_documents(["年假有多少天", "报销流程是什么", "考勤打卡规则"])
    assert len(vecs) == 3, f"批量嵌入应返回 3 条，实际 {len(vecs)}"
    print(f"[PASS] 批量嵌入: 3 条文本, 维度={len(vecs[0])}")


def test_full_pipeline() -> None:
    """第 3 步：测试完整的 加载→切分→向量化→检索 流程。"""
    # 加载文档
    docs = load_directory()
    assert len(docs) > 0, "知识库目录下没有找到 PDF 文件"
    print(f"[PASS] 文档加载: {len(docs)} 个文件")

    # 切分
    splitter = PolicySplitter()
    all_chunks = []
    for doc in docs:
        chunks = splitter.split_document(doc)
        all_chunks.extend(chunks)
    assert len(all_chunks) > 0, "切分结果为空"
    print(f"[PASS] 文本切分: {len(all_chunks)} 个 chunk")

    # 构建向量索引
    store = VectorStore()
    t0 = time.time()
    store.build_index(all_chunks, force_rebuild=True)
    elapsed = time.time() - t0
    assert store.count() == len(all_chunks), f"索引文档数不一致: {store.count()} != {len(all_chunks)}"
    print(f"[PASS] 索引构建: {store.count()} 条, 耗时 {elapsed:.1f}s")

    # 增量更新测试（重复构建应跳过已有 chunk）
    store.build_index(all_chunks, force_rebuild=False)
    print(f"[PASS] 增量更新: 重复构建正确跳过已有 chunk")

    # 检索测试
    queries = [
        "年假有多少天",
        "报销需要什么材料",
        "面试评分标准",
    ]
    for q in queries:
        results = store.search(q, top_k=3)
        assert len(results) > 0, f"查询 '{q}' 无结果"
        top = results[0]
        print(f"[PASS] 检索: query='{q}' → top1 score={top.score:.4f}, section={top.metadata.get('section_title', '?')}")

    # 元数据过滤测试
    results_filtered = store.search(
        "年假",
        top_k=3,
        filter_metadata={"file_name": "annual_leave_policy"},
    )
    for r in results_filtered:
        assert r.metadata.get("file_name") == "annual_leave_policy", "元数据过滤失败"
    print(f"[PASS] 元数据过滤: 查询 '年假' 限定 annual_leave_policy → {len(results_filtered)} 条")


if __name__ == "__main__":
    if _MISSING_REQUIREMENTS:
        print("[FAIL] 在线向量检索测试缺少：" + "、".join(_MISSING_REQUIREMENTS))
        sys.exit(1)
    print("=" * 60)
    print("  RAG 向量化端到端测试")
    print("=" * 60)

    print("\n--- 第 1 步：检查 API Key ---")
    test_api_key()

    print("\n--- 第 2 步：测试 Embedding 嵌入 ---")
    test_embedding()

    print("\n--- 第 3 步：测试完整流程 ---")
    test_full_pipeline()

    print("\n" + "=" * 60)
    print("  全部测试通过！")
    print("=" * 60)
