"""RAG 模块自定义异常。"""

from __future__ import annotations


class RAGError(Exception):
    """RAG 模块基础异常。"""


class DocumentLoadError(RAGError):
    """文档加载失败。"""

    def __init__(self, path: str, reason: str = "") -> None:
        self.path = path
        self.reason = reason
        msg = f"文档加载失败: {path}"
        if reason:
            msg += f" ({reason})"
        super().__init__(msg)


class UnsupportedFormatError(RAGError):
    """不支持的文件格式。"""

    def __init__(self, ext: str) -> None:
        self.ext = ext
        super().__init__(f"不支持的文件格式: {ext}")


class SplittingError(RAGError):
    """文本切分异常。"""

    def __init__(self, doc_name: str, reason: str = "") -> None:
        self.doc_name = doc_name
        self.reason = reason
        msg = f"文本切分失败: {doc_name}"
        if reason:
            msg += f" ({reason})"
        super().__init__(msg)
