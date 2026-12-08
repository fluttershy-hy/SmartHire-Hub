"""Offline quality-gate tests for the RAG core modules."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from rag.exceptions import DocumentLoadError, UnsupportedFormatError
from rag.loader import load_directory, load_file
from rag.retriever import (
    MAX_QUESTION_LENGTH,
    _compose_answer_with_llm,
    answer_policy_question,
    get_policy_retriever,
)
from rag.splitter import Chunk, PolicySplitter
from rag.vector_store import EmbeddingEngine, SearchResult, VectorStore


@pytest.fixture(autouse=True)
def disable_external_models(monkeypatch: pytest.MonkeyPatch):
    """Keep every quality-gate test deterministic and free of paid API calls."""
    monkeypatch.setenv("DASHSCOPE_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    get_policy_retriever.cache_clear()
    yield
    get_policy_retriever.cache_clear()


def test_empty_question_is_rejected_without_retrieval() -> None:
    """Boundary 1: empty or whitespace-only input must be rejected safely."""
    for question in ("", "   \n"):
        result = answer_policy_question(question)
        assert result["sources"] == []
        assert result["contexts"] == []
        assert "不能为空" in result["answer"]


def test_oversized_question_is_rejected_without_retrieval() -> None:
    """Boundary 2: oversized input must not consume embedding or LLM resources."""
    result = answer_policy_question("年" * (MAX_QUESTION_LENGTH + 1))
    assert result["sources"] == []
    assert result["contexts"] == []
    assert "过长" in result["answer"]


def test_unsupported_list_question_does_not_quote_unrelated_documents() -> None:
    """Boundary 3: a list-shaped query outside the knowledge scope must be refused."""
    result = answer_policy_question("培训有哪些类型？")
    assert result["sources"] == []
    assert result["contexts"] == []
    assert "暂未检索到" in result["answer"]


def test_loader_rejects_missing_and_unsupported_files(tmp_path) -> None:
    """Boundary 4: invalid paths and formats fail with domain-specific errors."""
    with pytest.raises(DocumentLoadError):
        load_file(tmp_path / "missing.txt")

    markdown = tmp_path / "policy.md"
    markdown.write_text("制度内容", encoding="utf-8")
    with pytest.raises(UnsupportedFormatError):
        load_file(markdown)


def test_txt_loader_and_directory_skip_unsupported_files(tmp_path) -> None:
    policy = tmp_path / "policy.txt"
    policy.write_text("第一条 年假申请规定\n\n员工应提前申请。", encoding="utf-8")
    (tmp_path / "ignored.md").write_text("不支持的格式", encoding="utf-8")

    document = load_file(policy)
    documents = load_directory(tmp_path)

    assert document.metadata["file_name"] == "policy"
    assert document.metadata["line_count"] == 2
    assert document.metadata["document_hash"]
    assert [item.metadata["file_name"] for item in documents] == ["policy"]


def test_splitter_handles_empty_flat_and_long_text() -> None:
    assert PolicySplitter().split("  \n") == []

    splitter = PolicySplitter(
        chunk_size=30,
        chunk_overlap=5,
        hierarchical=False,
        min_chunk_size=1,
    )
    chunks = splitter.split("这是第一句制度说明。" * 12)

    assert len(chunks) > 1
    assert all(chunk.metadata["section_level"] == 0 for chunk in chunks)
    assert [chunk.metadata["chunk_index"] for chunk in chunks] == list(range(len(chunks)))


@pytest.mark.parametrize(
    ("chunk_size", "chunk_overlap"),
    [(0, 0), (20, -1), (20, 20)],
)
def test_splitter_rejects_invalid_sizes(chunk_size: int, chunk_overlap: int) -> None:
    with pytest.raises(ValueError):
        PolicySplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)


class _FakeEmbeddingsClient:
    def __init__(self) -> None:
        self.embeddings = self

    def create(self, *, model: str, input):  # noqa: A002 - mirrors the SDK contract
        texts = [input] if isinstance(input, str) else list(input)
        data = [
            SimpleNamespace(index=index, embedding=_fake_vector(text))
            for index, text in enumerate(texts)
        ]
        return SimpleNamespace(data=data)


def _fake_vector(text: str) -> list[float]:
    return [
        1.0 if "年假" in text else 0.0,
        1.0 if "面试" in text else 0.0,
        0.1,
    ]


def test_embedding_engine_supports_query_batches_and_empty_inputs() -> None:
    engine = EmbeddingEngine(api_key="test-key", batch_size=2)
    engine._client = _FakeEmbeddingsClient()

    assert engine.embed_query("年假规定") == [1.0, 0.0, 0.1]
    assert engine.embed_documents([]) == []
    assert engine.embed_documents(["年假", "面试", "其他"]) == [
        [1.0, 0.0, 0.1],
        [0.0, 1.0, 0.1],
        [0.0, 0.0, 0.1],
    ]
    with pytest.raises(Exception, match="输入文本为空"):
        engine.embed_query(" ")


def test_vector_store_build_search_update_and_delete_offline(tmp_path) -> None:
    store = VectorStore(
        collection_name="quality_gate",
        persist_dir=str(tmp_path / "chroma"),
        api_key="test-key",
    )
    store._embedding.embed_documents = lambda texts: [_fake_vector(text) for text in texts]
    store._embedding.embed_query = _fake_vector

    annual_source = str(tmp_path / "annual.txt")
    interview_source = str(tmp_path / "interview.txt")
    chunks = [
        Chunk(
            "员工申请年假应提前审批。",
            {
                "source": annual_source,
                "file_name": "annual",
                "document_hash": "annual-v1",
                "chunk_index": 0,
            },
        ),
        Chunk(
            "候选人面试需要进行专业评分。",
            {
                "source": interview_source,
                "file_name": "interview",
                "document_hash": "interview-v1",
                "chunk_index": 0,
            },
        ),
    ]

    assert store.build_index(chunks) == 2
    assert store.count() == 2
    assert store.search("年假规定", top_k=1)[0].metadata["file_name"] == "annual"
    assert store.search("面试", top_k=1, filter_metadata={"file_name": "interview"})

    changed = Chunk(
        "员工申请年假应至少提前一天审批。",
        {
            "source": annual_source,
            "file_name": "annual",
            "document_hash": "annual-v2",
            "chunk_index": 0,
        },
    )
    assert store.build_index([changed]) == 1
    assert store.count() == 2
    assert "至少提前一天" in store.search("年假", top_k=1)[0].text

    assert store.delete_by_source(interview_source) == 1
    assert store.search(
        "面试",
        top_k=1,
        filter_metadata={"source": interview_source},
    ) == []


def test_llm_failure_falls_back_without_exposing_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FailingCompletions:
        def create(self, **kwargs):
            raise TimeoutError("secret upstream detail")

    class FailingOpenAI:
        def __init__(self, **kwargs) -> None:
            self.chat = SimpleNamespace(completions=FailingCompletions())

    import openai

    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setattr(openai, "OpenAI", FailingOpenAI)
    result = _compose_answer_with_llm(
        "年假怎么申请？",
        [
            SearchResult(
                text="员工应提前提交年假申请。",
                metadata={"file_name": "annual", "section_title": "审批流程"},
                score=0.9,
            )
        ],
    )

    assert result == ""
