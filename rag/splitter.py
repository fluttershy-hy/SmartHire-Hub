"""制度文档分层切分器 —— 按章节标题优先切分，不切断政策条款。

核心思路:
    1. 检测多层级标题作为天然切分边界：
       Level 1：第X章/节/条、中文数字序号（一、二、…）、阿拉伯数字序号（1、2、…）
       Level 2：括号子条款（（一）、（二）、（1）、（2）…）
    2. Level 2 子条款归属到最近的上层 Level 1 标题，作为 parent_section；
    3. 每个章节作为独立 chunk，若章节过长则按句子边界二次切分；
    4. 过短的章节合并到相邻 chunk（不低于 MIN_CHUNK_SIZE）；
    5. 支持 chunk_size / chunk_overlap 参数调优。

使用方式::

    from rag.splitter import PolicySplitter

    splitter = PolicySplitter(chunk_size=500, chunk_overlap=80)
    chunks = splitter.split(doc)

每个 chunk 是一个 dict:
    {"text": str, "metadata": dict}
metadata 包含: source, file_name, section_title, section_level, parent_section, chunk_index, ...
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

from .rag_config import (
    DEFAULT_CHUNK_OVERLAP,
    DEFAULT_CHUNK_SIZE,
    HIERARCHICAL_SPLIT_ENABLED,
    MIN_CHUNK_SIZE,
    SECTION_HEADER_PATTERN,
    SECTION_HEADER_PATTERNS,
    SECTION_HEADER_LEVELS,
)

logger = logging.getLogger(__name__)


# ── 数据结构 ──────────────────────────────────────────

@dataclass
class Chunk:
    """切分后的文本块。"""

    text: str
    metadata: dict[str, object] = field(default_factory=dict)

    def __repr__(self) -> str:  # pragma: no cover
        preview = self.text[:50].replace("\n", " ") + "..." if len(self.text) > 50 else self.text
        return f"Chunk(section={self.metadata.get('section_title', '?')}, level={self.metadata.get('section_level', '?')}, chars={len(self.text)}, preview={preview!r})"


# ── 分层切分器 ────────────────────────────────────────

class PolicySplitter:
    """制度文档分层切分器。

    Parameters
    ----------
    chunk_size : int
        目标 chunk 最大字符数。超过此长度的章节会按句子边界二次切分。
    chunk_overlap : int
        相邻 chunk 之间的重叠字符数（仅在二次切分时生效）。
    hierarchical : bool
        是否启用分层切分（按章节标题）。为 False 时退化为按固定大小切分。
    section_pattern : str | list[str]
        章节标题正则模式（字符串或列表）。默认使用 SECTION_HEADER_PATTERNS 列表。
    min_chunk_size : int
        chunk 最小字符数。过短的章节会合并到前一个 chunk。
    """

    def __init__(
        self,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
        hierarchical: bool = HIERARCHICAL_SPLIT_ENABLED,
        section_pattern: str | list[str] | None = None,
        min_chunk_size: int = MIN_CHUNK_SIZE,
    ) -> None:
        if chunk_size <= 0:
            raise ValueError(f"chunk_size 必须为正整数，收到 {chunk_size}")
        if chunk_overlap < 0:
            raise ValueError(f"chunk_overlap 不能为负数，收到 {chunk_overlap}")
        if chunk_overlap >= chunk_size:
            raise ValueError(f"chunk_overlap ({chunk_overlap}) 必须小于 chunk_size ({chunk_size})")

        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.hierarchical = hierarchical
        # 支持传入字符串或列表；默认取配置的多模式列表
        patterns = section_pattern if section_pattern is not None else SECTION_HEADER_PATTERNS
        if isinstance(patterns, str):
            self.section_regex = re.compile(patterns)
            self.section_levels = [1]  # 单模式默认 Level 1
        else:
            # 将多个模式拼成 OR 组合正则，同时保留每个模式对应的层级
            combined = "|".join(f"(?:{p})" for p in patterns)
            self.section_regex = re.compile(combined)
            # 层级映射：如果用户自定义了 patterns 但没配 levels，默认全为 1
            if len(patterns) == len(SECTION_HEADER_LEVELS):
                self.section_levels = list(SECTION_HEADER_LEVELS)
            else:
                self.section_levels = [1] * len(patterns)
        self.min_chunk_size = min_chunk_size

    # ── 主入口 ────────────────────────────────────────

    def split(self, text: str, metadata: dict[str, object] | None = None) -> list[Chunk]:
        """将文档文本切分为 chunk 列表。

        Parameters
        ----------
        text : str
            文档纯文本。
        metadata : dict | None
            文档级元数据（source, file_name 等），会合并到每个 chunk 中。

        Returns
        -------
        list[Chunk]
        """
        metadata = metadata or {}
        base_meta = dict(metadata)

        if not text.strip():
            return []

        if self.hierarchical:
            chunks = self._hierarchical_split(text, base_meta)
        else:
            chunks = self._flat_split(text, base_meta)

        # 合并过短的 chunk
        chunks = self._merge_short_chunks(chunks)

        # 添加 chunk_index
        for i, chunk in enumerate(chunks):
            chunk.metadata["chunk_index"] = i

        logger.info(
            "切分完成: %s → %d 个 chunk (chunk_size=%d, overlap=%d, hierarchical=%s)",
            base_meta.get("file_name", "?"),
            len(chunks),
            self.chunk_size,
            self.chunk_overlap,
            self.hierarchical,
        )
        return chunks

    def split_document(self, doc: object) -> list[Chunk]:
        """便捷方法：直接接收 loader.Document 对象。"""
        # 避免循环导入，用鸭子类型
        return self.split(text=doc.text, metadata=doc.metadata)  # type: ignore[attr-defined]

    # ── 辅助：判断标题层级 ───────────────────────────

    def _detect_level(self, title: str) -> int:
        """根据标题文本匹配对应模式，返回层级编号。

        逐个尝试 section_levels 对应的模式，返回第一个匹配的层级；
        若都不匹配（理论上不应发生），默认返回 1。
        """
        stripped = title.strip()
        patterns = SECTION_HEADER_PATTERNS
        for pat, level in zip(patterns, self.section_levels):
            if re.match(pat, stripped):
                return level
        return 1

    # ── 分层切分核心 ──────────────────────────────────

    def _hierarchical_split(self, text: str, base_meta: dict[str, object]) -> list[Chunk]:
        """按章节标题分层切分。

        步骤:
            1. 识别章节标题位置，将文本按标题切分为 (标题, 层级, 内容) 段落列表；
            2. 每个段落作为一个初始 chunk，附带层级与父标题信息；
            3. 对超长段落按句子边界二次切分；
            4. 对过短段落合并（在 _merge_short_chunks 中处理）。
        """
        sections = self._split_by_headers(text)

        if not sections:
            # 没有检测到章节标题，退化为扁平切分
            logger.debug("未检测到章节标题，退化为扁平切分")
            return self._flat_split(text, base_meta)

        # 维护最近的上层标题栈，供子条款引用为 parent_section
        # 只在层级发生变化时更新栈：Level 1 入栈，Level >=2 从栈顶取 parent
        parent_stack: list[str] = []
        chunks: list[Chunk] = []

        for title, content in sections:
            content = content.strip()
            if not content:
                continue

            level = self._detect_level(title)
            # 更新父标题栈
            if level == 1:
                parent_stack = [title]  # Level 1 重置栈
            # Level 2 及更深层的标题，继承栈中的上层标题作为 parent
            parent_title = parent_stack[-1] if parent_stack else ""

            chunk_meta: dict[str, object] = {
                **base_meta,
                "section_title": title,
                "section_level": level,
            }
            # Level 2+ 子条款记录其所属的父标题
            if level >= 2 and parent_title:
                chunk_meta["parent_section"] = parent_title

            if len(content) <= self.chunk_size:
                chunks.append(Chunk(text=content, metadata=chunk_meta))
            else:
                # 二次切分：按句子边界
                sub_chunks = self._split_long_section(content, self.chunk_size, self.chunk_overlap)
                for j, sub_text in enumerate(sub_chunks):
                    sub_meta = dict(chunk_meta)
                    if len(sub_chunks) > 1:
                        sub_meta["sub_index"] = j
                    # 去除 overlap 带来的重复内容
                    if j > 0 and self.chunk_overlap > 0 and chunks:
                        prev_text = chunks[-1].text
                        overlap_len = min(self.chunk_overlap, len(prev_text))
                        overlap_text = prev_text[-overlap_len:]
                        if sub_text.startswith(overlap_text):
                            sub_text = sub_text[overlap_len:].lstrip()
                    if sub_text:
                        chunks.append(Chunk(text=sub_text, metadata=sub_meta))

        return chunks

    def _split_by_headers(self, text: str) -> list[tuple[str, str]]:
        """按章节标题将文本拆分为 (标题, 内容) 列表。

        返回示例::
            [("一、年假核定标准", "累计工作满 1 年..."), ("二、使用限制", "年假有效期...")]
        """
        lines = text.split("\n")
        sections: list[tuple[str, str]] = []
        current_title = ""
        current_lines: list[str] = []

        # 第一行通常是文档标题，作为首个 section 的标题
        doc_title = lines[0].strip() if lines else ""

        for line in lines:
            stripped = line.strip()
            if not stripped:
                # 保留空行以维持段落结构
                current_lines.append("")
                continue

            match = self.section_regex.match(stripped)
            if match:
                # 遇到新章节标题 → 保存上一节
                if current_title or current_lines:
                    content = "\n".join(current_lines).strip()
                    if content:
                        sections.append((current_title or doc_title, content))
                current_title = stripped
                # Keep the heading in the searchable text. PDF extraction often
                # places a complete numbered clause on the heading line (for
                # example, "1、因病不能上班……"). Dropping that line loses the
                # policy fact entirely and leaves only the following clause.
                current_lines = [stripped]
            else:
                current_lines.append(line)

        # 最后一节
        if current_lines:
            content = "\n".join(current_lines).strip()
            if content:
                sections.append((current_title or doc_title, content))

        # 如果只有文档标题没有子章节，把整个文档作为一个 section
        if not sections and text.strip():
            sections.append((doc_title, text.strip()))

        return sections

    # ── 扁平切分 ──────────────────────────────────────

    def _flat_split(self, text: str, base_meta: dict[str, object]) -> list[Chunk]:
        """按固定大小 + 句子边界切分（回退策略）。"""
        sub_chunks = self._split_long_section(text, self.chunk_size, self.chunk_overlap)
        return [
            Chunk(text=sub, metadata={**base_meta, "section_title": "", "section_level": 0})
            for sub in sub_chunks
        ]

    # ── 句子级切分 ────────────────────────────────────

    def _split_long_section(
        self,
        text: str,
        chunk_size: int,
        overlap: int,
    ) -> list[str]:
        """将过长文本按句子边界切分为多个子块。

        中文句子分隔符：句号、分号、问号、叹号、换行。
        优先在分隔符处断开，避免切断完整句子。
        """
        if len(text) <= chunk_size:
            return [text]

        # 按中文句子分隔符切分
        sentences = self._split_sentences(text)
        chunks: list[str] = []
        current: list[str] = []
        current_len = 0

        for sent in sentences:
            sent_len = len(sent)

            # 单句超长：强制按 chunk_size 截断
            if sent_len > chunk_size:
                if current:
                    chunks.append("".join(current))
                    current = []
                    current_len = 0
                # 强制截断
                for i in range(0, sent_len, chunk_size - overlap):
                    chunks.append(sent[i : i + chunk_size])
                continue

            if current_len + sent_len > chunk_size and current:
                chunks.append("".join(current))
                # overlap：保留末尾部分
                if overlap > 0:
                    tail = "".join(current)
                    tail = tail[-overlap:] if len(tail) > overlap else tail
                    current = [tail]
                    current_len = len(tail)
                else:
                    current = []
                    current_len = 0

            current.append(sent)
            current_len += sent_len

        if current:
            chunks.append("".join(current))

        return chunks

    @staticmethod
    def _split_sentences(text: str) -> list[str]:
        """按中文句子分隔符切分，保留分隔符。"""
        # 匹配：以句号/分号/问号/叹号/换行作为分隔
        parts = re.split(r"(?<=[。；？！\n])", text)
        # 过滤空串，保留分隔符
        return [p for p in parts if p.strip()]

    # ── 合并过短 chunk ────────────────────────────────

    def _merge_short_chunks(self, chunks: list[Chunk]) -> list[Chunk]:
        """将过短的 chunk 合并到相邻 chunk，避免检索噪声。

        合并规则:
            - 长度 < min_chunk_size 且与前一个 chunk 同属一个 parent_section → 优先合并；
            - 长度 < min_chunk_size 且存在前一个 chunk → 合并到前一个 chunk；
            - 若是第一个 chunk 且过短 → 合并到下一个 chunk；
            - 合并时将文本追加换行 + 当前文本；
            - 元数据中记录合并信息。
        """
        if not chunks:
            return chunks

        merged: list[Chunk] = [chunks[0]]

        for chunk in chunks[1:]:
            if len(chunk.text) < self.min_chunk_size and merged:
                # 合并到前一个 chunk
                prev = merged[-1]
                prev.text = prev.text + "\n" + chunk.text
                # 更新元数据：记录合并的章节标题为列表
                prev_titles = prev.metadata.get("section_titles", [])
                curr_title = chunk.metadata.get("section_title", "")
                if not prev_titles:
                    prev_titles = [str(prev.metadata.get("section_title", ""))]
                if curr_title and curr_title not in prev_titles:
                    prev_titles.append(str(curr_title))
                prev.metadata["section_titles"] = prev_titles
                prev.metadata["merged"] = True
                # 合并后保留层级和父标题信息：取较高层级（数字更大=更深层）
                prev_level = prev.metadata.get("section_level", 1)
                curr_level = chunk.metadata.get("section_level", 1)
                if isinstance(curr_level, int) and isinstance(prev_level, int):
                    if curr_level < prev_level:
                        # 子条款合并到父条款后，层级回归到父级别
                        prev.metadata["section_level"] = curr_level
            else:
                merged.append(chunk)

        # 处理第一个 chunk 过短的情况：合并到下一个 chunk
        if len(merged) > 1 and len(merged[0].text) < self.min_chunk_size:
            first = merged.pop(0)
            next_chunk = merged[0]
            next_chunk.text = first.text + "\n" + next_chunk.text
            first_title = first.metadata.get("section_title", "")
            next_titles = next_chunk.metadata.get("section_titles", [])
            if not next_titles:
                next_titles = [str(next_chunk.metadata.get("section_title", ""))]
            if first_title and str(first_title) not in next_titles:
                next_titles.insert(0, str(first_title))
            next_chunk.metadata["section_titles"] = next_titles
            next_chunk.metadata["merged"] = True

        return merged
