"""RAG 模块全局配置。"""

from __future__ import annotations

import os
from pathlib import Path

# 启动时自动加载项目根目录的 .env 文件，使 DASHSCOPE_API_KEY 等环境变量生效
_project_root = Path(__file__).resolve().parent.parent
_env_file = _project_root / ".env"
if _env_file.exists():
    try:
        from dotenv import load_dotenv
    except ModuleNotFoundError:
        for line in _env_file.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, value = stripped.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    else:
        load_dotenv(_env_file, override=False)

# ── 路径 ──────────────────────────────────────────────
# 知识库 PDF 存放目录
KNOWLEDGE_DIR: Path = Path(__file__).parent / "knowledge"

# ── 文本切分 ──────────────────────────────────────────
# 默认 chunk 大小（字符数）；制度文档通常段落较短，500 字可覆盖完整条款
DEFAULT_CHUNK_SIZE: int = 500

# 相邻 chunk 重叠字符数；保证跨 chunk 检索时上下文不断裂
DEFAULT_CHUNK_OVERLAP: int = 80

# chunk 大小下限；过短的 chunk 检索噪声大，低于此值会合并到前一 chunk
MIN_CHUNK_SIZE: int = 20

# ── 文档加载 ──────────────────────────────────────────
# 优先使用的 PDF 解析后端: "pypdf" | "pymupdf"
PDF_BACKEND: str = "pypdf"

# 支持的文件扩展名（PDF / DOCX / TXT）
SUPPORTED_EXTENSIONS: set[str] = {".pdf", ".docx", ".txt"}

# ── 分层切分 ──────────────────────────────────────────
# 中文章节标题正则模式列表（按层级依次匹配）
#
# Level 1（章/节/条级）：
#   模式 1：第X章/第X节（第一章、第二节 …）
#   模式 2：第X条（第一条、第二条 …）
#   模式 3：中文数字序号 + 顿号（一、二、三 … 十二、…）
#   模式 4：阿拉伯数字序号 + 顿号/点号（1、2、3、 / 1. 2. …）
#
# Level 2（子条款级）：
#   模式 5：括号中文数字（（一）、（二）、(一)、(二) …）
#   模式 6：括号阿拉伯数字（（1）、（2）、(1)、(2) …）
SECTION_HEADER_PATTERNS: list[str] = [
    # ── Level 1：章/节/条级 ──
    r"第[一二三四五六七八九十百零]+[章节条]",
    r"[一二三四五六七八九十百零]+、",
    r"\d+[、.．]",   # 阿拉伯数字 + 顿号/点号（中文顿号后常无空格，如 "1、招聘原则"）
    # ── Level 2：子条款级 ──
    r"[（(][一二三四五六七八九十百零]+[）)]",
    r"[（(]\d+[）)]",
]

# 每条模式对应的层级编号，与 SECTION_HEADER_PATTERNS 一一对应
# 用于在切分时标记 chunk 的 section_level
SECTION_HEADER_LEVELS: list[int] = [1, 1, 1, 2, 2]

# 向后兼容：旧单正则配置项，内部自动取 PATTERNS 列表的拼接
SECTION_HEADER_PATTERN: str = "|".join(f"(?:{p})" for p in SECTION_HEADER_PATTERNS)

# 是否启用分层切分（按章节标题优先切分）
HIERARCHICAL_SPLIT_ENABLED: bool = True

# ── 向量化 / Embedding ────────────────────────────────
# Embedding 模型名称（兼容 OpenAI 接口的模型服务）
EMBEDDING_MODEL: str = "text-embedding-v3"

# OpenAI 兼容 API base URL（可通过环境变量 DASHSCOPE_API_BASE 覆盖）
EMBEDDING_API_BASE: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"

# 环境变量名
EMBEDDING_API_KEY_ENV: str = "DASHSCOPE_API_KEY"
EMBEDDING_API_BASE_ENV: str = "DASHSCOPE_API_BASE"

# 向量维度（text-embedding-v3 输出 1024 维）
EMBEDDING_DIM: int = 1024

# 单次批量嵌入最大文本数
EMBEDDING_BATCH_SIZE: int = 10

# ── ChromaDB 向量存储 ──────────────────────────────────
# 持久化目录
CHROMA_PERSIST_DIR: str = str(KNOWLEDGE_DIR.parent / "chroma_db")

# 默认集合名称
CHROMA_COLLECTION_NAME: str = "policy_knowledge"
