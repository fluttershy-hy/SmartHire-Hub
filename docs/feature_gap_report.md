# A4 企业人力资源 Agent 功能测试与补齐建议

测试日期：2026-07-08

## 1. 测试结论摘要

当前项目已经具备一个可展示的 Streamlit 前端、一个 LangGraph 风格的 Agent 工作流骨架、RAG 本地知识库检索、以及请假/假期余额/政策问答/简历初筛四类基础能力。但按 A4 题目要求来看，仍有多处处在“演示占位”或“半闭环”状态。

最需要优先补齐的功能：

1. 薪资查询和薪资权限校验尚未实现。
2. 面试排期没有独立意图、工具和页面闭环。
3. 报表生成没有 Agent 工具，前端看板仍使用 mock 数据。
4. 简历筛选只是关键词加分，不是多维度加权评分。
5. 文件上传没有真正进入 RAG 索引或简历解析流程。
6. 运行环境不稳定：项目虚拟环境记录的是旧目录，且当前依赖缺少 LangGraph，完整冒烟测试无法直接通过。

## 2. 已执行测试

### 2.1 环境测试

- `python` 和 `py` 命令在当前终端不可用。
- 项目自带 `.venv\Scripts\python.exe` 无法启动，原因是 `.venv/pyvenv.cfg` 中记录的创建目录为 `C:\Users\yinjiayi\Desktop\智企云枢\.venv`，而当前目录是 `C:\Users\yinjiayi\Desktop\智企云枢-测试先行`。
- Codex 自带 Python 可运行，但没有安装 `langgraph`，因此 `scripts/smoke_test.py` 在导入 `agent_workflow/backend/agent/workflow.py` 时失败。
- `rag/test_rag.py` 可执行完成，但脚本为空，没有断言或输出，测试价值不足。

建议补齐：

- 重新创建项目虚拟环境，确保目录中没有旧路径。
- 在 CI 和本地统一运行 `pip install -r requirements.txt`。
- 给 `rag/test_rag.py` 添加断言，例如：年假问题必须命中 `annual_leave_policy` 或 `attendance_process`。

### 2.2 功能用例测试

| 场景 | 输入 | 当前结果 | 结论 |
|---|---|---|---|
| 员工查年假余额 | 我还有几天年假？ | 识别为 `leave_query`，可返回假期余额 | 基础可用 |
| 员工薪资查询 | 我这个月工资条有哪些扣款？ | 识别为 `unknown` | 缺失 |
| 员工越权筛简历 | 帮我筛选这份简历是否匹配 Java 后端岗位 | 识别为 `resume_match`，权限判断为不通过 | 权限方向正确 |
| HR 简历筛选 | 候选人熟悉 Python SQL 项目 实习，匹配 JD 吗？ | 识别为 `resume_match`，返回关键词分数 | 半成品 |
| 面试排期 | 帮我安排候选人明天下午和面试官一面 | 被误判为 `resume_match` | 缺失 |
| 报表生成 | 生成本月招聘漏斗和请假统计报表 | 被误判为 `leave_apply`，要求补请假天数和日期 | 缺失且误判 |
| 一步请假 | 我要7月20号请一天年假 | 识别为 `leave_apply`，槽位齐全 | 基础可用 |
| 多轮请假 | 我要请假 | 识别为 `leave_apply`，要求补天数和开始日期 | 基础可用 |
| 政策问答 | 公司年假怎么申请？ | RAG 命中 `attendance_process`、`annual_leave_policy` | 基础可用 |

## 3. 功能完善度矩阵

| 模块 | 当前状态 | 不完善点 | 建议优先级 |
|---|---|---|---|
| 员工政策问答 | 可用 | 轻量关键词检索，答案只是片段拼接，缺少可信度和引用展示 | P1 |
| 假期余额查询 | 可用但 mock | 数据来自 `MOCK_LEAVE_BALANCE`，没有用户隔离的真实数据层 | P1 |
| 请假申请 | 可用但 mock | 固定申请编号 `LR-0001`，没有余额校验、审批流、持久化 | P1 |
| 薪资查询 | 缺失 | 没有 `salary_query` 意图、工具、数据、权限校验 | P0 |
| 简历筛选 | 半成品 | 只按关键词数量加分，没有 JD 解析、教育/项目/经验维度 | P0 |
| 面试排期 | 缺失 | 没有时间段交集算法、会议室/面试官约束、排期结果结构 | P0 |
| 报表生成 | 缺失 | 前端看板使用 mock 数据，没有 Agent 生成报告 | P1 |
| 文件上传 | 前端占位 | 文件只展示名称，没有上传、解析、入库、索引 | P0 |
| 权限校验 | 基础可用 | 只校验角色，不校验数据归属，例如员工只能查自己的薪资 | P0 |
| 结构化输出 | 基础可用 | 有 `payload`，但各工具 schema 不统一，缺少可下载报告 | P1 |
| DevOps/测试 | 半成品 | 冒烟测试依赖环境失败，RAG 测试为空，缺少单元测试 | P0 |

## 4. 关键代码观察

- `agent_workflow/backend/agent/intents.py` 只定义了 `policy_query`、`leave_query`、`leave_apply`、`resume_match` 四个核心意图，所以薪资、排期、报表无法被正确识别。
- `agent_workflow/backend/agent/tools.py` 中请假余额和请假申请都是 mock 数据；请假申请编号固定为 `LR-0001`，不适合多次操作展示。
- `resume_match_tool` 只匹配 `Python`、`Java`、`Spring`、`SQL`、`项目`、`实习` 六个关键词，无法体现题目要求的多维度加权评分。
- `frontend/pages/4_File_Upload.py` 明确写着“当前仅做前端展示，暂不上传到后端”，所以文件上传还没有接入 RAG 或简历评分。
- `frontend/pages/3_Workflows.py` 的请假、报销、审批按钮只展示 JSON 和提示，没有真实接口调用。
- `frontend/pages/5_Dashboard.py` 的指标和图表来自 `mock_data.py`，不是系统真实运行数据。

## 5. 缺失部分如何构建

### 5.1 薪资查询与权限校验

新增内容：

- 意图：`salary_query`
- 工具：`query_salary_tool(user_id, target_user_id, role, month)`
- 数据：可先用本地 JSON/SQLite 模拟工资条
- 权限规则：
  - employee 只能查自己的薪资
  - manager 不能查薪资明细，除非明确是下属汇总
  - hr 可查薪资政策，不默认查个人明细
  - admin 可查统计，不默认暴露个人敏感项

最低可交付：

- 输入“我这个月工资条有哪些扣款？”
- 返回本人工资条：基本工资、绩效、社保、公积金、个税、实发工资
- 输入“查询张三工资”时，普通员工返回拒绝访问

### 5.2 简历多维度加权评分

建议拆成三步：

1. `parse_jd_tool`：抽取岗位技能、经验年限、学历、关键词。
2. `parse_resume_tool`：抽取候选人技能、项目、教育、实习经历。
3. `score_resume_tool`：按权重计算总分。

建议评分公式：

```text
总分 = 技能匹配 * 0.35
     + 项目经验 * 0.25
     + 学历背景 * 0.15
     + 实习/工作经历 * 0.15
     + 关键词覆盖 * 0.10
```

输出应包含：

- 总分
- 各维度分数
- 命中项
- 缺口项
- 是否建议面试
- 推荐理由

### 5.3 面试排期约束算法

新增内容：

- 意图：`interview_schedule`
- 工具：`schedule_interview_tool(candidate_slots, interviewer_slots, room_slots, duration_minutes)`
- 页面：在业务流程或招聘页面展示排期结果

算法逻辑：

1. 将候选人、面试官、会议室可用时间统一转换为时间区间。
2. 对三方区间求交集。
3. 过滤小于面试时长的时间段。
4. 按开始时间排序，选择最早可用时间。
5. 返回结构化结果：开始时间、结束时间、候选人、面试官、会议室、冲突说明。

最低可交付：

- 内置 2 个候选人、2 个面试官、2 个会议室的 mock 日程。
- 用户输入“帮候选人A安排一面，时长60分钟”。
- 系统返回最早可用时间和会议室。

### 5.4 报表生成

新增内容：

- 意图：`report_generate`
- 工具：`generate_hr_report_tool(report_type, date_range, role)`
- 数据源：请假记录、审批记录、候选人评分、Agent 会话日志

最低可交付：

- 招聘漏斗：简历数、推荐面试数、已安排面试数、通过数
- 假勤统计：请假类型分布、审批状态分布
- 输出 Markdown 报告和图表数据 JSON

### 5.5 文件上传到 RAG/招聘流程

新增内容：

- 制度文档上传：保存到 `rag/knowledge`，触发重新索引。
- JD 上传：解析岗位要求，保存为岗位对象。
- 简历上传：解析文本，调用简历评分工具。

建议接口：

```text
POST /api/files/upload
POST /agent/rag/reindex
POST /agent/resume/score
GET  /agent/report/{report_id}
```

### 5.6 测试体系

建议新增测试：

- 意图识别测试：覆盖政策、薪资、请假、简历、排期、报表。
- 权限测试：员工越权查薪资、员工越权筛简历、HR 查招聘数据。
- RAG 测试：年假、报销、薪资规则必须命中对应知识文件。
- 排期算法测试：无交集、多个交集、时长不足、选择最早时间。
- 前端接口适配测试：`ask_agent()` 在 Agent 正常和异常时都返回统一结构。

## 6. 建议实施顺序

1. 修复运行环境和依赖，确保 `scripts/smoke_test.py` 能稳定通过。
2. 补齐 `salary_query`、`interview_schedule`、`report_generate` 三个意图。
3. 将 mock 数据集中到一个数据层，先用 JSON 或 SQLite，避免散落在工具和前端里。
4. 完成薪资权限、简历加权评分、面试排期三个 A4 核心算法。
5. 接通文件上传到 RAG/简历评分。
6. 扩展测试脚本，把 A4 验收场景全部自动化。

