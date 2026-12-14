# 架构和分工

## 系统怎么串起来

这个项目是一个多模块的 HR 招聘助手。主链路如下：

```text
用户
  -> Streamlit 前端
  -> frontend/src/api.py
  -> Spring Boot 后端 / Python Agent
  -> MySQL / Redis 读缓存 / RAG / Agent 工具
  -> 结构化结果
  -> 前端展示
```

招聘业务的理想流程：

```text
HR 登录
  -> 新增或导入岗位 JD
  -> 上传候选人简历
  -> 解析简历并入库
  -> 计算岗位匹配评分
  -> 生成面试问题
  -> 安排面试
  -> 查看招聘看板
  -> 使用 AI 助手查询招聘和制度问题
```

## 分工边界

### 前端

负责：

- `frontend/app.py`
- `frontend/pages/`
- `frontend/src/`
- `frontend/tests/`
- 页面交互、登录状态、缓存刷新、字段适配、友好错误提示和前端回归测试。

不负责：

- 后端服务里的业务判断。
- 数据库表结构。
- Agent/RAG 的算法和提示词策略。

### 后端

负责：

- `backend/`
- 登录、权限、招聘岗位、简历上传、候选人查询、评分、推荐、面试排期、看板接口。
- 数据库 schema、seed 数据和 Swagger 文档。

不负责：

- Streamlit 页面实现。
- 前端本地展示兜底。
- Agent 提示词或 RAG 检索算法。

### Agent / RAG

负责：

- `agent_workflow/`
- `rag/`
- 简历结构化抽取、推荐解释、风险提示、制度问答、工具路由和 RAG 检索。

不负责：

- 最终评分、排名和筛选结论。
- 前端展示字段的最终样式。
- 数据库持久化。

### 文档 / 测试

负责：

- `docs/`
- 验收记录、联调清单、测试报告、演示步骤、问题复盘。

不直接改业务代码，除非用户明确要求。

## 接口边界

前端统一入口：

```text
frontend/src/api.py
```

页面需要业务数据时，先看 `src.api` 有没有导出，再看对应领域模块。不要在页面里直接写 HTTP 请求。

后端统一响应：

```json
{
  "code": 200,
  "message": "success",
  "data": {}
}
```

Agent 返回给前端前，要转成页面好展示的结构。页面不应该理解 Agent 内部状态机细节。

## 本地运行约定

前端：

```powershell
.venv\Scripts\python.exe -m streamlit run frontend\app.py --server.port 8501
```

后端默认地址：

```text
http://localhost:8081
```

Agent 服务默认地址：

```text
http://localhost:8000
```

后端或 Agent 暂时不可用时，前端可以保留友好兜底，但不能把写操作伪装成已经成功入库。
