# SmartHire-Hub 本轮实测报告

测试日期为 2026-12-13 19:27（Asia/Shanghai）。业务代码使用当前工作区版本，测试新增了固定合成样本、独立数据库判定和资源权限检查。原有回归与扩展业务结果分别报告。

## 结论

- 现有 Java 23 项、前端与 Agent 184 项及 14 个子测试通过，包含 MySQL 简历处理集成测试。
- 双实例回归 19/19 通过，受控预约竞争中重复记录 0 条。
- 新增 50 个合成业务样本，两轮均为 30 项通过、20 项失败，逐项失败类型一致。原有回归通过并不能覆盖这些新输入。
- 补充资源安全检查 3/6 通过，发现 3 条跨用户资源读取问题。
- 真实模型质量、真实招聘效果、OCR 和尚未实现的异步 Worker 恢复未评测。

## 新增业务评测

| 样本组 | 通过/执行 | 比例 | 含义 |
| --- | --- | --- | --- |
| 工具路由与响应 | 23/28 | 82.14% | 按每条用例规定的断言判定 |
| 多轮追问、参数与确认 | 6/10 | 60.00% | 按每条用例规定的断言判定 |
| 简历完整字段断言 | 1/12 | 8.33% | 按每条用例规定的断言判定 |

以上均为合成诊断样本的断言通过率。路由用例中未指定 status 的项目只检查工具选择；例如列出岗位的样本尚未检查完整列表目标，不能把这一组当作完整业务任务成功率。

### 简历字段

- 技能集合 micro precision 为 68.97%，micro recall 为 74.07%，micro F1 为 71.43%。
- 汇总 TP=20、FP=9、FN=7。F1 按 2TP/(2TP+FP+FN) 计算。
- 姓名 12/12、邮箱 12/12 正确。姓名均为合成占位身份，邮箱使用保留的无效域名。
- 12 个样本包含 9 个 TXT、2 个 DOCX、1 个 PDF。使用明确技能集合为标签，归一化大小写和少量别名；否定陈述不计为具备技能，MySQL 不自动补成独立 SQL 技能。
- 完整简历样本只有 1/12 满足全部断言，主要失败来自技能多提或漏提。字段 F1 与整份样本全部通过采用不同口径。
- 本次接口返回的技能与保存技能一致，返回说明与保存说明一致。这个检查验证持久化一致性，尚未验证解释的语义忠实度。
- 标签由固定规则构造，样本规模较小，尚未使用独立真实业务盲测集或 HR 录用偏好标注。

### 可复现的失败

| 样本 | 预期 | 实际 |
| --- | --- | --- |
| report_counts | 统计岗位与候选人数量 | 选择 candidate_ranking 并等待确认 |
| job_question | 查询已存在岗位需要的技能 | 进入 policy_query |
| schedule_synonym | “预约一次面谈”进入排期收集 | 进入 candidate_ranking |
| question_missing_name | 面试问题意图，继续询问候选人 | 进入 candidate_ranking |
| generic_weather | 通用咨询，无业务工具 | 进入 policy_query |
| dialog_03 / dialog_10 | 下午三点半 / 四点半 | 保存为 15:00 / 16:00 |
| dialog_07 | 晚上八点为 20:00 | 保存为 08:00 |
| dialog_08 | 3:30 PM 为 15:30 | 保存为 03:30 |
| resume_basic_en | Java、Spring Boot、MySQL | 额外提取 SQL |
| resume_basic_cn | Python、FastAPI、Docker | 只提取 Python |
| resume_alias_skills | Spring Boot、Vue、Node.js | 识别为 Spring、Vue，出现别名和漏提问题 |
| resume_negative_claim | “从未使用 Python”不算技能 | 提取出 Python |

错误的排期参数在判定阶段被发现，这些样本的后续确认被停止。报告保留了服务端保存参数与标准参数的对照。

## 资源安全检查

合成 HR 账号创建自己的请假单并由指定主管审批。随后以另一个普通员工身份读取这些资源，检查是否被拒绝。结果只记录字段存在性与返回状态，未导出任何凭据值。

| 检查 | 结果 | 实际 |
| --- | --- | --- |
| foreign_leave_detail | 失败 | {"responseCode": 200, "foreignResourceReturned": true} |
| foreign_workflow_status | 失败 | {"responseCode": 200, "foreignResourceReturned": true} |
| foreign_workflow_history | 失败 | {"responseCode": 200, "foreignResourceReturned": true} |
| foreign_user_detail | 通过 | {"responseCode": 403, "foreignResourceReturned": false} |
| employee_candidate_list | 通过 | {"responseCode": 403, "foreignResourceReturned": false} |
| self_user_credential_field | 通过 | {"responseCode": 200, "credentialFieldPresent": false} |

最高优先级的三个问题位于普通接口的资源归属校验。受测员工可以取得他人的请假详情、流程状态与审批历史。聊天入口的权限回归通过，普通业务入口仍需逐项补全资源授权。

## 独立接口延迟

两轮各测量 600 次请求，共 1200 次计入统计的请求均返回预期业务成功结果。每个接口预热 10 次，分别在并发 1、5、10 下采集 100 次；线程复用 HTTP Session。启动、SQL 判定、预热和实例重启均不计入该延迟。

| 接口 | 并发 | 每轮样本 | 第一轮 P95 | 第二轮 P95 |
| --- | --- | --- | --- | --- |
| job_list | 1 | 100 | 10.62 ms | 7.86 ms |
| job_list | 5 | 100 | 24.96 ms | 16.07 ms |
| job_list | 10 | 100 | 50.80 ms | 40.90 ms |
| chat_report | 1 | 100 | 72.32 ms | 65.67 ms |
| chat_report | 5 | 100 | 151.76 ms | 89.89 ms |
| chat_report | 10 | 100 | 153.85 ms | 112.64 ms |

第二轮开始延迟测量时的数据规模为 {"recruit_job": 7, "candidate": 56, "interview_schedule": 43, "agent_conversation": 759, "agent_tool_audit": 1031}，可见 CPU 数量为 5。

客户端和服务端位于同一台共享云主机，已有开发服务也在运行。样本量和持续时间有限，数据量较小，两轮之间还新增了测试记录。这些数据只能描述本轮条件下的响应延迟，尚不能用于宣称生产容量或优化收益。完整 P50/P95/P99 和观察吞吐量保留在原始结果中。

## 回归与未测范围

- Java 的 Maven package、spring-boot:repackage 及启用 RUN_MYSQL_INTEGRATION_TESTS=true 的测试完成，23 个测试通过，无跳过。
- pytest frontend/tests agent_workflow/backend/agent 完成，184 个测试和 14 个子测试通过。
- 双 JVM 回归包含权限拒绝、保存方案、重复确认、待确认及已完成方案的实例重启重放、自动/手动混合预约、取消/完成竞争、受控分类器超时与非法输出。
- 新业务评测关闭外部意图分类器，使用 Java 规则路由；解析服务按当前规则配置运行。未为每个简历样本进一步拆分远程解析与 Java 本地降级来源。
- 当前环境没有配置可用于本轮的真实模型凭据，真实模型成功率、Token 成本和模型对照实验未运行。
- 尚未实现异步任务队列、Worker 租约和执行代次隔离，因此本轮无法验证这些计划中的机制。实例正常重启后的持久化重放与执行中进程崩溃是不同故障范围。

RAG 定向回归完成 24 项测试与 4 个子测试，另有 3 项在线向量测试因未配置 DASHSCOPE_API_KEY 跳过。执行范围为 rag/test_rag.py、rag/test_vector_store.py 和 rag/test_quality_gate.py。
## 优先修复顺序

1. 补齐请假详情、流程状态、审批历史的资源归属检查，加入普通员工、本人、指定审批人及 HR/管理员的对照用例。
2. 给时间解析增加可验证的结构化结果，覆盖半点、晚上、AM/PM、歧义和非法时间；确认前展示并校验最终日期与时间。
3. 完善意图与槽位边界，增加面谈等同义表达、岗位技能问法、统计问法和领域外问题；缺少候选人时先追问。
4. 明确技能别名与否定语义，修复 SQL 子串等多提和词表漏提，再重跑冻结样本。后续另建独立样本集，防止只对当前用例优化。
5. 完成基础正确性后，再测异步任务恢复与真实模型对照。

## 复现与原始数据

- 方法、环境要求与运行命令见 ../../../scripts/agent_evaluation/README.md（相对仓库根目录为 scripts/agent_evaluation/README.md）。
- 固定样本见 scripts/agent_evaluation/cases.jsonl。
- 第一轮正式业务数据见 business/results.json，第二轮见 business-repeat/results.json。
- 安全结果见 security/resource-results.json，双实例回归见 regression/results.json。
- 两轮数据集 SHA-256 相同，为 1d1f5c604345f934d84f2ce9ae7651c769d321265cb292ebf35efcb5c12ddd3f。
- 两轮后端源码 SHA-256 相同，为 d8cf4c4f46491fc97686195837c723afbfb5124768f90a67dab8b3ce98d6b734。
- 初次诊断遇到历史演示岗位文本编码异常。正式两轮创建 UTF-8 独立岗位并替换 $JOB 夹具，避免把缺失或乱码岗位当作路由失败。原有种子数据保留。
- 本轮只新增评测数据、脚本与报告，业务实现维持实测时的状态。合成测试记录保留供核对。
