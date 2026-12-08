"""向量存储模块 —— 文本嵌入 + ChromaDB 向量索引。

核心功能:
    1. 将文本 chunk 通过 Embedding API 转化为向量;
    2. 将向量 + 元数据持久化到 ChromaDB;
    3. 支持相似度检索（供 retriever.py 调用）;
    4. 支持增量更新与全量重建。

使用方式::

    from rag.vector_store import VectorStore

    store = VectorStore()
    # 从 chunk 列表构建索引
    store.build_index(chunks)
    # 相似度检索
    results = store.search("年假有多少天", top_k=5)
"""

from __future__ import annotations

import hashlib
import logging
import math
import os
import re
from dataclasses import dataclass, field
from typing import Any

from .exceptions import RAGError
from .rag_config import (
    CHROMA_COLLECTION_NAME,
    CHROMA_PERSIST_DIR,
    EMBEDDING_API_BASE,
    EMBEDDING_API_BASE_ENV,
    EMBEDDING_API_KEY_ENV,
    EMBEDDING_BATCH_SIZE,
    EMBEDDING_DIM,
    EMBEDDING_MODEL,
)
from .splitter import Chunk

logger = logging.getLogger(__name__)


def tokenize(text: str) -> set[str]:
    """Tokenize mixed Chinese and English text for local lexical retrieval."""
    lowered = text.lower()
    tokens = set(re.findall(r"[a-z0-9_]+", lowered))

    for part in re.findall(r"[\u4e00-\u9fff]+", lowered):
        if len(part) == 1:
            tokens.add(part)
            continue
        tokens.update(part[index : index + 2] for index in range(len(part) - 1))
        tokens.update(part[index : index + 3] for index in range(len(part) - 2))

    return {token for token in tokens if token.strip()}


# ── 自定义异常 ──────────────────────────────────────


class EmbeddingError(RAGError):
    """向量化失败。"""

    def __init__(self, reason: str = "") -> None:
        msg = "向量化失败"
        if reason:
            msg += f" ({reason})"
        super().__init__(msg)


class VectorStoreError(RAGError):
    """向量存储操作失败。"""

    def __init__(self, operation: str, reason: str = "") -> None:
        self.operation = operation
        msg = f"向量存储操作失败: {operation}"
        if reason:
            msg += f" ({reason})"
        super().__init__(msg)


# ── 嵌入引擎 ──────────────────────────────────────


class EmbeddingEngine:
    """文本嵌入引擎，封装 OpenAI 兼容的 Embedding API 调用。

    支持任何兼容 OpenAI /v1/embeddings 接口的模型服务
    （如 DashScope、智谱 AI、本地 Ollama 等）。

    Parameters
    ----------
    model : str
        嵌入模型名称。
    api_key : str | None
        API 密钥，默认从环境变量读取。
    api_base : str | None
        API 基础 URL，默认从环境变量读取或使用配置默认值。
    batch_size : int
        单次批量嵌入最大文本数。
    """

    def __init__(
        self,
        model: str = EMBEDDING_MODEL,
        api_key: str | None = None,
        api_base: str | None = None,
        batch_size: int = EMBEDDING_BATCH_SIZE,
    ) -> None:
        self.model = model
        self.batch_size = batch_size
        self._api_key = api_key or os.environ.get(EMBEDDING_API_KEY_ENV, "")
        self._api_base = api_base or os.environ.get(EMBEDDING_API_BASE_ENV, EMBEDDING_API_BASE)

        if not self._api_key:
            logger.warning(
                "未设置 API 密钥（环境变量 %s），向量化功能将不可用",
                EMBEDDING_API_KEY_ENV,
            )

        self._client: Any = None

    @property
    def client(self) -> Any:
        """懒初始化 OpenAI 客户端。"""
        if self._client is None:
            from openai import OpenAI

            self._client = OpenAI(
                api_key=self._api_key,
                base_url=self._api_base,
            )
        return self._client

    def embed_query(self, text: str) -> list[float]:
        """将单条文本转化为向量。

        Parameters
        ----------
        text : str
            待嵌入的查询文本。

        Returns
        -------
        list[float]
            嵌入向量。
        """
        if not text.strip():
            raise EmbeddingError("输入文本为空")

        try:
            response = self.client.embeddings.create(
                model=self.model,
                input=text,
            )
            return response.data[0].embedding
        except Exception as exc:
            raise EmbeddingError(f"API 调用失败: {exc}") from exc

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """批量将文本列表转化为向量。

        自动按 batch_size 分批调用，避免超出 API 限制。

        Parameters
        ----------
        texts : list[str]
            待嵌入的文本列表。

        Returns
        -------
        list[list[float]]
            嵌入向量列表，顺序与输入一致。
        """
        if not texts:
            return []

        all_embeddings: list[list[float]] = []
        total = len(texts)

        for i in range(0, total, self.batch_size):
            batch = texts[i : i + self.batch_size]
            try:
                response = self.client.embeddings.create(
                    model=self.model,
                    input=batch,
                )
                # 按 index 排序确保顺序正确
                sorted_data = sorted(response.data, key=lambda d: d.index)
                all_embeddings.extend([d.embedding for d in sorted_data])

                logger.debug(
                    "批量嵌入: %d/%d 完成",
                    min(i + self.batch_size, total),
                    total,
                )
            except Exception as exc:
                raise EmbeddingError(
                    f"批量嵌入失败 (batch {i // self.batch_size + 1}): {exc}"
                ) from exc

        logger.info("嵌入完成: 共 %d 条文本", total)
        return all_embeddings


# ── 检索结果 ──────────────────────────────────────


@dataclass
class SearchResult:
    """向量检索结果。"""

    text: str
    score: float
    metadata: dict[str, object] = field(default_factory=dict)

    def __repr__(self) -> str:  # pragma: no cover
        preview = self.text[:50].replace("\n", " ") + "..." if len(self.text) > 50 else self.text
        return (
            f"SearchResult(score={self.score:.4f}, "
            f"section={self.metadata.get('section_title', '?')}, "
            f"preview={preview!r})"
        )


@dataclass
class InMemoryVectorStore:
    """Dependency-free lexical index used by the local policy retriever.

    The production ``VectorStore`` below remains available for embedding-based
    retrieval. This store provides a deterministic fallback that works without
    ChromaDB, an embedding SDK, network access, or an API key.
    """

    _items: list[dict[str, Any]] = field(default_factory=list)
    _doc_freq: dict[str, int] = field(default_factory=dict)

    def add_texts(self, chunks: list[Chunk]) -> int:
        added = 0
        for chunk in chunks:
            text = chunk.text.strip()
            if not text:
                continue

            tokens = tokenize(text)
            metadata = dict(chunk.metadata)
            self._items.append({"text": text, "metadata": metadata, "tokens": tokens})
            for token in tokens:
                self._doc_freq[token] = self._doc_freq.get(token, 0) + 1
            added += 1
        return added

    def search(self, query: str, top_k: int = 4) -> list[SearchResult]:
        query_tokens = tokenize(query)
        if not query_tokens or not self._items or top_k <= 0:
            return []

        total_docs = len(self._items)
        results: list[SearchResult] = []
        for item in self._items:
            overlap = query_tokens & item["tokens"]
            if not overlap:
                continue

            score = sum(
                math.log((total_docs + 1) / self._doc_freq.get(token, 1))
                for token in overlap
            )
            metadata_text = " ".join(str(value) for value in item["metadata"].values()).lower()
            score += sum(0.35 for token in query_tokens if token in metadata_text)

            results.append(
                SearchResult(
                    text=item["text"],
                    metadata=item["metadata"],
                    score=round(score, 4),
                )
            )

        results.sort(key=lambda result: result.score, reverse=True)
        return results[:top_k]


# ── 向量存储 ──────────────────────────────────────


class VectorStore:
    """向量存储 —— 基于 ChromaDB 的文本嵌入与相似度检索。

    封装了 Embedding 引擎和 ChromaDB 持久化存储，
    提供从 chunk 构建索引、增量更新、相似度检索等一站式能力。

    Parameters
    ----------
    collection_name : str
        ChromaDB 集合名称。
    persist_dir : str
        ChromaDB 持久化目录。
    embedding_model : str
        嵌入模型名称。
    api_key : str | None
        Embedding API 密钥。
    api_base : str | None
        Embedding API 基础 URL。
    """

    def __init__(
        self,
        collection_name: str = CHROMA_COLLECTION_NAME,
        persist_dir: str = CHROMA_PERSIST_DIR,
        embedding_model: str = EMBEDDING_MODEL,
        api_key: str | None = None,
        api_base: str | None = None,
    ) -> None:
        self.collection_name = collection_name
        self.persist_dir = persist_dir

        # 嵌入引擎
        self._embedding = EmbeddingEngine(
            model=embedding_model,
            api_key=api_key,
            api_base=api_base,
        )

        # ChromaDB 客户端与集合（懒初始化）
        self._chroma_client: Any = None
        self._collection: Any = None

    # ── 懒初始化 ChromaDB ─────────────────────────

    def _ensure_chroma(self) -> None:
        """确保 ChromaDB 客户端和集合已初始化。"""
        if self._chroma_client is not None:
            return

        import chromadb

        self._chroma_client = chromadb.PersistentClient(path=self.persist_dir)
        self._collection = self._chroma_client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info(
            "ChromaDB 初始化: collection=%s, persist_dir=%s, 已有文档=%d",
            self.collection_name,
            self.persist_dir,
            self._collection.count(),
        )

    @property
    def collection(self) -> Any:
        """获取 ChromaDB 集合（懒初始化）。"""
        self._ensure_chroma()
        return self._collection

    # ── 索引构建 ────────────────────────────────────
#当前增量更新只处理还存在的文件，没有同步清理已经删除文件对应的旧向量
    def build_index(self, chunks: list[Chunk], force_rebuild: bool = False) -> int:
        """从 chunk 列表构建向量索引。

        若集合中已有数据且 force_rebuild=False，则仅增量添加新 chunk。

        Parameters
        ----------
        chunks : list[Chunk]
            切分后的文本块列表。
        force_rebuild : bool
            是否强制全量重建（删除已有索引后重建）。

        Returns
        -------
        int
            成功索引的 chunk 数量。
        """
        if not chunks:
            logger.warning("chunk 列表为空，跳过索引构建")
            return 0

        if force_rebuild:
            self._drop_collection()
            logger.info("已清空旧索引，执行全量重建")

        # 按来源同步文档。同一路径的内容哈希变化时，整份文档的旧 chunk
        # 必须先被替换，避免切分数量减少后残留过期 chunk。
        chunks_by_source: dict[str, list[Chunk]] = {}
        unscoped_chunks: list[Chunk] = []
        for chunk in chunks:
            source = str(chunk.metadata.get("source", ""))
            if source:
                chunks_by_source.setdefault(source, []).append(chunk)
            else:
                unscoped_chunks.append(chunk)

        chunks_to_index: list[Chunk] = []
        sources_to_replace: list[str] = []

        for source, source_chunks in chunks_by_source.items():
            new_revision = self._get_source_revision(source_chunks)
            source_exists, old_revision = self._get_stored_source_revision(source)

            if source_exists and old_revision == new_revision:
                logger.info("文档未变化，跳过索引更新: %s", source)
                continue

            if source_exists:
                sources_to_replace.append(source)

            # 即使调用方没有提供 document_hash，也保存由 chunk 内容计算出的版本。
            for chunk in source_chunks:
                chunk.metadata["document_hash"] = new_revision
            chunks_to_index.extend(source_chunks)

        # 没有 source 的通用 chunk 保留原来的按 ID 去重行为。
        if unscoped_chunks:
            unscoped_ids = [self._make_chunk_id(c) for c in unscoped_chunks]
            existing_ids = self._get_existing_ids(unscoped_ids)
            chunks_to_index.extend(
                chunk
                for chunk, chunk_id in zip(unscoped_chunks, unscoped_ids)
                if chunk_id not in existing_ids
            )

        ids = [self._make_chunk_id(c) for c in chunks_to_index]
        texts = [c.text for c in chunks_to_index]
        metadatas = [self._sanitize_metadata(c.metadata) for c in chunks_to_index]

        if not chunks_to_index:
            logger.info("所有文档均未变化，无需更新索引")
            return len(chunks)

        logger.info(
            "开始向量化: 总 chunk=%d, 待写入=%d, 待替换文档=%d",
            len(chunks),
            len(chunks_to_index),
            len(sources_to_replace),
        )

        # 先完成向量化，再删除旧索引。若外部 Embedding 调用失败，旧数据仍可用。
        embeddings = self._embedding.embed_documents(texts)

        for source in sources_to_replace:
            self.collection.delete(where={"source": source})
            logger.info("文档内容已变化，删除旧索引: %s", source)

        self.collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas,
        )

        logger.info(
            "索引构建完成: 新增 %d 条, 集合总文档数 %d",
            len(ids),
            self.collection.count(),
        )
        return len(chunks)

    def add_chunks(self, chunks: list[Chunk]) -> int:
        """增量添加 chunk 到向量索引。

        等价于 ``build_index(chunks, force_rebuild=False)``。
        """
        return self.build_index(chunks, force_rebuild=False)

    # ── 相似度检索 ──────────────────────────────────

    def search(
        self,
        query: str,
        top_k: int = 5,
        filter_metadata: dict[str, object] | None = None,
    ) -> list[SearchResult]:
        """基于查询文本进行相似度检索。

        Parameters
        ----------
        query : str
            查询文本。
        top_k : int
            返回最相似的 top_k 个结果。
        filter_metadata : dict | None
            ChromaDB 元数据过滤条件，例如 {"file_name": "annual_leave_policy"}。

        Returns
        -------
        list[SearchResult]
            按相似度降序排列的检索结果列表。
        """
        if not query.strip():
            logger.warning("查询文本为空，返回空结果")
            return []

        query_embedding = self._embedding.embed_query(query)

        kwargs: dict[str, Any] = {
            "query_embeddings": [query_embedding],
            "n_results": top_k,
        }
        if filter_metadata:
            kwargs["where"] = filter_metadata

        try:
            results = self.collection.query(**kwargs)
        except Exception as exc:
            raise VectorStoreError("相似度检索", str(exc)) from exc

        # 组装结果
        search_results: list[SearchResult] = []
        if not results["ids"] or not results["ids"][0]:
            return search_results

        ids = results["ids"][0]
        documents = results["documents"][0] if results["documents"] else [""] * len(ids)
        distances = results["distances"][0] if results["distances"] else [0.0] * len(ids)
        metadatas = results["metadatas"][0] if results["metadatas"] else [{}] * len(ids)

        for doc, dist, meta in zip(documents, distances, metadatas):
            # ChromaDB cosine 距离 → 相似度分数
            score = 1.0 - dist
            search_results.append(
                SearchResult(
                    text=doc,
                    score=score,
                    metadata=meta or {},
                )
            )

        logger.info(
            "相似度检索: query=%r, top_k=%d, 返回 %d 条结果",
            query[:30],
            top_k,
            len(search_results),
        )
        return search_results

    # ── 删除操作 ────────────────────────────────────

    def delete_by_source(self, source: str) -> int:
        """按文档来源删除所有相关 chunk。

        Parameters
        ----------
        source : str
            文档源路径（metadata.source）。

        Returns
        -------
        int
            删除后集合剩余文档数。
        """
        try:
            self.collection.delete(where={"source": source})
            count = self.collection.count()
            logger.info("删除文档 %s 的索引，集合剩余 %d 条", source, count)
            return count
        except Exception as exc:
            raise VectorStoreError("删除文档", str(exc)) from exc

    def delete_by_ids(self, ids: list[str]) -> None:
        """按 ID 列表删除指定 chunk。"""
        if not ids:
            return
        try:
            self.collection.delete(ids=ids)
            logger.info("删除 %d 条 chunk", len(ids))
        except Exception as exc:
            raise VectorStoreError("按 ID 删除", str(exc)) from exc

    # ── 集合管理 ────────────────────────────────────

    def count(self) -> int:
        """返回集合中的文档数量。"""
        return self.collection.count()

    def reset(self) -> None:
        """重置向量存储（删除所有数据并重建空集合）。"""
        self._drop_collection()
        logger.info("向量存储已重置")

    # ── 内部方法 ────────────────────────────────────

    def _drop_collection(self) -> None:
        """删除当前集合（全量重建前使用）。"""
        if self._chroma_client is None:
            self._ensure_chroma()
        try:
            self._chroma_client.delete_collection(self.collection_name)
            logger.info("已删除集合: %s", self.collection_name)
        except Exception:
            pass  # 集合不存在时忽略

        # 重新创建集合
        self._collection = self._chroma_client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def _get_existing_ids(self, ids: list[str]) -> set[str]:
        """查询集合中已存在的 ID 集合，用于增量更新判断。"""
        existing_ids: set[str] = set()
        try:
            existing = self.collection.get(ids=ids, include=[])
            existing_ids = set(existing["ids"])
        except Exception:
            pass  # 集合为空或查询失败，全部视为新文档
        return existing_ids

    def _get_stored_source_revision(self, source: str) -> tuple[bool, str | None]:
        """返回某个文档来源是否存在，以及其已保存的内容版本。"""
        try:
            existing = self.collection.get(
                where={"source": source},
                include=["metadatas"],
                limit=1,
            )
            ids = existing.get("ids") or []
            metadatas = existing.get("metadatas") or []
            if not ids:
                return False, None
            revision = metadatas[0].get("document_hash") if metadatas else None
            return True, str(revision) if revision else None
        except Exception as exc:
            raise VectorStoreError("查询文档版本", str(exc)) from exc

    @staticmethod
    def _get_source_revision(chunks: list[Chunk]) -> str:
        """取得文档版本；缺少加载器哈希时，由全部 chunk 内容稳定计算。"""
        declared_hashes = {
            str(chunk.metadata.get("document_hash", ""))
            for chunk in chunks
            if chunk.metadata.get("document_hash")
        }
        if len(declared_hashes) == 1:
            return declared_hashes.pop()

        digest = hashlib.sha256()
        for chunk in sorted(
            chunks,
            key=lambda item: int(item.metadata.get("chunk_index", 0)),
        ):
            digest.update(chunk.text.encode("utf-8"))
            digest.update(b"\0")
        return digest.hexdigest()

    @staticmethod
    def _make_chunk_id(chunk: Chunk) -> str:
        """根据 chunk 元数据生成唯一 ID。

        使用 source + chunk_index 的哈希值，
        确保同一文档同一位置的 chunk ID 稳定。
        """
        source = str(chunk.metadata.get("source", ""))
        chunk_index = str(chunk.metadata.get("chunk_index", ""))
        raw = f"{source}::{chunk_index}"
        return hashlib.md5(raw.encode("utf-8")).hexdigest()

    @staticmethod
    def _sanitize_metadata(metadata: dict[str, object]) -> dict[str, object]:
        """清理元数据，确保 ChromaDB 兼容。

        ChromaDB 要求 metadata 值为 str / int / float / bool，
        不支持 None 和复杂类型。
        """
        sanitized: dict[str, object] = {}
        for k, v in metadata.items():
            if v is None:
                continue
            if isinstance(v, (str, int, float, bool)):
                sanitized[k] = v
            else:
                sanitized[k] = str(v)
        return sanitized


# ── 便捷函数 ──────────────────────────────────────


def build_vector_index(
    chunks: list[Chunk],
    force_rebuild: bool = False,
    **kwargs: object,
) -> VectorStore:
    """从 chunk 列表构建向量索引的便捷函数。

    Parameters
    ----------
    chunks : list[Chunk]
        切分后的文本块列表。
    force_rebuild : bool
        是否强制全量重建。
    **kwargs
        传递给 VectorStore 构造函数的额外参数。

    Returns
    -------
    VectorStore
        已构建索引的向量存储实例。
    """
    store = VectorStore(**kwargs)  # type: ignore[arg-type]
    store.build_index(chunks, force_rebuild=force_rebuild)
    return store
