# 导入功能缺口专项报告（feature-gap-import）

日期：2026-07-17  
范围：岗位 JD 导入、候选人简历导入、RAG 知识文档导入、数据库/演示数据导入。

## 1. 结论摘要

项目的导入能力已经从早期“前端占位”推进到招聘主线的可编码闭环：

- 岗位 JD 导入已经具备前端批量上传、后端文本抽取、字段解析和 `recruit_job` 写入链路。
- 简历导入已经具备前端批量上传、真实岗位 ID 绑定、后端事务化解析/评分/推荐结果回传链路。
- RAG 知识库具备本地文件加载、切分、检索和内容哈希增量更新能力。
- 数据库初始化脚本和演示数据脚本已经覆盖岗位、候选人、评分、推荐和面试演示数据。

但导入功能仍不能直接标记为“验收闭环完成”。主要缺口是：真实 MySQL/后端/前端/Agent 联调证据不足；数据库脚本存在版本分歧；RAG 缺少用户可触发的上传和重建索引入口；后端导入缺少与前端一致的大小限制、导入审计、重复处理策略和完整端到端证据。

## 2. 浏览范围

| 区域 | 已查看内容 | 与导入相关的判断 |
| --- | --- | --- |
| `.agent/` | `AGENTS.md`、`architecture.md`、`conventions.md`、`progress.md`、`decisions.md`、`resume-agent-constraints.md` | 当前主线是招聘；后端拥有评分和持久化，Agent 只解析/解释；完成后需更新进度记录。 |
| `frontend/` | `pages/7_Job_JD.py`、`pages/4_File_Upload.py`、`src/jobs_api.py`、`src/resume_api.py`、`src/api.py`、`src/cached_api.py`、`src/api_client.py`、前端测试 | JD 和简历导入已接真实后端接口；前端做了 token、文件类型、大小、批量顺序、缓存刷新和友好错误处理。 |
| `backend/` | `RecruitController`、`RecruitServiceImpl`、`ResumeUploadController`、`ResumeIngestionService`、`ResumeDocumentTextExtractor`、鉴权过滤器、异常处理器、相关测试 | JD 导入和简历导入已有服务层实现；招聘/简历接口需要 HR/Admin token；异常 HTTP 状态仍以 body `code` 为主。 |
| `agent_workflow/` | `backend/agent/api.py`、简历 Agent 约束 | Agent 提供简历解析、解释和政策问答接口；没有 RAG 文档上传或重建索引接口。 |
| `rag/` | `loader.py`、`vector_store.py`、`retriever.py`、质量门禁文档 | 本地文件加载和检索可用；运行中修改知识文档后缺少显式刷新入口。 |
| `backend/db`、`backend/database` | `hr_agent_mysql.sql`、`hr-agent.sql`、演示 seed 脚本 | 两套 SQL 的字段类型和约束不完全一致，导入演示前需要指定唯一基准脚本。 |
| `docs/`、`README.md` | 项目说明、联调清单、旧 gap 报告、前端 README、RAG 报告 | 旧报告中“上传未接入”已部分过期，需要用本专项报告替代导入部分的最新结论。 |

## 3. 当前导入链路

### 3.1 岗位 JD 导入

```text
frontend/pages/7_Job_JD.py
  -> frontend/src/jobs_api.py::import_backend_job_jd()
  -> POST /api/recruit/import
  -> RecruitController.importRecruitJob()
  -> RecruitServiceImpl.importRecruitJob()
  -> recruit_job
```

已具备：

- 前端支持 PDF、DOCX、TXT、MD 多文件选择。
- 前端上传前校验 token、空文件和 25MB 大小限制。
- 前端保存最近一次批量导入结果，成功和失败混合时不会丢失失败信息。
- 后端支持 PDFBox 读取 PDF、读取 DOCX 中 `word/document.xml`、UTF-8 读取 TXT/MD。
- 后端提取岗位名称、必备技能和加分技能，并写入 `recruit_job`。
- 前端回归测试覆盖 `/api/recruit/create`、`/api/recruit/{jobId}`、`/api/recruit/import` 合同。
- 后端 `RecruitServiceTests` 覆盖 TXT JD 导入和岗位更新。

剩余缺口：

- P0：缺少真实启动 MySQL、Java 后端、Streamlit 后，从页面上传文件并查询数据库的验收证据。
- P0：`backend/db/hr_agent_mysql.sql` 使用 JSON 字段和唯一约束，`backend/database/hr-agent.sql` dump 使用 text 字段且约束较弱；README 又推荐导入 `backend/database/hr-agent.sql`。演示前必须明确唯一基准。
- P1：后端没有与前端一致的显式 25MB 校验；如果后端被 Swagger、脚本或其他客户端直接调用，大小限制依赖外层配置。
- P1：技能抽取依赖“必备技能/加分技能”等标题同行文本，多行 JD、表格 JD、无标题 JD 的提取质量有限。
- P1：重复岗位标题的策略不统一。若数据库有唯一约束会报错；若使用旧 dump 则可能写入重复岗位。
- P2：没有导入审计表、文件哈希、导入批次号或原文件保存路径，难以追踪某个岗位来自哪份文件。

### 3.2 简历导入

```text
frontend/pages/4_File_Upload.py
  -> frontend/src/resume_api.py::upload_resume_batch()
  -> POST /api/resume/upload
  -> ResumeUploadController.upload()
  -> ResumeIngestionService.ingest()
  -> candidate / resume_profile / resume_score / resume_recommendation
```

已具备：

- 前端只允许 HR 进入简历接收中心。
- 上传前必须选择真实数据库岗位，传递真实 `jobId`，不再退回本地示例岗位。
- 前端支持 PDF、DOCX、TXT、MD，限制单文件 25MB，并限制一次上传数量。
- 批量上传并发数限制为 3，保留文件顺序；遇到认证失败会停止继续调度。
- 后端 `ResumeIngestionService.ingest()` 在一个事务内完成候选人创建、简历解析、评分、推荐理由生成和结构化结果回传。
- 后端 `ResumeDocumentTextExtractor` 支持 PDF、DOCX、TXT、MD 文本抽取，并支持 UTF-8/GB18030 文本降级。
- `ResumeIngestionServiceTests` 覆盖持久化解析、评分、推荐结果回传和 reprocess。

剩余缺口：

- P0：缺少真实页面上传简历后，在评分页、人才储备池、面试问题和排期页看到同一 `candidateId`/`jobId` 的完整演示证据。
- P1：后端控制器没有显式大小限制和上传数量限制；直接调用后端时与前端限制不完全一致。
- P1：`sourceChannel`、`receiver` 只在上传响应中返回，没有落到候选人表或导入记录表，后续无法按来源追踪。
- P1：原始文件没有保存为可审计路径，`resume_file_url` 当前主要保存文件名。
- P1：没有候选人去重策略。同一简历重复上传会创建新的候选人记录，当前前端展示层按姓名保留最新记录，但数据库历史记录仍会增长。
- P2：缺少批量导入批次对象。现在每份简历是独立后端请求，失败汇总只保存在前端会话内。

### 3.3 RAG 知识文档导入

```text
rag/knowledge/*
  -> rag.loader.load_directory()
  -> rag.splitter.PolicySplitter
  -> rag.vector_store.VectorStore / InMemoryVectorStore
  -> rag.retriever.answer_policy_question()
```

已具备：

- `rag.loader` 支持 PDF、DOCX、TXT 的本地加载，并记录来源、文件后缀、内容长度和 `document_hash`。
- `rag.vector_store` 支持 ChromaDB 向量索引、内存词法检索兜底、同源文档内容变化后的替换更新。
- `rag.retriever` 已接入政策问答，返回答案、来源文件、片段和检索模式。
- RAG 质量门禁和 Ragas 评估文档已经覆盖部分检索质量场景。

剩余缺口：

- P1：没有前端制度文档上传页面，也没有 `POST /api/files/upload` 或 `POST /agent/rag/reindex`。
- P1：`get_policy_retriever()` 使用缓存，运行期间新增或修改 `rag/knowledge` 文件后不会由用户显式触发刷新。
- P1：删除知识文件后的旧索引清理依赖强制重建或手工 reset，缺少端到端“删除后不可检索”的验收。
- P2：RAG 文档导入没有权限、文件类型大小、导入审计和失败明细展示。

### 3.4 数据库和演示数据导入

已具备：

- `backend/db/hr_agent_mysql.sql` 是当前更完整的初始化脚本，包含招聘主线表、JSON 字段、外键、唯一键和演示基础数据。
- `backend/database/seed_demo_candidates.sql` 可为每个岗位补足演示候选人、档案、评分和推荐。
- `backend/database/seed_demo_interview_data.sql` 可补齐面试官、会议室、可用时间和面试排期演示数据。

剩余缺口：

- P0：项目文档同时出现 `backend/db/hr_agent_mysql.sql` 和 `backend/database/hr-agent.sql` 两套入口，导入前容易选错。
- P1：旧 dump 中部分字段为 `text`，新初始化脚本使用 MySQL `JSON`，直接切换可能影响 JSON 校验、约束和演示数据行为。
- P1：需要把“导入数据库 + seed 数据 + 启动服务 + 页面验证”的命令串成一份可复现验收脚本或 runbook。

## 4. 优先级建议

### P0：先补验收闭环证据

1. 统一数据库初始化入口，建议以 `backend/db/hr_agent_mysql.sql` 作为当前主流程基准，并同步 README 中的导入说明。
2. 启动 MySQL、Agent、Java 后端和 Streamlit，完成一次真实 HR 登录。
3. 在岗位 JD 页面导入 TXT/PDF/DOCX 至少各一份，确认岗位列表和数据库 `recruit_job` 同步更新。
4. 在简历接收中心选择新岗位上传简历，确认候选人、结构化档案、评分和推荐落库。
5. 在评分与面试、人才储备池、工作台页面确认新候选人和新岗位贯通。

### P1：补后端边界和 RAG 导入入口

1. 后端补充上传大小限制、文件类型错误消息和重复岗位处理策略。
2. 增加导入记录或至少保存 `sourceChannel`、`receiver`、原始文件名、文件 hash、导入时间。
3. 为 RAG 增加受控上传和重建索引入口，至少支持管理员上传制度文档后清空缓存并重建索引。
4. 为 RAG 增加“新增、更新、删除文件”的端到端测试。

### P2：补可审计性和批量体验

1. 建立导入批次号，页面可查看每个批次的成功、失败、跳过和重复项。
2. 支持下载导入结果 CSV。
3. 为 JD 和简历导入增加导入前预览或解析结果确认。
4. 增加导入操作日志，便于答辩时说明敏感数据处理边界。

## 5. 验收命令建议

前端静态与定向回归：

```powershell
.venv\Scripts\python.exe -m compileall -q frontend frontend\pages frontend\src
.venv\Scripts\python.exe -m unittest frontend.tests.test_frontend_ci.FrontendCITest.test_backend_job_jd_api_uses_database_create_update_and_import_contracts frontend.tests.test_frontend_ci.FrontendCITest.test_job_jd_page_uses_cached_refresh_and_table_filters frontend.tests.test_frontend_ci.FrontendCITest.test_upload_resume_uses_single_backend_pipeline frontend.tests.test_frontend_ci.FrontendCITest.test_resume_upload_batch_limits_concurrency_and_preserves_file_order frontend.tests.test_frontend_ci.FrontendCITest.test_resume_upload_batch_stops_scheduling_after_authentication_failure frontend.tests.test_frontend_ci.FrontendCITest.test_upload_page_requires_real_backend_job
```

后端定向回归：

```powershell
cd backend
mvn -q -Dtest=RecruitServiceTests,ResumeIngestionServiceTests test
```

RAG 导入/检索基础回归：

```powershell
.venv\Scripts\python.exe -m unittest rag.test_quality_gate rag.test_rag
```

真实联调验收：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_all_local.ps1
```

手工检查：

- 登录 HR 账号。
- 岗位 JD 管理页导入 `txt`、`pdf`、`docx`、`md` 各一份。
- 简历接收中心选择导入岗位，上传 2 份简历。
- 在数据库执行：

```sql
SELECT id, job_title, JSON_LENGTH(required_skills) AS required_count FROM recruit_job ORDER BY id DESC LIMIT 5;
SELECT id, name, job_id, resume_file_url FROM candidate ORDER BY id DESC LIMIT 5;
SELECT candidate_id, final_score, screening_status FROM resume_score ORDER BY id DESC LIMIT 5;
SELECT candidate_id, recommendation_reason FROM resume_recommendation ORDER BY id DESC LIMIT 5;
```

如果使用旧 dump 的 text 字段而非 JSON 字段，第一条 SQL 需要改成普通字段查看。这个差异本身就是需要统一的 P0 风险。

## 6. 完成定义

导入功能可标记为完成时，应同时满足：

- 岗位 JD 导入、简历导入和至少一次 RAG 知识文档更新都有可复现命令或页面步骤。
- 写操作失败不会生成本地成功记录，也不会误导用户认为数据库已写入。
- 前端、后端和数据库使用同一套字段和同一份初始化脚本。
- 导入后的岗位和候选人能进入评分、面试问题、面试排期、人才储备池和招聘工作台。
- 自动化测试覆盖正常导入、空文件、非法类型、超大文件、认证失败、部分失败和重复导入。
- 验收材料中包含命令输出、页面截图或数据库查询结果。
