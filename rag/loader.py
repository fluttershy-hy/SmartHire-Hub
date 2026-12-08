"""文档加载器 —— 支持 PDF / DOCX / TXT 多格式文本提取。

使用方式::

    from rag.loader import load_file, load_pdf, load_directory

    # 单文件加载（自动识别格式）
    doc = load_file("rag/knowledge/annual_leave_policy.pdf")
    doc = load_file("rag/knowledge/policy.docx")
    doc = load_file("rag/knowledge/notes.txt")

    # 仅加载 PDF（向后兼容）
    doc = load_pdf("rag/knowledge/annual_leave_policy.pdf")

    # 批量加载目录下所有支持的文档
    docs = load_directory("rag/knowledge")

每个文档返回 Document 对象，包含:
    - text:     提取的纯文本
    - metadata: 元数据字典（source, file_name, file_suffix, page_count/paragraph_count/line_count, char_count）
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from .exceptions import DocumentLoadError, UnsupportedFormatError
from .rag_config import KNOWLEDGE_DIR, PDF_BACKEND, SUPPORTED_EXTENSIONS

logger = logging.getLogger(__name__)


# ── 数据结构 ──────────────────────────────────────────

@dataclass
class Document:
    """加载后的文档对象。"""

    text: str
    metadata: dict[str, object] = field(default_factory=dict)

    def __repr__(self) -> str:  # pragma: no cover
        preview = self.text[:40].replace("\n", " ") + "..." if len(self.text) > 40 else self.text
        return f"Document(source={self.metadata.get('source', '?')}, chars={len(self.text)}, preview={preview!r})"


# ── PDF 文本提取（多后端自动降级） ────────────────────

def _extract_with_pypdf(path: Path) -> tuple[str, int]:
    """使用 pypdf 提取 PDF 文本，返回 (文本, 页数)。"""
    import pypdf  # type: ignore[import-untyped]

    reader = pypdf.PdfReader(str(path))
    pages_text: list[str] = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            pages_text.append(text)
    return "\n\n".join(pages_text), len(reader.pages)


def _extract_with_pymupdf(path: Path) -> tuple[str, int]:
    """使用 pymupdf 提取 PDF 文本，返回 (文本, 页数)。"""
    import fitz  # pymupdf  # type: ignore[import-untyped]

    doc = fitz.open(str(path))
    pages_text: list[str] = []
    for page in doc:
        text = page.get_text()
        if text:
            pages_text.append(text)
    page_count = len(doc)
    doc.close()
    return "\n\n".join(pages_text), page_count


# PDF 后端注册表：名称 -> 提取函数
_PDF_BACKENDS: dict[str, Callable[[Path], tuple[str, int]]] = {
    "pypdf": _extract_with_pypdf,
    "pymupdf": _extract_with_pymupdf,
}


def _extract_pdf(path: Path) -> tuple[str, int]:
    """按配置的后端优先级提取 PDF 文本，失败则自动降级。"""
    backends = [PDF_BACKEND]
    # 降级顺序：pypdf <-> pymupdf
    fallback = "pymupdf" if PDF_BACKEND == "pypdf" else "pypdf"
    if fallback not in backends:
        backends.append(fallback)

    last_err: Exception | None = None
    for backend_name in backends:
        extract_fn = _PDF_BACKENDS.get(backend_name)
        if extract_fn is None:
            continue
        try:
            text, page_count = extract_fn(path)
            if text.strip():
                return text, page_count
            logger.warning("后端 %s 提取到空文本: %s", backend_name, path)
        except ImportError:
            logger.debug("后端 %s 未安装，跳过", backend_name)
        except Exception as exc:
            last_err = exc
            logger.warning("后端 %s 提取失败: %s — %s", backend_name, path, exc)

    raise DocumentLoadError(str(path), reason=str(last_err) if last_err else "所有后端均失败")


# ── DOCX 文本提取 ─────────────────────────────────────

def _extract_docx(path: Path) -> tuple[str, int]:
    """使用 python-docx 提取 DOCX 文本，返回 (文本, 段落数)。

    提取正文段落和表格单元格文本。
    """
    from docx import Document as DocxDocument  # python-docx  # type: ignore[import-untyped]

    doc = DocxDocument(str(path))

    # 提取正文段落
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]

    # 提取表格内容
    table_texts: list[str] = []
    for table in doc.tables:
        for row in table.rows:
            row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_cells:
                table_texts.append(" | ".join(row_cells))

    # 合并正文和表格
    all_parts = paragraphs
    if table_texts:
        all_parts.append("── 表格内容 ──")
        all_parts.extend(table_texts)

    text = "\n\n".join(all_parts)
    return text, len(paragraphs)


# ── TXT 文本提取 ──────────────────────────────────────

def _extract_txt(path: Path) -> tuple[str, int]:
    """提取纯文本文件，返回 (文本, 非空行数)。

    优先使用 UTF-8 解码，失败后降级到 GBK（兼容中文 Windows 环境）。
    """
    # 尝试 UTF-8
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        logger.debug("UTF-8 解码失败，尝试 GBK: %s", path)
        text = path.read_text(encoding="gbk")

    line_count = len([line for line in text.splitlines() if line.strip()])
    return text, line_count


# ── 格式分发器 ────────────────────────────────────────

# 扩展名 -> 提取函数，每个函数返回 (文本, 内容单元数)
_EXTRACT_DISPATCH: dict[str, Callable[[Path], tuple[str, int]]] = {
    ".pdf": _extract_pdf,
    ".docx": _extract_docx,
    ".txt": _extract_txt,
}

# 不同格式对应的"内容单元数"字段名
_COUNT_FIELD: dict[str, str] = {
    ".pdf": "page_count",
    ".docx": "paragraph_count",
    ".txt": "line_count",
}


# ── 公开接口 ──────────────────────────────────────────

def load_file(path: str | Path) -> Document:
    """加载单个文档（PDF / DOCX / TXT），根据扩展名自动选择提取器。

    Parameters
    ----------
    path : str | Path
        文档文件路径。

    Returns
    -------
    Document
        包含提取文本和元数据的文档对象。

    Raises
    ------
    UnsupportedFormatError
        文件扩展名不在支持列表中。
    DocumentLoadError
        文件不存在或文本提取失败。
    """
    path = Path(path)

    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFormatError(suffix)

    if not path.exists():
        raise DocumentLoadError(str(path), reason="文件不存在")

    if not path.is_file():
        raise DocumentLoadError(str(path), reason="路径不是文件")

    extract_fn = _EXTRACT_DISPATCH.get(suffix)
    if extract_fn is None:
        raise UnsupportedFormatError(suffix)

    text, count = extract_fn(path)

    # 清理文本：去除多余空行
    text = _clean_text(text)
    document_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()

    # 根据格式设置不同的计数字段
    count_field = _COUNT_FIELD.get(suffix, "content_count")

    metadata: dict[str, object] = {
        "source": str(path),
        "file_name": path.stem,
        "file_suffix": path.suffix,
        count_field: count,
        "char_count": len(text),
        # 用内容哈希识别同一路径下的文档是否发生变化。
        "document_hash": document_hash,
    }

    logger.info(
        "加载文档: %s (%s=%d, %d 字符)",
        path.name, count_field, count, len(text),
    )
    return Document(text=text, metadata=metadata)


def load_pdf(path: str | Path) -> Document:
    """加载单个 PDF 文件，返回 Document 对象。

    此函数保留用于向后兼容，内部委托给 :func:`load_file`。

    Parameters
    ----------
    path : str | Path
        PDF 文件路径。

    Returns
    -------
    Document
        包含提取文本和元数据的文档对象。

    Raises
    ------
    UnsupportedFormatError
        文件扩展名不在支持列表中。
    DocumentLoadError
        文件不存在或文本提取失败。
    """
    return load_file(path)


def load_directory(
    dir_path: str | Path | None = None,
    recursive: bool = False,
) -> list[Document]:
    """批量加载目录下所有支持的文档（PDF / DOCX / TXT）。

    Parameters
    ----------
    dir_path : str | Path | None
        目录路径，默认使用 KNOWLEDGE_DIR 配置。
    recursive : bool
        是否递归子目录，默认 False。

    Returns
    -------
    list[Document]
        成功加载的文档列表（跳过失败文件，记录警告日志）。
    """
    dir_path = Path(dir_path) if dir_path else KNOWLEDGE_DIR

    if not dir_path.exists():
        raise DocumentLoadError(str(dir_path), reason="目录不存在")

    if not dir_path.is_dir():
        raise DocumentLoadError(str(dir_path), reason="路径不是目录")

    pattern = "**/*" if recursive else "*"
    docs: list[Document] = []
    failed: list[str] = []

    for file_path in sorted(dir_path.glob(pattern)):
        if not file_path.is_file():
            continue
        if file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        try:
            doc = load_file(file_path)
            docs.append(doc)
        except DocumentLoadError as exc:
            failed.append(str(exc))
            logger.warning("跳过文件: %s", exc)

    if failed:
        logger.warning("批量加载完成: 成功 %d, 失败 %d", len(docs), len(failed))
    else:
        logger.info("批量加载完成: 成功 %d", len(docs))

    return docs


# ── 辅助函数 ──────────────────────────────────────────

def _clean_text(text: str) -> str:
    """清理提取的文本：合并连续空行、去除首尾空白。"""
    import re
    # 将 3 个及以上连续换行压缩为 2 个
    text = re.sub(r"\n{3,}", "\n\n", text)
    # 去除首尾空白
    return text.strip()
