# Sprint 2 RAG 测试覆盖率与边界场景报告

> 验证日期：2026-07-15  
> 质量门禁：RAG 核心函数单元测试覆盖率不低于 60%，至少覆盖 3 个边界场景

## 覆盖范围

- `rag/loader.py`：PDF、DOCX、TXT 加载和目录批量加载；
- `rag/splitter.py`：中文章节切分、扁平切分和参数校验；
- `rag/vector_store.py`：Embedding 封装、本地检索、Chroma 索引更新与查询；
- `rag/retriever.py`：问题校验、召回、重排、证据过滤和生成降级。

测试使用临时 Chroma 目录和假 Embedding，不调用真实 DashScope 或 LLM API，也不修改 `rag/chroma_db/` 中的本地索引。

## 验证结果

| 核心模块 | 覆盖率 |
|---|---:|
| `rag/loader.py` | 60% |
| `rag/retriever.py` | 91% |
| `rag/splitter.py` | 78% |
| `rag/vector_store.py` | 77% |
| **核心模块合计** | **79%** |

测试结果：18 个测试通过，另有 4 个 `subTest` 场景通过。核心模块合计覆盖率 79%，达到不低于 60% 的 Sprint 2 门禁要求。

## 已覆盖的边界场景

| 编号 | 边界场景 | 预期处理 | 自动化测试 |
|---|---|---|---|
| B1 | 空字符串或全空白问题 | 不进入检索和模型调用，返回“问题不能为空” | `test_empty_question_is_rejected_without_retrieval` |
| B2 | 超过 2000 字符的问题 | 不消耗外部模型资源，返回问题过长提示 | `test_oversized_question_is_rejected_without_retrieval` |
| B3 | 知识库外的列表问题“培训有哪些类型？” | 不引用考勤或招聘文档，安全拒答 | `test_unsupported_list_question_does_not_quote_unrelated_documents` |
| B4 | 文件不存在或格式不支持 | 抛出 RAG 领域异常，不产生不完整文档 | `test_loader_rejects_missing_and_unsupported_files` |
| B5 | 非法切块参数 | 拒绝零长度、负重叠和重叠不小于块长度的配置 | `test_splitter_rejects_invalid_sizes` |
| B6 | LLM 请求超时 | 不把上游异常作为答案返回，允许片段式降级 | `test_llm_failure_falls_back_without_exposing_exception` |
| B7 | 文档内容版本变化 | 临时 Chroma 索引替换旧 Chunk，并支持来源删除 | `test_vector_store_build_search_update_and_delete_offline` |

## 复现命令

安装开发依赖：

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

执行 RAG 质量门禁：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_rag_coverage.ps1
```

脚本会自动关闭真实外部模型调用，并生成：

- `coverage-rag.xml`：机器可读覆盖率报告；
- `htmlcov-rag/index.html`：可截图的 HTML 明细报告。

`.coveragerc-rag` 中设置了 `fail_under = 60`，覆盖率低于 60% 时命令会返回失败状态，不能通过质量门禁。

## 本次边界修复

- `answer_policy_question()` 增加空问题校验；
- 增加 2000 字符的问题长度上限；
- 列表型问题不再无条件绕过主题证据过滤，仅对有明确假期主题的列表问题保留分类聚合。

## 已知提示

本次运行出现 Chroma 第三方库的弃用警告，以及当前工作区 `.pytest_cache` 无法创建的缓存警告；二者均未影响测试结果、覆盖率统计或项目文件。
