# 智企云枢前端

本目录是“智企云枢”企业 HR Agent 平台的 Streamlit 前端，负责页面交互、登录会话、接口适配、数据展示和前端测试。招聘业务数据以后端和 MySQL 为准；前端不负责数据库持久化，也不会在真实写操作失败后伪造成功结果。

## 业务主线

```text
真实账号登录
  -> 新增或导入岗位 JD
  -> 上传候选人简历
  -> 查看解析、评分与推荐结果
  -> 在人才储备池跨岗位搜索、筛选和比较候选人
  -> 生成面试问题
  -> 自动安排面试
  -> 查看招聘工作台
```

企业制度问答保留在 AI 招聘助手中，流程中心聚焦候选人评分与面试安排。

## 技术栈

- Python 3.10+
- Streamlit 1.36+
- pandas
- Plotly
- requests
- `unittest` 与 Streamlit AppTest

依赖声明位于 `frontend/requirements.txt`。

## 目录结构

```text
frontend/
├── app.py                         招聘工作台入口
├── pages/                         Streamlit 多页面
├── src/
│   ├── api.py                     兼容门面，对外集中暴露前端业务 API
│   ├── api_client.py              HTTP 请求、令牌、超时和错误分类
│   ├── auth_api.py                登录与用户接口
│   ├── jobs_api.py                岗位 JD 接口
│   ├── resume_api.py              简历上传与查询接口
│   ├── candidate_api.py           候选人评估接口
│   ├── interview_api.py           面试问题与排期接口
│   ├── dashboard_api.py           招聘看板接口
│   ├── agent_api.py               AI 对话结果适配
│   ├── cached_api.py              按令牌和刷新标识隔离的读取缓存
│   ├── state.py                   登录状态和用户级页面状态
│   ├── normalizers.py             后端字段标准化
│   ├── workbench.py               工作台与人才库筛选排序逻辑
│   └── styles.py                  全局样式与侧边栏
├── tests/                         编译、API、状态和页面回归测试
└── requirements.txt               前端运行依赖
```

`frontend/src/api.py` 是页面可使用的统一兼容门面。新增接口应先放入对应的领域模块，再由门面按需导出；不要在页面中直接散落 `requests.get()` 或 `requests.post()`。

## 页面清单

| 文件 | 页面 | 主要功能 |
| --- | --- | --- |
| `app.py` | 招聘工作台 | 招聘汇总、漏斗、评分分布和状态统计 |
| `pages/1_Login.py` | 登录页 | 使用数据库账号登录，保存后端返回的用户、角色和令牌 |
| `pages/2_AI_Chat.py` | AI 招聘助手 | 通过底部聊天输入完成企业制度问答、招聘问答和多轮上下文交互 |
| `pages/3_Workflows.py` | 评分与面试 | 岗位匹配评分、面试问题和自动排期 |
| `pages/4_File_Upload.py` | 简历接收中心 | 选择数据库岗位、上传简历、展示持久化解析与评分结果 |
| `pages/5_Dashboard.py` | 旧看板兼容入口 | 完成鉴权后跳转到唯一的 `app.py` 招聘工作台，不再维护重复看板 |
| `pages/6_System_Status.py` | 系统状态 | 汇总后端与 Agent 服务状态，不展示原始地址或敏感错误信息 |
| `pages/7_Job_JD.py` | 岗位 JD 管理 | 查询、新增、修改和批量导入数据库岗位 |
| `pages/8_Talent_Pool.py` | 人才储备池 | 跨岗位汇总真实候选人，支持搜索、筛选、排序和详情查看 |

## 界面与交互约定

- 未登录用户只能访问独立登录页，登录后按真实角色进入对应工作区。
- 侧边栏按工作区、招聘流程和系统分组，并标识当前页面。
- 岗位 JD、简历接收、评分与面试使用统一的三步流程提示，并在成功或空状态下提供下一步入口。
- 人才储备池聚合各岗位的真实候选人评分列表；筛选条件变化后保留在当前页面，详情按候选人 ID 查询。
- AI 助手使用页面底部原生聊天输入框，限制单次输入长度并防止重复提交。
- 页面支持键盘焦点、窄屏换行和减少动态效果等无障碍偏好。

## 数据与登录原则

### 真实身份

- 登录调用 `POST /api/user/login`。
- 登录成功后，用户、角色和令牌保存在 `st.session_state`，并写入 8 小时有效的同站点签名 Cookie，浏览器刷新后可恢复会话。
- 页面切换使用 `st.switch_page()`，避免重新创建会话。
- 切换账号、退出或令牌失效时，会清理签名 Cookie，以及上一位用户的聊天、岗位选择、面试和页面缓存状态。
- 正式部署应设置稳定的 `FRONTEND_AUTH_COOKIE_SECRET` 并启用 HTTPS；如需 HttpOnly 会话，应由后端提供刷新令牌或服务端会话接口。
- HTTP 401 表示登录失效，HTTP 403 表示当前账号无权执行操作，两者不能当作“暂无数据”。

### 真实业务数据

- 岗位、候选人、评分、推荐、面试排期和招聘看板以后端返回为准。
- 新增岗位、上传简历和安排面试等写操作失败时，不生成本地成功记录。
- 接口正常返回空列表时显示业务空态；连接失败、权限失败和返回结构错误分别显示对应提示。
- 页面不能向用户展示令牌、密码、原始响应、堆栈或调试信息。

仓库中仍保留 `mock_data.py`、`local_resume_api.py`、`demo_agent_adapter.py` 和部分旧版本地辅助函数，用于历史兼容或定向测试。它们不属于当前招聘页面的数据链路，也不能作为前后端联调成功的证据。

## 当前主要接口

| 功能 | 方法与路径 |
| --- | --- |
| 登录 | `POST /api/user/login` |
| 岗位列表 | `GET /api/recruit/list` |
| 新增岗位 | `POST /api/recruit/create` |
| 修改岗位 | `PUT /api/recruit/{jobId}` |
| 导入岗位 JD | `POST /api/recruit/import` |
| 上传简历 | `POST /api/resume/upload` |
| 简历列表与详情 | `GET /api/resume/list`、`GET /api/resume/detail/{resumeId}` |
| 岗位候选人评估 | `GET /api/candidate/evaluation/job/{jobId}` |
| 候选人评估详情 | `GET /api/candidate/evaluation/detail/{candidateId}` |
| 生成面试问题 | `POST /api/agent/chat`（`intent=interview_question`） |
| 自动安排面试 | `POST /api/interview/schedule/auto` |
| 岗位面试安排 | `GET /api/interview/schedule/job/{jobId}` |
| 招聘看板 | `GET /api/dashboard/recruitment` |
| AI 对话 | `POST /api/agent/chat` |

AI 招聘助手和面试问题生成均由前端调用 Java 后端的 `/api/agent/chat`。Java 后端再按业务需要访问 Agent/RAG，前端不绕过后端直接调用 Agent/RAG 或执行业务写入。

后端统一响应结构应为：

```json
{
  "code": 200,
  "message": "success",
  "data": {}
}
```

新增公开字段使用 camelCase，例如 `candidateId`、`jobId`、`candidateName` 和 `interviewTime`。

## 环境准备

只运行前端需要：

- 已创建项目根目录 `.venv`；
- 已安装 `frontend/requirements.txt`；
- Java 后端可通过 `http://localhost:8081` 访问，才能进行真实业务联调。

安装前端依赖：

```powershell
.venv\Scripts\python.exe -m pip install -r frontend\requirements.txt
```

完整项目还需要 MySQL、Java 17、Maven 和 Agent 依赖。相关模块的安装与配置由对应负责人维护。

## 一键启动完整项目

在项目根目录运行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_all_local.ps1
```

脚本会检查或启动 MySQL、Agent、Java 后端和 Streamlit，并在需要时提示输入本机 MySQL 密码。启动完成后访问：

```text
前端：http://localhost:8501/
后端 Swagger：http://localhost:8081/swagger-ui/index.html
Agent 健康检查：http://localhost:8000/health
```

不自动打开浏览器：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_all_local.ps1 -NoBrowser
```

停止由脚本启动的进程：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\stop_all_local.ps1
```

停止脚本只结束由启动脚本创建并记录的进程，不会结束启动前已经运行的外部服务。

## 单独启动前端

项目根目录执行：

```powershell
.venv\Scripts\python.exe -m streamlit run frontend\app.py --server.port 8501
```

如果 `8501` 已被占用：

```powershell
.venv\Scripts\python.exe -m streamlit run frontend\app.py --server.port 8502
```

前端默认地址配置为：

```text
FRONTEND_BACKEND_BASE_URL=http://localhost:8081
FRONTEND_AI_SERVICE_URL=http://localhost:8000
```

临时连接其他联调环境：

```powershell
$env:FRONTEND_BACKEND_BASE_URL="http://192.168.1.20:8081"
$env:FRONTEND_AI_SERVICE_URL="http://192.168.1.20:8000"
.venv\Scripts\python.exe -m streamlit run frontend\app.py --server.port 8501
```

不要把真实密码、JWT、API Key 或成员本机路径写入 README 或提交到 Git。

## 前端验证

在项目根目录运行：

```powershell
.venv\Scripts\python.exe -m compileall -q frontend frontend\pages frontend\src
.venv\Scripts\python.exe -m unittest frontend.tests.test_frontend_ci frontend.tests.test_personalized_interview_questions
```

只检查 Streamlit 是否可以启动：

```powershell
.venv\Scripts\python.exe -m unittest frontend.tests.test_frontend_ci.FrontendCITest.test_streamlit_app_starts
```

测试通过只能证明前端约定和页面回归正常。完整交付前仍需启动 MySQL、后端和 Agent，使用真实账号走一遍岗位、简历、评分、面试和看板流程。

## 常见问题

### 页面提示后端不可用

先检查：

```powershell
Invoke-WebRequest http://localhost:8081/v3/api-docs -UseBasicParsing
```

若无法访问，该模块不属于前端负责范围，请联系后端负责人检查 Java 服务和数据库连接。

### 登录后返回 401

令牌已失效或请求未携带有效令牌。重新登录后再操作；刚才的写操作不应被视为已写入数据库。

### 页面返回 403

当前账号角色没有接口权限。请确认使用了正确的 HR、主管或管理员测试账号；不要把 403 当作数据库空数据。

### 岗位或候选人为空

先区分页面是显示“数据库中暂无数据”，还是显示接口错误。只有接口成功返回空列表时，才表示数据库暂时没有对应记录。

### 切换页面后用户身份变化

当前页面应使用 `st.switch_page()` 并保持同一 Streamlit 会话。退出后重新登录；不要使用带旧 `?role=` 参数的历史链接作为真实登录入口。

## 代码边界

前端成员负责 `frontend/` 中的页面、状态、接口适配和测试。后端业务逻辑、数据库结构、Agent/RAG 实现和部署配置由对应成员负责；前端发现跨模块问题时应记录接口现象和复现步骤，再交给对应负责人处理。
