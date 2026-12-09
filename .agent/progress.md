# 项目进度交接

最后更新：2026-12-09

## 2026-12-09：Agent 后端可靠性改造

- 新增可选的持久化异步简历任务：MySQL 任务表、用户级上传幂等键、任务查询、取消及失败重试。
- Worker 逐阶段领取租约，恢复已提交进度；模型计算在事务外完成，业务写入和阶段推进在带租约检查的行锁事务中提交。
- 分离简历解析、推荐解释的计算与持久化方法，保留现有同步上传和查询接口。
- 聊天招聘工具增加服务端角色限制，排期改为复用现有 InterviewScheduleService 的约束校验。
- Agent HTTP 调用增加连接/读取超时，并隐藏推荐调用的原始传输错误。
- 新增增量 SQL：`backend/db/migrations/V001__resume_processing_tasks.sql`。执行后开启 `resume.tasks.enabled=true`。
- 启用步骤、接口、故障演示、简历描述及尚未实现的边界见 `docs/backend-agent-reliability.md`。
- 验证：Maven 全量测试及随后新增的 HTTP 超时定向测试共收集 41 项，40 项通过、0 失败、0 错误；需外部 MySQL 的 1 项测试按默认配置跳过。
- 新增数据库测试使用 H2 MySQL 模式，覆盖并发提交、竞争领取、旧租约、任务取消、事务回滚、恢复和重试上限；没有将其当作真实 MySQL 验收。
- 本轮改动范围为 `backend/`、相关 `docs/` 和本进度记录。前端仍调用同步上传；通用工具注册、人工确认、会话持久化和多实例排期锁尚未实现。

## 当前重点

项目现在以招聘主线为主：

- 岗位 JD 管理。
- 简历接收和解析。
- 候选人评分和岗位匹配。
- 面试问题生成。
- 面试排期。
- 人才储备池和招聘看板。
- AI 招聘问答和企业制度问答。

请假、薪资、报销等内容还可以作为 A4 题目的配套演示，但不要让它们挤占招聘闭环。

## 最近完成

- 已按后端权限规则收紧招聘流程：只有 HR 和管理员可进入候选人评分、面试问题和排期；主管保留招聘看板查看权限，但不能访问候选人和简历操作。招聘看板接口也增加了 HR/主管/管理员的服务端角色校验。前端 132 项回归测试和后端 Maven 测试均已通过。
- 将 `.agent/` 下 6 份协作文档改成中文表达，并压缩掉明显的模板化、流水账式内容。
- 新增 `docs/feature-gap-import.md`，专门梳理导入功能缺口：
  - JD 导入链路：`frontend/pages/7_Job_JD.py` -> `POST /api/recruit/import` -> `recruit_job`。
  - 简历导入链路：`frontend/pages/4_File_Upload.py` -> `POST /api/resume/upload` -> 候选人、结构化档案、评分和推荐。
  - 记录了真实 MySQL 演示、数据库脚本分歧、RAG 上传/重建索引、重复导入和导入审计等剩余问题。
- RAG 检索做过一轮质量优化：
  - 增加问题焦点、标题证据、章节去重、列表型问题重排。
  - Ragas 六用例评估中，context precision 从 0.6574 提升到 0.9167。
  - faithfulness、context recall 和 source hit rate 保持 1.0000。
- RAG 质量门禁已经建立：
  - `rag/test_quality_gate.py` 覆盖空问题、超长问题、不支持的问题、非法文件、LLM 失败和临时 Chroma 更新/删除。
  - `scripts/verify_rag_coverage.ps1` 可生成覆盖率证据。
- 简历上传和岗位 JD 链路已经接到真实后端接口：
  - 岗位新增、修改、PDF/DOCX/TXT/MD 导入都会走数据库岗位表。
  - 简历上传会走后端单一处理管线，返回解析、评分和推荐结果。
  - 前端不再把写操作失败伪装成本地成功。
- 简历评分和面试问题链路做过增强：
  - 面试问题会尽量绑定简历中的项目、技能、实习和风险点。
  - 可选 LLM 生成必须保留分类、题数和简历证据；校验失败时回到本地规则题。
- 面试排期后端已补充约束逻辑：
  - 候选人、面试官、会议室冲突会被过滤。
  - 自动排期会考虑日期、面试官负载、候选人偏好、碎片时间和午休避让。
  - 已有定向测试覆盖缓冲时间、偏好时间和日排期上限。
- 前端招聘页面已经形成基本闭环：
  - 岗位 JD 管理。
  - 简历接收中心。
  - 评分与面试。
  - 人才储备池。
  - 招聘工作台。

## 正在进行

- JD/简历导入已有代码和定向回归，但还缺一次完整真实演示：启动 MySQL、Agent、Java 后端和 Streamlit 后，从页面导入文件并查询数据库。
- 面试问题 LLM 生成是可选能力。需要配置 `HR_AGENT_QUESTION_LLM_ENABLED=true`、`OPENAI_API_KEY`、`OPENAI_BASE_URL` 和 `HR_AGENT_QUESTION_MODEL` 后重启服务。
- RAG 目前可以读取本地 `rag/knowledge`，但还没有面向用户的文档上传和重建索引入口。
- 数据库初始化脚本有两套：`backend/db/hr_agent_mysql.sql` 和 `backend/database/hr-agent.sql`。演示前需要明确使用哪一套作为基准。

## 已知问题

- 当前环境里 `localhost:8081` 和 `localhost:8501` 不一定在监听，真实前后端联调需要重新启动。
- 本地 MySQL 需要正确的 `SPRING_DATASOURCE_PASSWORD` 和 `application.yml`。
- `backend/src/main/resources/` 目前主要是 `application-example.yml`，真实配置不能提交。
- `backend\mvnw.cmd spring-boot:run` 曾出现过 `Cannot start maven from wrapper`，必要时改用本机 Maven。
- 全局异常处理器曾把部分失败包装成 HTTP 200，只在 body 里写 `code` 400/500。前端要小心判断。
- Docker CLI 在当前环境不一定可用，所以 Compose 部署没有稳定验证。
- RAG PDF 相关依赖缺失时，`scripts/smoke_test.py` 可能失败。先确认 `pypdf`、`pymupdf` 等依赖。
- 全量前端测试曾有与当前任务无关的历史失败。做局部任务时先跑定向测试，再决定是否追全量。

## 最近可复现的检查命令

前端基础检查：

```powershell
.venv\Scripts\python.exe -m compileall -q frontend frontend\pages frontend\src
.venv\Scripts\python.exe -m unittest frontend.tests.test_frontend_ci
```

岗位 JD 和评分相关定向检查：

```powershell
.venv\Scripts\python.exe -m unittest frontend.tests.test_frontend_ci.FrontendCITest.test_backend_job_jd_api_uses_database_create_update_and_import_contracts frontend.tests.test_frontend_ci.FrontendCITest.test_job_jd_and_scoring_pages_use_database_jobs frontend.tests.test_frontend_ci.FrontendCITest.test_workflows_page_queries_selected_database_job_candidates frontend.tests.test_frontend_ci.FrontendCITest.test_workflows_page_handles_backend_candidate_not_in_local_demo_data
```

后端导入和简历管线：

```powershell
cd backend
mvn -q -Dtest=RecruitServiceTests,ResumeIngestionServiceTests,ResumeAgentServiceIntegrationTests test
```

RAG 检查：

```powershell
.venv\Scripts\python.exe -m unittest rag.test_quality_gate rag.test_rag
```

完整本地启动：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_all_local.ps1
```

## 下次建议从这里开始

1. 先确认当前任务归属：前端、后端、Agent/RAG、文档，别跨边界顺手改。
2. 如果要做导入验收，先统一数据库脚本，再启动 MySQL、Agent、后端和前端。
3. 从 HR 登录开始演示：导入 JD -> 上传简历 -> 查看评分 -> 生成面试问题 -> 自动排期 -> 看招聘工作台。
4. 把成功和失败的联调记录补到 `docs/integration_checklist.md` 或对应专题文档。
5. 结束前把本文件的“最近完成 / 正在进行 / 已知问题 / 检查命令”更新到最新。

## 给新会话的提示

```text
请先阅读 .agent/AGENTS.md、.agent/architecture.md、.agent/conventions.md 和 .agent/progress.md。
确认这次任务的目录边界后再改文件。
不要替其他成员改业务代码。
完成后运行相关验证命令，并更新 .agent/progress.md。
```
