# Agent 后端可靠性改造

本轮新增可恢复的简历处理任务，并统一聊天排期的权限与领域服务入口。
Java 后端继续负责最终评分和业务持久化，Python Agent 负责解析及解释。
Codex 用于本轮开发和代码审阅；项目运行时沿用现有 Agent HTTP 接口。

## 已实现

- MySQL 持久化任务队列，阶段为 `CREATE_CANDIDATE → PARSE → SCORE → EXPLAIN → COMPLETE`。
- 以登录用户和 `Idempotency-Key` 唯一约束处理重复提交；同一键对应不同输入返回 HTTP 409。
- 每阶段独立领取租约，使用随机令牌区分执行批次；进程退出后，其他 Worker 可在租约到期后接管。
- 模型请求在事务外执行，结果落库前锁定任务行并检查租约。业务写入和阶段推进在同一事务中提交。
- 取消会使原租约失效；已经发出的 HTTP 请求可能继续运行，但迟到结果不会落库。
- 暂时性数据库故障、网络故障及 HTTP 429/5xx 使用有上限的指数退避。其他失败进入人工重试。
- 默认每阶段最多领取 3 次，进程反复退出也会消耗尝试次数。手动重试从失败阶段开始。
- 日志记录任务 ID、阶段、耗时及失败类型，不记录简历原文、模型输入和租约令牌。
- Agent HTTP 连接和读取超时默认分别为 2 秒、20 秒，可配置。
- 聊天中的候选人、简历和排期工具限制为 HR/管理员；主管可查看招聘报表。
- 聊天排期复用 `InterviewScheduleService.createSchedule()`，使用现有可用时间、冲突及缓冲校验。

解析和解释沿用已有降级策略：Agent 不可用时可生成本地规则结果。
因此模型服务故障不必然使任务失败；任务成功也不表示使用了在线模型。

## 启用

1. 初始化现有业务表。推荐以 `backend/db/hr_agent_mysql.sql` 为基准。
2. 在同一数据库手动执行 `backend/db/migrations/V001__resume_processing_tasks.sql`。
   这是增量 SQL，不会删除现有表；当前项目没有配置自动迁移工具。
3. 在运行配置中设置 `resume.tasks.enabled=true`，或设置环境变量 `RESUME_TASKS_ENABLED=true`。
4. 启动 Java 后端，使用 HR 或管理员账号登录后通过 Swagger 调用新增接口。

默认关闭异步功能，避免已有数据库尚未升级时后台任务报错。
原有 `POST /api/resume/upload` 和重新处理接口保持兼容，前端页面仍使用同步链路。
同步链路的外层事务也保留；新任务接口采用短事务。

## API

所有响应保留 `{code, message, data}` 结构。

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| POST | `/api/resume/tasks` | multipart 上传，返回 HTTP 202 和 `taskId` |
| GET | `/api/resume/tasks/{taskId}` | 查询当前阶段、状态和完成结果 |
| POST | `/api/resume/tasks/{taskId}/cancel` | 取消未完成任务 |
| POST | `/api/resume/tasks/{taskId}/retry` | 显式重试失败任务 |

上传必须提供：Bearer Token、`Idempotency-Key` 请求头、`file` 和 `jobId`。
可选字段为 `sourceChannel`、`receiver`。任务只允许创建者或管理员访问。
异步上传默认上限 5 MiB；同时确保 Spring multipart 大小配置允许所需大小。

```sh
curl -X POST http://localhost:8081/api/resume/tasks \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Idempotency-Key: resume-demo-001' \
  -F 'jobId=2' \
  -F 'file=@data/demo_resumes/high_score_java_backend_demo.txt'
```

相同用户、键、文件字节和元数据会返回同一个任务；更换文件或元数据应更换键。
终态任务的重复提交仍返回原任务，不会自动重启。失败任务可调用 retry；取消后要重新提交则使用新键。
文档读取和文本提取在提交阶段完成；接收成功后，候选人创建、解析、评分和解释在后台执行。

完成响应的 `data.result` 复用现有上传结果结构，包含 `parsedResume`、`scoreResult` 和 `recommendationResult`。
查询响应不包含简历原文、幂等键及租约令牌。尚未完成的任务 `result` 为 null。

## 配置与运行语义

配置示例见 `backend/src/main/resources/application-example.yml` 的 `resume.tasks` 和 `agent.http`。

- `batch-size`：一次轮询最多尝试的任务数，默认 4。
- `poll-delay-ms`：本轮处理完成到下次轮询的间隔，默认 1000ms。
- `lease-seconds`：阶段执行租约，默认 90 秒，应大于预期模型调用和处理时间。
- `max-attempts`：每阶段的最大自动尝试次数，默认 3。
- `retry-base-seconds` / `max-retry-seconds`：退避下限和上限，默认 2 / 60 秒。

每个应用实例的 Worker 串行处理领取的阶段。多个实例可共享任务表，由条件更新竞争领取。
任务状态和租约时间以数据库时钟为准。远程计算可能重复发生，业务写入由任务行锁与租约令牌约束。
这不是跨外部系统的 exactly-once 保证，工具有外部副作用时仍需目标系统支持幂等。

## 演示与验证

1. 重复上传同一个键，确认任务 ID 相同且候选人没有重复创建。
2. 创建任务后停掉 Worker，重启后观察从已提交阶段继续执行；运行中退出需等待租约到期。
3. 解析执行中取消任务，确认不会保存迟到的解析结果。
4. 使用员工 Token 调用聊天招聘工具，验证 HTTP 403；伪造请求体中的管理员角色也不能绕过。
5. 将面试时间设在面试官可用时间之外，聊天排期应通过领域服务拒绝。

```sh
cd backend
sh ./mvnw test
```

`ResumeTaskIntegrationTests` 使用 H2 MySQL 模式，运行真实 SQL、事务和业务持久化；
覆盖并发提交、竞争领取、旧租约、取消、退避、重启恢复、重试上限和回滚。
测试用 H2 表结构与 MySQL 增量 SQL 分开存放，避免把 H2 通过误认为真实 MySQL 验收。
已有真实 MySQL 管线测试仍需 `RUN_MYSQL_INTEGRATION_TESTS=true` 和独立测试数据库。

## 当前边界与后续工作

- 前端尚未切换为任务轮询，当前通过新增 API 或 Swagger 演示异步能力。
- 当前任务表保存最新状态，历史阶段耗时在日志中；尚未接入 OpenTelemetry 或持久化事件表。
- 未实现服务端会话记忆、排期人工确认或完整通用工具注册表。
- 排期仍使用原有进程内锁；本轮统一入口，没有实现多实例排期资源锁。
- 任务数据包含简历文本和结果，部署时应与候选人数据采用一致的访问和保留策略。
- 处理中的岗位配置变更尚未做版本快照。后续可增加输入版本、模型版本和评分策略版本，以支持结果复现。

## 可用于简历的描述

> 基于 MySQL 持久化任务表改造简历处理后端，以阶段状态、租约令牌和事务内结果提交实现断点恢复、取消及重复提交控制；将 Agent 远程计算与数据库写入分离，并通过并发和故障注入测试验证关键执行语义。

> 收敛聊天工具的服务端角色校验与排期执行入口，复用领域约束，并为跨服务 Agent 请求配置超时，避免聊天链路绕过已有业务检查。

描述不包含未经测量的吞吐量、延迟改善比例或线上运行规模。
