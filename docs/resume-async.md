# 可恢复的异步简历处理链路

解决的问题：同步上传把文本提取、远程解析、评分和推荐串在一个请求中。请求断开后，用户难以判断处理是否完成；进程退出后缺少接管依据；重复提交和新旧简历并发处理可能造成重复候选人或旧结果覆盖新输入。

本次新增 MySQL 持久化任务队列。文件文本提取后，候选人、不可变输入快照、任务和版本号在短事务中一起保存；返回 HTTP 202。Worker 在事务外调用解析和推荐服务，使用 Java 原有规则算分，最后在短事务内发布全部结果。旧的同步 API 保留，上传页可选择“后台处理”。

## 状态与数据

```mermaid
stateDiagram-v2
    [*] --> PENDING: 保存输入与任务
    PENDING --> RUNNING: 抢占并增加 generation
    RUNNING --> SUCCEEDED: 持有有效租约且仍为最新版本
    RUNNING --> RETRY_WAIT: 可重试失败且未达上限
    RETRY_WAIT --> RUNNING: 退避结束
    RUNNING --> RUNNING: 租约过期后被接管
    RUNNING --> FAILED: 不可重试或次数耗尽
    FAILED --> PENDING: 手动重试最新版本
    PENDING --> SUPERSEDED: 提交新版本
    RETRY_WAIT --> SUPERSEDED: 提交新版本
    RUNNING --> SUPERSEDED: 提交新版本
```

| 表 | 保存内容 | 核心约束 |
| --- | --- | --- |
| `resume_candidate_state` | 最新请求版本、已发布版本 | 候选人主键，也作为稳定行锁 |
| `resume_processing_task` | 输入快照、状态、租约、重试时间、错误类别 | 用户＋幂等键唯一；候选人＋版本唯一 |
| `resume_processing_result` | 每版完整结果快照 | 候选人＋版本主键；taskId 唯一 |
| `resume_task_attempt` | 每次尝试的代数、Worker、状态、时间 | taskId＋generation 主键 |

`CREATING` 只在提交事务内部使用，成功提交后为 PENDING，失败则整体回滚。任务和历史结果中包含招聘业务数据，属于受权限保护的业务记录；应用日志只记录 taskId、generation、attempt 和异常类别，不记录简历正文或联系方式。

## 为什么重启后能恢复

Worker 使用 `FOR UPDATE SKIP LOCKED` 领取一个就绪任务，提交 RUNNING、leaseOwner、leaseUntil、attempt 和 generation 后才开始网络调用。其他实例跳过正在锁定的记录。租约以数据库时间为准，Worker 每隔租约时长的三分之一续租。

进程崩溃后续租停止。其他实例看到过期租约便可重新领取，generation 增加。达到最大尝试次数的过期任务会被标记失败，不再无限接管。

发布时先锁候选人版本记录，再锁任务；必须同时满足：

1. 状态仍为 RUNNING。
2. leaseOwner 和 generation 与当前尝试一致。
3. 租约在取得发布锁时有效。
4. 任务版本仍是候选人的最新请求版本。

检查、候选人更新、档案／评分／推荐保存、历史结果插入、publishedVersion 和任务成功状态更新，在同一事务内完成。任何一步失败全部回滚。已进入发布事务的任务行锁也阻止其他 Worker 同时接管该记录。

这允许故障后的重复计算，约束的是数据库结果发布；外部模型请求仍可能被调用多次，不能表述为所有步骤“恰好执行一次”。

## 幂等和版本解决不同的问题

同一用户以相同幂等键、相同参数重复提交，返回原 taskId 和 candidateId。相同键但文件哈希、岗位、候选人或来源参数不同则拒绝。前端对同一文件和上传参数生成稳定键，便于超时后重传；调用方也可主动传入键。

更新简历时显式携带 candidateId，后端校验岗位绑定并分配下一版本，旧的未完成任务变为 SUPERSEDED。已成功的历史结果不修改。更换输入会清理缺失的旧联系方式，避免把上一版本的电话或邮箱误留到新版本。

每个任务也保存提交时的岗位 JD 快照；处理中修改岗位不会改变该任务的评分输入，需要重新提交处理以使用新的 JD。

普通解析、评分、推荐写入口也获取同一候选人版本锁。最新异步版本尚未发布时，旧写入口返回明确提示，避免绕过任务版本保护。异步计算复用抽出的纯评分和推荐生成方法，不在计算阶段修改业务表。

## 重试、降级与边界

连接／读取异常、HTTP 429／5xx 和瞬时数据库异常属于可重试错误；默认最多 3 次，指数退避加抖动，上限约一分钟。HTTP 4xx（429 除外）、候选人 ID 不匹配等错误直接失败。

默认仅在最后一次远程解析仍发生可重试异常时使用本地解析，并以 `parseSource=LOCAL_FALLBACK` 记录来源。关闭降级后，次数耗尽为 FAILED。解释生成沿用既有推荐服务的本地兜底。当前 parseSource 只表示解析来源，不表示解释或真实大模型的来源。

默认每实例并发 2、租约 30 秒、轮询 1 秒、执行期限 120 秒。HTTP 连接／读取超时为 2／5 秒。线程中断是协作式取消，不能承诺瞬间终止所有外部调用；租约和代数校验负责阻止过期尝试发布。

当前任务是整个“解析→评分→推荐→发布”的重试单元，失败后可能重复前面的远程计算。尚未拆分阶段检查点，也没有接入 MQ、全局限流、任务保留期清理或生产容量压测。对当前项目先复用 MySQL，可减少组件；更高吞吐时应根据任务积压、扫描开销和外部调用配额再决定队列演进。

## API 与演示

接口保持 `{code,message,data}` 响应格式，业务异常还需检查 body.code。所有接口从认证身份读取当前用户，处理任务要求 HR／管理员；任务详情和重试要求任务所有者或管理员，列表只返回本人最近 50 项。

| 方法与路径 | 输入与行为 |
| --- | --- |
| `POST /api/resume/tasks` | multipart：file、jobId；可选 candidateId、idempotencyKey、sourceChannel、receiver；202 返回任务 |
| `GET /api/resume/tasks` | 读取本人最近任务摘要 |
| `GET /api/resume/tasks/{taskId}` | 任务、尝试历史、是否当前版本；成功时包含该版本结果 |
| `POST /api/resume/tasks/{taskId}/retry` | 仅最新 FAILED 版本重置重试预算；重复请求不重复重置进行中的任务 |
| `POST /api/resume/tasks/reprocess/{candidateId}` | JSON：idempotencyKey；以最新保存的输入快照创建新版本 |

登录 HR → 简历接收 → 打开“后台处理，可离开页面后继续” → 选择岗位上传 → 下方查看进度。离开后返回可从服务端恢复任务列表。失败任务可重试；成功任务显示结构化结果，最新成功版本可重新处理。更新已有候选人时，在“本次简历归属”选择对应候选人，每次上传一份。原文件文本提取仍在上传请求中完成；后台任务从持久化后的文本快照开始。

建表脚本：`backend/src/main/resources/db/resume-tasks.sql`，启动自动执行，部署账号需要对应建表权限。已有业务表不改结构。可通过 `resume.tasks.worker-enabled=false` 禁用本实例 Worker，保留提交与查询能力。

## 可复现验证

在专用、可丢弃的 MySQL 数据库初始化 `backend/db/hr_agent_mysql.sql`，通过环境变量设置 `SPRING_DATASOURCE_URL`、`SPRING_DATASOURCE_USERNAME`、`SPRING_DATASOURCE_PASSWORD`，不要使用生产库。

```bash
RUN_MYSQL_INTEGRATION_TESTS=true ./mvnw test
```

上面的命令在 backend 目录运行。`ResumeTasksMysqlIntegrationTests` 使用真实提交事务并关闭 Worker，验证租约／版本／权限／事务回滚；`ResumeComputationTests` 验证重试分类、降级条件与计算职责。

```bash
./mvnw package org.springframework.boot:spring-boot-maven-plugin:3.2.5:repackage
```

打包后回到仓库根目录执行：

```bash
ASYNC_EVALUATION_DISPOSABLE=true EVALUATION_CONTAINER=<专用MySQL容器名> \
python scripts/agent_evaluation/async_recovery.py
```

脚本启动两个独立 JVM 和一个受控 HTTP Agent，验证 SIGKILL、SIGSTOP／CONT、租约接管、版本替换、503 重试、400 停止和手动重试、错误候选人响应、角色与归属限制。每个成功任务独立查询数据库核对结果、档案、评分、推荐行数。原始日志和结果默认写入临时目录，可用 ASYNC_EVALUATION_OUTPUT 调整。

本轮结果保存在 [resume-async-results.json](evaluations/resume-async-results.json)。新增 17 项后端专项测试（12 项真实 MySQL、5 项计算与降级测试）全部通过，双 JVM 故障验证 9/9 通过；前端与 Agent 回归 189 项及 14 个子测试通过。故障验证使用 3 秒租约、每实例并发 1、关闭解析降级；本次 SIGKILL 后接管并发布约 5.68 秒，这是单次受控观测。受控 HTTP 响应不能证明真实模型字段提取质量；故障场景耗时也不用于宣称生产 P95 或吞吐。

## 面试时怎么讲

“原来上传请求要一直等待模型调用，连接断开后缺少可靠的处理状态。我把输入和任务先持久化，再用有界 Worker 异步计算。多实例通过租约接管，发布结果时核对 generation 和最新简历版本，把档案、评分、推荐与任务状态放在一个事务里。这样进程崩溃可以重做计算，旧 Worker 和旧输入不能覆盖新结果，重复提交也能返回原任务。”

可继续追问：为什么没有先引入 MQ？为什么唯一键不足以拦截旧 Worker？心跳失败与任务执行失败的区别是什么？为什么不能让模型调用占着数据库事务？同一任务重算可能产生不同模型结果，系统以哪次合法发布为准？
