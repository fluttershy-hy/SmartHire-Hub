# 智聘云枢：面向企业招聘与员工服务的一体化 HR Agent 平台

## 项目简介

**智聘云枢** 是一个面向企业人力资源管理场景的智能 Agent 系统，旨在将员工自助服务、企业制度问答、招聘简历筛选、岗位匹配、面试排期和报告生成整合到统一平台中。

本项目不是简单的“AI 帮我筛简历”工具，而是围绕企业 HR 实际工作流设计的一体化系统。系统通过 Agent 工作流、RAG 知识库、多工具调用、权限校验和结构化输出，实现对员工端与 HR 端两类用户的智能化支持。

## 项目背景

在企业日常管理中，HR 需要处理大量重复性事务，例如员工假勤查询、制度解释、薪资扣款说明、简历初筛、候选人评估和面试安排等。这些任务通常流程明确但耗时较长，且对权限、数据准确性和业务规范有较高要求。

随着大语言模型和 Agent 技术的发展，可以将自然语言理解、企业知识库检索、业务工具调用和流程状态管理结合起来，构建一个更接近真实企业系统的 HR 智能助手。


## 选题定位与验收重点

本项目对应选题编号 **A4：企业人力资源 Agent**，项目目标是完成一个面向企业 HR 场景的智能 Agent 系统。根据选题要求，系统需要覆盖 **员工自助查询假期 / 薪资 / 政策**，以及 **HR 端智能筛选简历、面试排期、报表生成** 等功能。

| 项目要素 | 说明 |
|---|---|
| 选题编号 | A4 |
| 项目名称 | 企业人力资源 Agent |
| 功能方向 | 员工自助查询、HR 简历筛选、面试排期、报表生成 |
| 技术栈亮点 | LangGraph、多工具调用、RAG 知识库、结构化输出、Gradio |
| 难度等级 | ★★★ |
| 评分上限 | 100 分（企业级项目） |

### 必须重点体现的三个核心点

本项目不仅要能“调用 AI 回答问题”，还要重点体现以下三个手写/业务算法能力：

1. **简历筛选的多维度加权评分**
   - 根据岗位 JD 提取关键技能、经验要求、学历要求和关键词。
   - 对候选人简历进行结构化解析。
   - 从技能匹配、项目经验、学历背景、实习经历、关键词覆盖等维度综合评分。

2. **面试排期的约束满足算法**
   - 输入候选人可用时间、面试官可用时间、会议室可用时间。
   - 计算多个时间段的交集。
   - 找到满足面试时长要求的最早可用时间。
   - 避免时间冲突，并生成结构化面试安排。

3. **薪资查询的权限校验**
   - 普通员工只能查询自己的薪资、假期和申请记录。
   - HR 只能访问招聘、候选人和 HR 业务相关数据。
   - 主管可以审批下属请假申请。
   - 管理员可以查看全局统计和系统配置。

这三个点是项目区分“普通聊天机器人”和“企业级 Agent 系统”的关键，也是代码展示和答辩时最值得重点讲解的部分。

## 核心功能

### 1. 员工端自助服务

员工可以通过自然语言向系统提问，例如：

- 我还有几天年假？
- 请假流程怎么走？
- 公司报销政策是什么？
- 我这个月工资条有哪些扣款？

系统会根据员工身份、权限范围、企业制度文档、假勤数据和薪资数据，给出准确、可解释的回答。

### 2. HR 端招聘辅助

HR 可以上传岗位 JD 和候选人简历，系统自动完成：

- 简历解析
- 候选人多维度评分
- 岗位匹配排序
- 面试时间排期
- 面试问题生成
- 候选人评估报告生成

### 3. 企业制度知识库问答

系统支持上传企业制度文档、报销政策、请假制度、薪酬规则等资料，并通过 RAG 知识库进行检索增强问答。

在回答制度类问题时，系统会尽量引用对应政策来源，避免只依赖模型生成，提升回答的可靠性。

### 4. 权限校验与安全控制

系统内置权限校验规则，不同角色拥有不同的数据访问范围：

- 普通员工：只能查询自己的工资、假期和申请记录
- HR：可以查看候选人简历、招聘流程和面试安排
- 主管：可以审批下属请假申请
- 管理员：可以查看系统统计报表和全局配置

### 5. 工作流状态管理

对于请假、招聘、面试排期等流程，系统不仅给出文本回答，还会根据业务状态推进流程。

例如用户输入“我想请三天年假”，系统会执行如下流程：

1. 识别用户意图为请假申请
2. 校验员工身份
3. 查询剩余年假天数
4. 判断申请天数是否超过可用额度
5. 生成请假申请单
6. 进入审批状态
7. 通知 HR 或主管处理

## 系统架构

```text
用户输入
  ↓
意图识别 Agent
  ↓
权限校验模块
  ↓
工具选择 Router
  ├── 政策知识库 RAG
  ├── 员工信息查询工具
  ├── 假勤余额查询工具
  ├── 简历解析工具
  ├── 岗位匹配评分工具
  └── 面试排期工具
  ↓
结构化输出 Agent
  ↓
生成结果 / 表单 / 报告
```

## 技术栈

本项目可采用以下技术方案实现：

- 前端界面：Gradio / Streamlit
- 结构化输出：JSON / Markdown 报告 / 表单数据
- Agent 编排：LangGraph
- 大模型调用：OpenAI API / 通义千问 / 智谱 / 本地大模型
- 知识库检索：RAG + 向量数据库
- 文档解析：PDF / DOCX / TXT 文件解析
- 数据存储：SQLite / MySQL
- 后端接口：FastAPI / Flask
- 版本管理：Git + GitLab

## 核心算法设计

### 1. 简历岗位匹配评分算法

系统从技能、项目经历、学历背景、实习经历和关键词覆盖度等维度对候选人进行综合评分。

```text
总分 = 技能匹配度 * 0.35
     + 项目经验匹配度 * 0.25
     + 学历/年级匹配度 * 0.15
     + 实习经历匹配度 * 0.15
     + 关键词覆盖度 * 0.10
```

评分结果可用于候选人排序，并生成简要推荐理由。

### 2. 面试排期约束算法

系统根据候选人可用时间、面试官可用时间和会议室可用时间，自动寻找最早可行的面试时间段。

基本思路：

1. 获取候选人、面试官和会议室的可用时间区间
2. 对多个时间区间求交集
3. 按时间从早到晚排序
4. 选择满足面试时长要求的最早时间段
5. 生成面试安排

### 3. 薪资与假勤查询权限校验

系统在调用敏感数据工具前，先判断用户身份与访问目标是否匹配。

示例规则：

```text
if user.role == "employee":
    只能查询 user.id 对应的数据
elif user.role == "hr":
    可以查询招聘与候选人相关数据
elif user.role == "manager":
    可以查询和审批下属申请
elif user.role == "admin":
    可以查看系统统计与配置
else:
    拒绝访问
```

## 项目亮点

- **Agent 工作流完整**：覆盖意图识别、权限校验、工具调用、流程推进和结果生成。
- **业务场景真实**：围绕企业 HR 的招聘、员工服务和审批流程展开。
- **RAG 知识库增强**：支持企业制度文档检索，减少模型幻觉。
- **权限控制清晰**：不同角色访问不同数据，体现企业级系统设计思维。
- **可展示性强**：适合通过 Web 页面展示问答、上传、评分、排期和报告生成效果。
- **算法部分可手写**：简历评分、面试排期和权限校验均可独立实现，不完全依赖 AI 生成。
- **贴合 A4 选题要求**：覆盖员工自助查询、HR 智能筛选、面试排期和报表生成，突出 LangGraph + 多工具调用 + RAG + 结构化输出。

## 项目目录结构

```text
HR-Agent/
├── README.md
├── requirements.txt
├── app.py                    # 系统入口
├── config/                   # 配置文件
├── data/                     # 示例数据与上传文件
│   ├── resumes/              # 简历文件
│   ├── policies/             # 企业制度文档
│   └── samples/              # 示例岗位与员工数据
├── agents/                   # Agent 工作流模块
│   ├── intent_agent.py
│   ├── router_agent.py
│   └── output_agent.py
├── tools/                    # 工具调用模块
│   ├── rag_tool.py
│   ├── employee_tool.py
│   ├── leave_tool.py
│   ├── resume_parser.py
│   ├── scoring_tool.py
│   └── schedule_tool.py
├── services/                 # 业务服务层
│   ├── auth_service.py
│   ├── hr_service.py
│   └── report_service.py
├── database/                 # 数据库相关文件
├── frontend/                 # 前端页面
└── docs/                     # 项目文档
```

## 工作流与前端融合

当前本地代码已经分成两部分：

```text
智企云枢/
├── agent_workflow/             # 成员B：LangGraph Agent 工作流
│   └── backend/agent/
│       ├── workflow.py        # run_agent() 工作流入口
│       ├── intent_recognizer.py
│       ├── tool_router.py
│       ├── tools.py
│       └── state.py
└── frontend/                  # 成员A：Streamlit 前端
    ├── app.py                 # 前端入口
    ├── pages/2_AI_Chat.py     # AI 聊天页面
    └── src/api.py             # 前端统一接口封装
```

融合时不要把 Agent 逻辑直接写进页面，而是让前端页面统一调用 `src/api.py`，再由 `src/api.py` 调用 LangGraph 工作流。

调用链如下：

```text
frontend/pages/2_AI_Chat.py
↓
frontend/src/api.py 的 ask_agent()
↓
agent_workflow/backend/agent/workflow.py 的 run_agent()
↓
LangGraph 工作流：识别 -> 校验 -> 补全 -> 路由 -> 执行 -> 回复
```

已经完成的接入方式：

1. `frontend/src/api.py`
   - 原来返回前端 mock 数据。
   - 现在会加载 `agent_workflow/backend/agent/workflow.py`。
   - 调用 `run_agent()` 后，将工作流结果转换成前端页面可展示的结构化结果。

2. `frontend/pages/2_AI_Chat.py`
   - 用户发送消息后调用 `ask_agent()`。
   - 自动传入当前用户编号、角色、聊天历史和多轮补全上下文。
   - 页面展示意图识别、执行步骤、工具路由、工具结果。

3. `frontend/src/state.py`
   - 新增 `agent_pending_context`，保存上一轮未补全的意图和槽位。
   - 新增 `agent_last_state`，保存上一轮 Agent 工作流状态。

多轮对话融合示例：

```text
用户：我要请假
↓
工作流返回 waiting_for_slots=True，并要求补充请假天数、开始日期
↓
前端保存 pending_context
↓
用户：三天，从明天开始
↓
前端将 pending_context 继续传给 ask_agent()
↓
工作流补全上一轮 leave_apply 意图并调用 create_leave_request_tool
```

这种融合方式的好处是：

- 前端只负责页面展示和状态传递。
- LangGraph 工作流只负责 Agent 判断和业务编排。
- 后续成员C接入 RAG、成员D接入业务后端时，只需要替换 `tools.py` 中的 mock 工具，前端页面基本不用改。

## 工作流与 RAG 融合

当前 RAG 模块位于：

```text
rag/
├── knowledge/              # PDF 知识库
│   ├── annual_leave_policy.pdf
│   ├── attendance_process.pdf
│   ├── resume_interview_score.pdf
│   └── salary_calc_rule.pdf
├── loader.py               # PDF 文本加载
├── splitter.py             # 制度文档分层切分
├── vector_store.py         # 轻量本地检索索引
└── retriever.py            # RAG 问答入口
```

RAG 已接入政策问答工具，调用链如下：

```text
用户：公司年假怎么申请？
↓
intent_recognizer 识别为 policy_query
↓
tool_router 路由到 query_policy_tool
↓
query_policy_tool 调用 rag.retriever.answer_policy_question()
↓
RAG 加载 PDF、切分 chunk、检索相关片段
↓
返回答案、来源文档和检索上下文
```

当前实现采用轻量本地检索，不依赖外部向量数据库：

- `loader.py` 读取 `rag/knowledge` 下的 PDF。
- `splitter.py` 按制度章节和句子边界切分文本。
- `vector_store.py` 使用关键词重叠和简单权重打分。
- `retriever.py` 组织答案，并返回 `sources` 和 `contexts`。

如果 RAG 正常命中，`tool_result` 中会包含：

```text
retrieval_mode = "rag"
answer         = RAG 生成的答案
source         = 命中的知识库文档
sources        = 检索来源列表
contexts       = 命中的文本片段
```

如果 RAG 加载失败或没有命中，系统会自动回退到原来的 mock 政策回复，保证聊天页面不会中断。

已验证示例：

```text
输入：公司年假怎么申请？
意图：policy_query
工具：query_policy_tool
检索模式：rag
来源：attendance_process、annual_leave_policy
```

## DevOps 部署

项目已加入基础 DevOps 配置：

```text
.gitlab-ci.yml          # GitLab CI 流水线
Dockerfile              # Streamlit 应用容器镜像
docker-compose.yml      # Docker Compose 部署
.dockerignore           # Docker 构建忽略规则
requirements.txt        # 根目录统一依赖
scripts/smoke_test.py   # 冒烟测试
scripts/healthcheck.py  # 容器健康检查
scripts/run_dev.ps1     # Windows 本地启动脚本
scripts/build_image.ps1 # Windows 本地构建镜像
scripts/deploy_compose.ps1 # Windows Compose 部署脚本
docs/devops.md          # 部署说明
```

本地启动：

```powershell
.\scripts\run_dev.ps1
```

本地检查：

```bash
python -m compileall -q agent_workflow/backend frontend rag scripts
python scripts/smoke_test.py
```

Docker 部署：

```bash
docker build -t zhiqi-yunshu:latest .
docker run --rm -p 8501:8501 zhiqi-yunshu:latest
```

Docker Compose 部署：

```bash
docker compose up -d --build
docker compose ps
```

GitLab CI/CD 包含四个阶段：

```text
validate -> test -> build -> deploy
```

- `validate`：安装依赖并做 Python 语法检查
- `test`：运行冒烟测试，验证 RAG、工作流、前端 API 和多轮请假流程
- `build`：构建 Docker 镜像并推送到 GitLab Container Registry
- `deploy`：在 `main` 分支手动触发，通过 SSH 在服务器拉取最新镜像并启动容器

启用生产部署前，需要在 GitLab CI/CD Variables 中配置：

```text
DEPLOY_HOST
DEPLOY_USER
DEPLOY_SSH_PRIVATE_KEY
```

## 安装与运行

### 1. 克隆项目

```bash
git clone <your-gitlab-repository-url>
cd HR-Agent
```

### 2. 创建虚拟环境

```bash
python -m venv venv
```

Windows：

```bash
venv\Scripts\activate
```

macOS / Linux：

```bash
source venv/bin/activate
```

### 3. 安装依赖

```bash
pip install -r requirements.txt
```

### 4. 配置环境变量

在项目根目录创建 `.env` 文件：

```text
OPENAI_API_KEY=your_api_key
DATABASE_URL=sqlite:///hr_agent.db
```

### 5. 启动项目

如果使用 Gradio：

```bash
python app.py
```

如果使用 FastAPI：

```bash
uvicorn app:app --reload
```

## 使用示例

### 员工端示例

```text
用户：我还有几天年假？
系统：你当前剩余年假为 5 天。本次查询仅展示你本人假勤数据。
```

```text
用户：我想请三天年假。
系统：已检测到请假申请意图。你当前剩余年假为 5 天，申请 3 天符合规则。是否生成请假申请单？
```

### HR 端示例

```text
用户：请根据这个岗位 JD 筛选候选人。
系统：已完成 5 份简历解析，并按照岗位匹配度进行排序。排名第一的候选人综合得分为 86.5 分，主要优势是技能匹配度高、项目经历相关。
```

## 团队分工建议

| 成员 | 模块 | 工作内容 |
|---|---|---|
| 成员 A | 前端与数据展示 | Gradio / Streamlit 页面、登录页、聊天页、文件上传、数据看板、页面美化 |
| 成员 B | Agent 工作流 | LangGraph 工作流、意图识别、工具路由、多轮对话、流程编排 |
| 成员 C | RAG 知识库 | 文档上传、文档切分、向量数据库、知识检索、答案引用来源 |
| 成员 D | 业务后端 | 请假审批流程、简历评分、数据库设计、业务规则、API 接口 |

## 开发计划

| 阶段 | 时间 | 任务 |
|---|---|---|
| Day 1 | 方法论日 | AI 方法论学习、分组任务确认、Git / DevOps 环境搭建 |
| Day 2-3 | 方案共创 | 需求分析、原型设计、任务拆分、Sprint 启动 |
| Day 4-6 | Sprint 1 | 核心功能开发、基础页面、RAG 与 Agent 初步联调 |
| Day 7-9 | Sprint 2 | 功能完善、业务规则补充、Bug 修复、代码评审 |
| Day 10-11 | Sprint 3 | 系统优化、文档完善、答辩准备 |
| Day 12 | 答辩日 | 项目展示、现场答辩、总结提交 |

## 后续优化方向

- 增加更多企业 HR 场景，例如绩效评估、入职流程、培训推荐等。
- 增强多轮对话能力，使 Agent 能根据上下文持续推进流程。
- 引入更细粒度的 RBAC 权限模型。
- 增加操作日志与审计功能，方便追踪敏感数据访问记录。
- 优化简历评分算法，支持可解释性评分报告。
- 支持更多格式的简历和企业制度文档解析。

## 贡献说明

欢迎团队成员通过 GitLab Issue 和 Merge Request 协作开发。

推荐开发流程：

1. 创建 Issue 描述任务
2. 基于 Issue 创建功能分支
3. 完成功能后提交 Commit
4. 发起 Merge Request
5. 代码评审通过后合并到主分支

## 许可证

本项目仅用于课程实训与学习交流。
