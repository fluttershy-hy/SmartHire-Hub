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

本项目当前采用“Java 后端 + Python Agent / 前端 + MySQL 数据库”的组合方案。各模块职责如下：

| 模块 | 技术 | 说明 |
|---|---|---|
| 业务后端 | Spring Boot、MyBatis-Plus、Swagger | 提供用户、请假审批、薪资权限、招聘、候选人、面试排期等业务接口 |
| 数据库 | MySQL | 存储用户、流程、薪资、岗位、候选人、评分、面试安排等业务数据 |
| Agent 工作流 | LangGraph | 负责意图识别、多轮对话、工具路由和 Agent 编排 |
| 前端页面 | Streamlit | 提供聊天、业务展示、上传与交互页面 |
| RAG 知识库 | 本地 PDF 解析、文本切分、轻量检索 | 支持企业制度、年假、考勤、薪资规则等政策问答 |
| 大模型调用 | DeepSeek / OpenAI 兼容接口 | 用于自然语言理解、解释生成和问答增强 |
| 接口联调 | REST API、JSON | Java 后端和 Python Agent 之间通过 HTTP 接口传输结构化数据 |
| 版本管理 | Git + GitLab | 团队协作、提交记录、CI/CD 与项目归档 |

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

## AI 使用边界与核心手写说明

根据课程要求，本项目中以下三类逻辑属于核心业务能力，需要由团队成员理解并手写完成，AI 只能辅助解释思路、生成伪代码或帮助排查非核心错误。

| 核心能力 | 所属模块 | 手写重点 |
|---|---|---|
| 简历筛选的多维度加权评分 | 招聘 / 简历筛选 | 权重设计、维度计算、总分计算、推荐状态判断 |
| 面试排期的约束满足算法 | 面试排期 | 时间段枚举、冲突判断、会议室和面试官约束、最早可行时间选择 |
| 薪资查询的权限校验 | 员工服务 / 薪资查询 | 角色判断、本人查询、直属下属判断、敏感数据访问控制 |

Agent 可以参与自然语言理解、简历信息抽取、制度问答和推荐理由生成，但不能直接决定最终评分、排名、录用结论或敏感数据访问权限。系统设计上将“AI 解释能力”和“后端确定性业务规则”分离，保证核心业务逻辑可解释、可测试、可追溯。

## 项目亮点

- **Agent 工作流完整**：覆盖意图识别、权限校验、工具调用、流程推进和结果生成。
- **业务场景真实**：围绕企业 HR 的招聘、员工服务和审批流程展开。
- **RAG 知识库增强**：支持企业制度文档检索，减少模型幻觉。
- **权限控制清晰**：不同角色访问不同数据，体现企业级系统设计思维。
- **可展示性强**：适合通过 Web 页面展示问答、上传、评分、排期和报告生成效果。
- **算法部分可手写**：简历评分、面试排期和权限校验均可独立实现，不完全依赖 AI 生成。
- **贴合 A4 选题要求**：覆盖员工自助查询、HR 智能筛选、面试排期和报表生成，突出 LangGraph + 多工具调用 + RAG + 结构化输出。

## 项目目录结构

当前项目推荐按前后端、Agent、数据库和文档分层组织，便于团队成员协作开发。

```text
智聘云枢/
├── README.md
├── requirements.txt                 # Python 前端 / Agent 统一依赖
├── .gitignore
├── backend/                         # Java Spring Boot 后端
│   ├── src/main/java/com/hragent/
│   │   ├── common/                  # 统一返回结果等公共类
│   │   ├── config/                  # 跨域、RestTemplate、Swagger 等配置
│   │   ├── controller/              # REST 接口层
│   │   ├── dto/                     # 请求和响应 DTO
│   │   ├── entity/                  # 数据库实体类
│   │   ├── mapper/                  # MyBatis-Plus Mapper
│   │   ├── service/                 # 业务接口
│   │   └── service/impl/            # 业务实现
│   ├── src/main/resources/
│   │   └── application.yml          # 本地配置，不建议提交真实密码
│   ├── database/
│   │   └── hr-agent.sql             # 数据库建表与演示数据
│   ├── pom.xml
│   └── mvnw.cmd
├── frontend/                        # Streamlit 前端
│   ├── app.py
│   ├── pages/
│   └── src/api.py                   # 前端统一接口封装
├── agent_workflow/                  # LangGraph Agent 工作流
│   ├── backend/agent/
│   │   ├── workflow.py              # run_agent() 工作流入口
│   │   ├── tools.py                 # Agent 工具函数
│   │   ├── tool_router.py           # 工具路由
│   │   ├── intent_recognizer.py     # 意图识别
│   │   └── state.py                 # 工作流状态
│   ├── frontend/chat_app.py         # Agent 独立聊天页面
│   └── requirements.txt
├── rag/                             # 企业制度知识库
│   ├── knowledge/
│   ├── loader.py
│   ├── splitter.py
│   ├── vector_store.py
│   └── retriever.py
├── docs/                            # 接口文档、设计文档、AI 使用记录等
└── scripts/                         # 本地启动、检查、部署脚本
```

## 工作流与前端融合

当前本地代码已经分成两部分：

```text
智聘云枢/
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

### 一、后端运行环境

启动 Java 后端前，请先确认本机已安装以下环境：

| 环境 | 说明 |
|---|---|
| JDK | 建议使用 JDK 17 或以上版本 |
| MySQL | 建议使用 MySQL 8.x |
| Maven | 项目已提供 Maven Wrapper，可直接使用 `mvnw.cmd` |
| Git | 用于拉取项目代码和提交版本记录 |

### 二、拉取项目代码

```powershell
git clone <your-gitlab-repository-url>
cd 智聘云枢
git pull --rebase origin main
```

### 三、导入数据库

后端运行前需要先创建并导入项目数据库。推荐使用 MySQL Workbench 导入：

```text
backend/database/hr-agent.sql
```

也可以使用命令行导入：

```powershell
mysql -u root -p hr_agent < backend/database/hr-agent.sql
```

导入完成后，确认数据库中至少存在以下核心表：

```text
sys_user
leave_request
workflow_instance
workflow_record
salary_record
recruit_job
candidate
resume_profile
resume_score
resume_recommendation
interviewer_availability
interview_room
interview_schedule
```

### 四、配置后端 application.yml

由于每个成员本机的 MySQL 密码、端口和 Agent 地址可能不同，真实的 `application.yml` 不建议提交到 GitLab。请根据模板自行创建本地配置。

配置文件路径：

```text
backend/src/main/resources/application.yml
```

参考配置：

```yaml
server:
  port: 8081
  address: 0.0.0.0

spring:
  datasource:
    url: jdbc:mysql://localhost:3306/hr_agent?useUnicode=true&characterEncoding=utf-8&serverTimezone=Asia/Shanghai
    username: root
    password: 请改成你自己的MySQL密码
    driver-class-name: com.mysql.cj.jdbc.Driver

mybatis-plus:
  configuration:
    log-impl: org.apache.ibatis.logging.stdout.StdOutImpl
  global-config:
    db-config:
      id-type: auto

resume-agent:
  parse-url: http://localhost:8000/agent/resume/parse
  explain-url: http://localhost:8000/agent/resume/explain
```

注意：`application.yml` 中的数据库密码需要改成本机 MySQL 密码。如果本地没有启动 Agent 服务，简历 Agent 联调相关接口可能无法正常调用。

### 五、启动 Java 后端

进入后端目录：

```powershell
cd backend
```

编译项目：

```powershell
.\mvnw.cmd clean compile
```

启动后端：

```powershell
.\mvnw.cmd spring-boot:run
```

启动成功后，后端默认访问地址为：

```text
http://localhost:8081
```

Swagger 接口文档地址：

```text
http://localhost:8081/swagger-ui/index.html
```

### 六、后端接口测试顺序

推荐按照以下顺序测试后端核心流程。

#### 1. 用户登录

```text
POST /api/user/login
```

示例请求：

```json
{
  "username": "zhangsan",
  "password": "123456"
}
```

#### 2. 创建请假申请

```text
POST /api/leave/create
```

示例请求：

```json
{
  "userId": 1,
  "startTime": "2026-07-20",
  "endTime": "2026-07-21",
  "reason": "个人事务"
}
```

创建成功后，会生成一条请假记录，并自动创建对应的审批流程。

#### 3. 查询待审批流程

```text
GET /api/workflow/pending/{approverId}
```

示例：

```text
GET /api/workflow/pending/2
```

其中 `2` 表示主管用户 ID。

#### 4. 审批请假流程

```text
POST /api/workflow/approve
```

示例请求：

```json
{
  "workflowId": 1,
  "approverId": 2,
  "result": "PASS",
  "comment": "同意请假"
}
```

审批通过后：

```text
workflow_instance 状态变为 FINISHED
leave_request 状态变为 APPROVED
workflow_record 中新增审批记录
```

#### 5. 薪资权限校验

```text
GET /api/salary/query?operatorId=1&targetUserId=1
```

权限规则：

```text
员工只能查询自己的薪资；
主管只能查询直属下属的薪资；
HR 可以查询员工薪资；
管理员可以查询所有薪资；
其他情况拒绝访问。
```

当前 Sprint 阶段使用 `operatorId` 模拟当前登录用户。正式版本中应从 JWT Token 中解析当前用户身份，避免前端伪造操作人 ID。

#### 6. 招聘与候选人流程

创建岗位：

```text
POST /api/recruit/create
```

创建候选人：

```text
POST /api/candidate/create
```

简历解析：

```text
POST /api/resume/profile/parse/{candidateId}
```

简历评分：

```text
POST /api/resume/score/calculate/{candidateId}
```

生成推荐理由：

```text
POST /api/resume/recommendation/generate/{candidateId}
```

查询候选人详情：

```text
GET /api/candidate/evaluation/detail/{candidateId}
```

说明：简历筛选模块设计为 Agent 与后端协作。Agent 负责解析简历和生成解释，后端负责多维度加权评分、排名和状态判断。当前如果 Agent REST API 尚未启动，可使用本地解析器或 Mock 数据作为演示兜底。

### 七、Agent 联调说明

后端预留了以下 Agent 调用地址：

```yaml
resume-agent:
  parse-url: http://localhost:8000/agent/resume/parse
  explain-url: http://localhost:8000/agent/resume/explain
```

当 Agent 服务运行在本机时，地址保持为：

```text
http://localhost:8000
```

当 Agent 服务运行在其他成员电脑上时，需要将 `localhost` 改为对方电脑的局域网 IP，例如：

```yaml
resume-agent:
  parse-url: http://192.168.1.25:8000/agent/resume/parse
  explain-url: http://192.168.1.25:8000/agent/resume/explain
```

Java 后端期望 Agent 服务提供以下 REST API：

```text
GET  /health
POST /agent/resume/parse
POST /agent/resume/explain
```

联调前请确认：

```text
1. Agent 服务已经启动；
2. 浏览器可以访问 http://localhost:8000/health；
3. Java 后端 application.yml 中的 Agent 地址正确；
4. 请求和返回 JSON 字段与后端 DTO 保持一致。
```

当前注意事项：

```text
如果 agent_workflow/backend/agent/api.py 文件不存在，则无法通过
python -m uvicorn agent_workflow.backend.agent.api:app --host 127.0.0.1 --port 8000 --reload
启动 FastAPI 服务。

这种情况说明 Agent 端暂未提供 FastAPI 对外接口，需要 Agent 模块补充 API 入口文件，或由后端临时使用 Mock / 本地解析器完成演示。
```

如果只是运行现有 Agent 页面，可以使用：

```powershell
streamlit run .\agent_workflow\frontend\chat_app.py
```

该方式通常会启动 Streamlit 页面：

```text
http://localhost:8501
```

但需要注意，Streamlit 页面不等于 REST API。Java 后端无法直接通过 `/agent/resume/parse` 调用一个只有页面入口的 Agent。

### 八、前后端联调说明

后端启动后，前端应通过后端 API 调用业务接口。

本机联调时，前端后端地址为：

```text
http://localhost:8081
```

局域网联调时，需要将前端请求地址改为后端电脑的 IPv4 地址，例如：

```text
http://192.168.1.20:8081
```

后端已配置跨域访问。若其他成员无法访问后端，请检查：

```text
1. 后端是否正常启动；
2. server.address 是否配置为 0.0.0.0；
3. Windows 防火墙是否允许 8081 端口；
4. 前端 BASE_URL 是否写成后端电脑的真实 IP；
5. 两台电脑是否连接同一局域网。
```

### 九、常见问题

#### 1. 端口 8081 被占用

查看端口占用：

```powershell
netstat -ano | findstr :8081
```

结束进程：

```powershell
taskkill /PID 进程号 /F
```

#### 2. 数据库连接失败

重点检查：

```text
MySQL 服务是否启动；
hr_agent 数据库是否存在；
application.yml 中 username 和 password 是否正确；
数据库端口是否为 3306。
```

#### 3. Swagger 打不开

确认后端是否启动成功，并访问：

```text
http://localhost:8081/swagger-ui/index.html
```

#### 4. 接口返回 404

常见原因：

```text
请求路径写错；
Controller 上的 @RequestMapping 路径不一致；
后端没有重新启动；
访问了错误端口。
```

#### 5. 接口返回 405

说明请求方法错误，例如接口要求 POST，但前端使用了 GET。

#### 6. 接口返回 500

查看后端终端最后几行异常日志，常见原因包括：

```text
数据库字段不匹配；
请求 JSON 字段为空；
查询数据不存在；
空指针异常；
业务状态不合法。
```

#### 7. Agent 连接失败

如果后端调用 Agent 时出现连接失败，请检查：

```text
Agent 服务是否启动；
8000 端口是否监听；
application.yml 中 Agent 地址是否正确；
Agent 是否提供 /agent/resume/parse 和 /agent/resume/explain 接口；
如果 Agent 在其他电脑上运行，是否使用了对方真实 IP。
```

### 十、推荐启动顺序

完整联调时，推荐按以下顺序启动：

```text
1. 启动 MySQL
2. 导入或确认 hr_agent 数据库
3. 启动 Agent 服务
4. 启动 Java 后端服务
5. 启动前端页面
6. 通过 Swagger 或前端页面测试完整流程
```

如果暂时不联调 Agent，可以先启动：

```text
MySQL → Java 后端 → Swagger / 前端
```

保证登录、请假审批、薪资权限、岗位候选人、面试排期等基础功能稳定可用。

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