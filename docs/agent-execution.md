# Agent 工具执行与可靠排期

ToolExecutor 从白名单分派工具，执行前后重新读取当前用户角色，独立校验参数。聊天控制器使用认证身份覆盖 userId。客户端角色、历史和 pendingContext 均不作为权限或槽位依据。

## 权限和确认

制度问答对登录用户开放，报表对 manager、hr、admin 开放。岗位、候选人和面试操作限定 hr、admin。请假只能提交本人申请。普通面试接口同步采用 hr、admin 限制。

GET /api/agent/tools 返回工具名、参数 Schema、角色要求、副作用类型、确认要求、期限和最大尝试次数。候选人评估、分析和面试问题可能写入解析、评分或推荐，因此也要求确认。

首次 POST /api/agent/chat 发送 message，后续请求携带响应中的 conversationId。服务端保存并锁定对话槽位，检查对话归属。

完整排期返回 WAITING_FOR_APPROVAL、payload 和 approval。payload 包含候选人、日期、时间、时长、面试官、地点，此时尚未创建预约。Streamlit 展示方案并提供确认按钮。

POST /api/agent/approvals/{approvalId}/confirm 请求体仅需 version。服务器执行已保存的工具名和参数，SHA-256 版本绑定参数，方案有效期 15 分钟。确认会重新检查当前角色、版本、有效期及领域约束。客户端增加参数无法改变保存的方案。预约、结果和方案状态在同一事务内提交，重复确认返回保存的结果并重新检查当前权限。

## 领域服务和事务

聊天、普通和 v2 排期入口统一调用 InterviewScheduleService。评分继续调用既有领域服务。资源存在性、候选人与岗位对应关系、可用时间、缓冲和重叠检查由领域服务执行。

interview_resource_lock 使用资源类型、ID、日期作为主键。所有预约入口先锁定幂等请求，再以相同顺序锁定候选人、面试官、会议室日期记录，在 READ COMMITTED 事务中检查重叠后写入。自动排期锁定搜索范围内的完整资源集合，大范围搜索会占用更多锁。开始时间不同的重叠区间也会被拒绝。

预约 DTO 支持 idempotencyKey。相同键和参数返回同一预约，同一键和不同参数被拒绝。聊天使用 approvalId 作为幂等键，未提供键时生成新键。取消和完成均以 SCHEDULED 为条件更新状态。

单工具期限 20 秒，聊天事务期限 30 秒。HTTP 连接超时 2 秒、读取超时 5 秒，分类器请求超时 2 秒。超出期限的业务事务回滚。写工具尝试一次，查询工具遇瞬时数据库异常最多尝试两次。分类失败或非法输出回到白名单内的规则路由。

应用启动时执行 backend/src/main/resources/db/agent-execution.sql 并补齐审计列，部署账号需要建表和补列权限。变更以新增表和审计列为主。

## 追踪

traceId 标识本轮，taskId 使用 conversationId 关联追问和确认，toolCallId 标识工具执行。审计保存调用者、工具、参数和结果摘要、状态、耗时、分类耗时、失败类型、重试次数和降级原因。独立审计连接池避免业务连接池拥塞导致无法记录失败，事务回滚会修正成功审计的状态。

模型名、上游 promptVersion 和可获取的 usage.total_tokens 会写入审计。未报告的版本为 unreported，未知 Token 用量为空。工具审计只保存摘要，简历正文、电话、邮箱和令牌不写入审计。确认前的权限和版本拒绝另记 approval_confirmation 事件。

## 复现

启动测试用 MySQL 和 Python Agent，导入 backend/db/hr_agent_mysql.sql，构建后端可执行 JAR。设置 JAVA_HOME、SPRING_DATASOURCE_URL、SPRING_DATASOURCE_USERNAME、SPRING_DATASOURCE_PASSWORD，以及 RESUME_AGENT_PARSE_URL、RESUME_AGENT_EXPLAIN_URL。

在项目根目录运行 python scripts/agent_evaluation/run.py。需要 requests、Docker CLI、本地 MySQL 测试容器及空闲的 18091、18092、18093 端口。EVALUATION_CONTAINER 默认 smarthire-cloud-mysql。驱动启动两个共享 MySQL 的独立 JVM，结束后停止自己的进程，每次创建唯一测试账号、候选人和会议室。测试数据保留供核对，仅对专用测试库运行。

默认输出 /tmp/smarthire-agent-evaluation/results.json，可设置 EVALUATION_OUTPUT。测试覆盖越权、追问、版本、重复确认、重启、资源绑定、混合入口并发、状态竞争、简历字段和持久化解释一致性、模型超时及非法工具选择。

规则流程、规则降级、分类器契约替身分别统计。设置 EVALUATION_REAL_CLASSIFIER_URL 可增加真实模型场景，上游须返回 source=llm。未执行真实模型时标为 unrun。

成功率是回归用例通过率，P95 是用例完成耗时，包含重启操作。简历指标采用一个合成样本的三个技能与邮箱四项断言。解释一致性检查返回文本与入库文本相等。业务数据上的泛化效果需要独立数据集评估。

## 本次验证结果

2026-12-09 在同一 MySQL 上启动两个独立 JVM，19 个场景全部通过。重复预约记录数为 0。原始结果见 agent-evaluation-results.json。

| 场景组 | 通过/执行 | 用例完成耗时 P95 |
| --- | --- | --- |
| 分类器契约替身 | 1/1 | 25.27 ms |
| 规则业务流程 | 16/16 | 7344.57 ms |
| 规则降级 | 2/2 | 2033.28 ms |

后端 23 个测试全部通过，包含 MySQL 简历处理集成测试。前端与 Agent 的 184 个测试、14 个子测试全部通过。Chromium 实际验证了 HR 登录、可见排期方案、点击确认及创建成功。真实模型评测未执行，Token 用量未报告。
