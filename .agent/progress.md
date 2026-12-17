# 项目进度交接

最后更新：2026-12-14

## 本轮完成：简历对应的三页面试项目文档

- 根据本次上传 PDF 的 SmartHire-Hub 项目段与当前源码，新增 `docs/project-interview-brief.md`：项目介绍、组件职责、四项简历亮点、8 个项目追问和 8 个技术栈追问，覆盖工具权限与确认、跨实例预约、异步恢复和 Redis。
- 区分上传简历已有表述与当前新增 Redis；注明手写参数校验、Java 规则评分、计算允许重做、缓存最终一致等边界。工程通过数、历史质量诊断和受控缓存性能各自说明范围，没有产生新业务测试或性能数据。
- 在仓库外 `/workspace/deliverables/` 输出三页 Word／PDF。已回读三种格式、核对 16 道问答与关键数字、检查页面排版；不包含上传简历的联系方式，不改业务代码，保留已有两个 CMD 换行差异。

## 本轮完成：当前版本面试复习网页

- 按业务源码基准 c42f993 更新 `docs/interview-guide.html`，统一为 18 章、72 道追问、6 个本地交互演练；补 Git 同步／本地运行章节，保留原学习进度标识。
- 更新项目介绍、MySQL／Redis／Worker 架构、数据模型、同步／异步上传和推荐的区别、追踪标识、七天阅读计划与待完善点。27 份内嵌代码片段逐行对照当前文件并刷新行号。
- 题库新增异步、Redis、质量评测与本地运行问题，纠正“没有异步队列”等过时答案；加入旧 Worker／新输入发布与缓存旧回填的教学模拟，明确不调用后端。
- 评测章节以当前 57 项 Java、189 项 Python＋14 子测试、异步 9/9、缓存 HTTP 8/8 为工程证据；分别保留历史 30/50 合成业务、71.43% 技能 F1 与 3/6 资源授权诊断的口径，没有将工程测试包装成真实模型或生产容量结论。
- 文档代码核对时记录 calculate() 仍调用看板失效的待收拢点，本轮不修改业务代码。
- 新增 `scripts/verify_interview_guide.py`；Chromium 验证桌面／390px 手机、筛选抽题、搜索、进度持久化、断网交互、打印与新旧演练，脚本错误为零，手机无横向溢出；验证结果保存在 `docs/evaluations/interview-guide-checks.json`。
- 本轮属于文档与页面交互更新，引用已保存业务与压力报告，未重跑并产生新的业务质量或性能数字。仅提交本轮相关文件，保留已有两个 CMD 换行差异。

## 本轮交付：GitHub 同步源码

- 用户希望通过 GitHub clone／pull 在本地同步。已核对 origin 为 fluttershy-hy/SmartHire-Hub，远程 main 仍为原始导入提交 5d06376。
- 将本会话完成的 Agent 权限与确认、跨实例排期、异步简历、Redis 读缓存、评测和本地运行文档整理为独立功能分支；个人环境文件、数据库密码与编译产物不进入提交。两个 CMD 文件仅换行变化，保留在工作区。
- 本地运行指南补充 Git 拉取后的显式 Maven 构建和后续 pull／重建／重启流程；Git 不同步数据库、Redis 运行数据或个人配置。

## 本轮完成：本地运行交付

- 新增 `backend/docker-compose.local.yml` 和 `backend/mysql-local.cnf`，在本机 13306／16380 提供专用 MySQL／Redis，首次自动初始化招聘业务表与演示账号。通过 client UTF-8 配置保证中文种子可读，SQL 和配置文件设置为容器可读。
- 新增 `docs/local-cache-demo.md`，给出 Windows PowerShell 分窗口启动、预编译 JAR、Agent 规则模式、前端、管理员缓存指标、Redis 停止／重连和保留数据的停止命令；附 macOS／Linux 命令差异。
- 用全新独立 Docker Compose 项目、全新数据库与预编译 JAR 实际验证：MySQL／Redis 健康，admin／hr 的公开演示账号可登录，中文岗位正确；每个读模型连续五次访问为一次回源、四次命中、零 Redis 异常。验证临时资源已清理。
- 本地下载包包含本轮源码、说明和当前后端 JAR，排除 `.env`、个人数据库配置、Git 元数据、运行日志及临时分析文件；无需从云环境复用任何凭据。PowerShell 命令按现有接口和配置核对，完整新库／后端流程在 Linux Docker 上验证。

## 本轮完成：招聘读并发与 Redis 缓存

- 用户要求为项目加入高并发与 Redis。新增 `backend/.../cache/`，为岗位列表与招聘看板实现 Redis Cache Aside；将看板全量评分对象读取改为单 SQL 聚合，响应结构兼容。
- 同 JVM CompletableFuture 合并同区域／版本请求，跨实例 SET NX PX 互斥重建；Lua 用 epoch＋持锁令牌校验回填和解锁。epoch 缺失生成新 UUID 并丢弃孤立 data，避免逐出后的版本复用。
- 岗位、候选人、评分、排期创建及异步简历入队／发布接入提交后失效；回滚不失效。缓存只读查询使用独立已提交事务，防止缓存外层 Agent 事务中的未提交写入。
- 默认 TTL 15～18 秒，Redis 命令／连接期限 250ms，失败短路 2 秒，本地回退 500ms，回源每实例最多 4 个并发，等待重建 750ms 后可返回 503。Redis 与数据库异常分开分类，SQL 超时不当作 Redis 故障重复回源。
- 新增管理员指标接口 `/api/system/recruitment-cache`、可选 `backend/docker-compose.cache.yml` 与配置示例；开发启动脚本已接入单独 Redis。缓存默认关闭，环境配置后可启用；开发环境已启用。
- 全量 Java 57/57 通过（新增 12 项 Redis 实库专项、5 项 MySQL＋Redis 业务集成）；前端与 Agent 189 项及 14 子测试通过。真实双 JVM 8/8 HTTP 并发与故障场景通过。
- `scripts/cache_evaluation/run.py` 创建 20,000 个合成候选人与评分、100 个岗位，以 20／50／100 并发分别关闭／开启缓存，每组持续发送 12 秒；12 组 218,482 次测量请求全部正确成功。缓存开启组无 Redis 异常、本地回退或数据库回源。
- 100 并发看板 P95：929.47→26.43ms，正确成功吞吐 161.88→6115.85 RPS；岗位列表 P95：152.92→84.14ms。100 请求冷读／过期重建各回源 1 次；停止 Redis 后 200 请求全部成功、两个实例合计回源 2 次，重启后恢复共享缓存。
- 最初 100ms Redis 期限在同机 CPU 竞争下触发误超时，混入回退路径；调整为 250ms 后用持续窗口复测，交付结果不使用混合路径的初测数据。
- 结果与口径：`docs/evaluations/recruitment-cache-results.json`、`docs/recruitment-cache.md`；复习网页新增 Redis 章节。简历 Word／PDF 增加具体缓存机制与受控实测，延续自然句式。

边界：以上为同机 4 CPU 配额、两 JVM、每实例 256MiB 堆的受控热读实验，不能作为生产容量；测量将 Tomcat／Hikari／回源上限设为 32，缓存 TTL 60 秒。缓存为 TTL 兜底的最终一致，提交后崩溃或 Redis 故障可丢失失效回调；没有 Outbox／CDC。资源预约决策继续使用数据库锁和事务。没有测真实模型、长时混合读写或 Redis 主从切换。

## 本轮完成：异步简历任务与简历表述

- 用户要求加入“可恢复的异步简历处理链路”。新增 `backend/.../resume/tasks/`、`ResumeTaskController`、`db/resume-tasks.sql`：MySQL 持久化队列、不可变输入／岗位快照、用户级提交幂等、候选人版本、SKIP LOCKED 抢占、租约续期与代数隔离、有界重试、最新版本手动重试、结果原子发布和尝试历史。
- 评分与推荐抽出纯计算方法供异步链路复用，业务公式未变。旧解析／评分／推荐写入口使用同一候选人版本锁，最新异步版本未发布时拒绝旧写入。并发测试发现 INSERT IGNORE 后升级行锁会死锁，已改为 ON DUPLICATE KEY UPDATE 直接获得排他锁；任务幂等记录采用相同处理。
- 上传页增加可选后台模式、服务端任务恢复、失败重试、新输入版本替换和成功版本重新处理；保留原同步入口。任务字段在退出登录时随用户状态清理。
- 新增 12 项真实 MySQL 集成测试、5 项计算／降级测试，17/17 通过。原有完整 Java 回归 39/39 通过后新增并发幂等用例，再次运行专项 17/17 通过。前端与 Agent 共 189 项及 14 个子测试通过；最后上传任务／退出登录定向 7 项通过。
- 两个独立 JVM 共用隔离 MySQL，通过受控 HTTP Agent 注入故障，9/9 场景通过：跨实例请求重放、SIGKILL 接管、SIGSTOP／CONT、版本替换、503 重试、400 停止及重复手动重试、重试耗尽、错误候选人响应、角色与任务归属。使用 3 秒租约，单次 SIGKILL 后接管发布约 5.68 秒。成功任务独立核对结果／档案／评分／推荐各一份。
- 结果：`docs/evaluations/resume-async-results.json`；设计、限制和复现命令：`docs/resume-async.md`；复习网页：`docs/interview-guide.html#resume-async`。简历副本已加入该能力与已验证证据，并输出一页 Word／PDF。
- 开发后端已更新为本轮构建，Agent 与前端保持可用。额外使用实际规则 Agent 完成一次上传→异步解析→评分→推荐→成功查询验收，parseSource=REMOTE（指调用远程规则服务，并非大模型）；验收用临时候选人和任务已清理。复习网页锚点与一页 PDF 回读检查通过。

边界：故障测试使用受控 HTTP Agent，不代表真实模型准确率；后台从文件文本提取之后开始。计算允许重做，只有有效租约、代数与最新输入版本可发布。没有阶段检查点、MQ、全局限流、生产容量压测或保留期清理。默认租约 30 秒、每实例并发 2、最大尝试 3 次；可重试解析失败在最后一次按配置本地降级。部署账号需能执行新增表的初始化 SQL。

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

- 2026-12-13 运行并扩展业务评测，结果见 docs/evaluations/2026-12-13/report.md：
  - Java 23 项、前端与 Agent 184 项及 14 子测试、原双实例 19 场景通过；RAG 24 项与 4 子测试通过，3 项在线向量测试缺少凭据跳过。
  - 新增 scripts/agent_evaluation/cases.jsonl、benchmark.py、resource_checks.py 与 README，包含 50 个冻结合成样本、独立数据库核对和 6 项资源安全检查。
  - 同一数据集、同一后端源码的两轮业务结果均为 30/50，通过项和失败类型一致。路由/响应 23/28，多轮排期 6/10，简历全部字段断言 1/12；技能 micro F1 71.43%，姓名/邮箱各 12/12。
  - 安全检查 3/6，通过合成数据复现员工读取他人请假详情、流程状态和审批历史的问题，需优先补资源归属校验。
  - 两轮共 1200 个计入延迟的请求均成功；并发 10 岗位列表 P95 40.90～50.80 ms、聊天报表 112.64～153.85 ms，属于同机小数据量短时测量。
  - 真实模型、真实招聘效果、OCR 和尚未实现的异步 Worker 恢复未评测。历史演示岗位存在编码异常，正式样本创建独立 UTF-8 岗位夹具避免误判。

- 2026-12-09 新增 docs/interview-guide.html，按当前源码整理后端面试复习内容：
  - 15 个章节、42 道追问，覆盖架构、数据模型、简历评分、工具确认、资源日期锁、权限、审批、RAG、审计和评测口径。
  - 提供评分计算、确认与重放、区间冲突及双实例锁顺序演示，支持搜索、章节掌握进度、随机抽题和打印。
  - 明确传统业务的事务/资源权限、后置超时和重试边界等待完善点，保留真实模型尚未评测的说明。
  - Chromium 验证桌面与手机交互、搜索、进度持久化和核心演练；页面为自包含离线文件。

- 2026-12-09 完成统一 Agent 工具执行、人工确认和可靠排期：
  - ToolExecutor 白名单、独立参数与当前角色校验、服务端对话状态、15 分钟不可变确认方案和重复确认结果复用。
  - 聊天、普通、v2 排期共用领域服务，采用 MySQL 资源日期锁、幂等记录和条件状态更新。
  - 新增独立审计连接池，记录 traceId/taskId/toolCallId、参数与结果摘要、耗时、分类降级和失败类型。
  - Streamlit 显示方案并显式确认。面试相关普通接口统一限定 HR/管理员。
  - docs/agent-execution.md 说明迁移、接口、权限和复现命令；scripts/agent_evaluation/run.py 启动双 JVM 执行业务回归；docs/agent-evaluation-results.json 保存本次结果。
  - 验证结果为后端 23/23（含 MySQL）、Python 184/184 与 14 个子测试、双实例 19/19 场景，重复预约 0；Chromium 排期确认操作通过。
  - 真实模型效果未评测，支持配置 EVALUATION_REAL_CLASSIFIER_URL 后单独运行。合成简历指标仅覆盖一个样本的四个字段及持久化返回一致性。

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
