# 开发约定

## 文档怎么放

- `.agent/AGENTS.md` 只做入口，不写成长手册。
- 规则放在 `.agent/` 下对应文件里。
- `docs/` 里不要重复粘贴同一套协作规则，需要时链接到 `.agent/`。
- 文档过期就改原文，不另起一份“最终版”“新版”。

## 改动范围先说清

动手前用类似这样的说明：

```text
本次会修改：
- path/one
- path/two

本次不修改：
- backend/
- agent_workflow/

原因：
- 这次只处理前端适配，不改后端业务规则。
```

改动尽量小，别把无关重构混进来。

## API 字段

后端新增接口按这个结构返回：

```json
{
  "code": 200,
  "message": "success",
  "data": {}
}
```

新增公开字段用 camelCase，例如：

```text
userId
resumeId
candidateName
targetPosition
sourceChannel
matchScore
interviewTime
```

除非兼容旧接口，不新增 snake_case 字段。

## 前端

- 页面通过 `frontend/src/api.py` 或领域模块调用后端。
- 页面文件里不要直接写 `requests.get()` 或 `requests.post()`。
- 后端失败时，提示要像业务提示，不要像日志。
- 用户界面不要出现这些词或原始内容：

```text
mock
debug
JSON
code
Traceback
异常堆栈
测试数据
```

可接受的兜底表达：

```text
服务暂未连接，当前展示本地业务数据。
稍后可刷新重试。
当前功能可继续演示。
```

## 后端

- 前端联调前，先给 Swagger 或清楚的接口说明。
- 可以提交 `application-example.yml`，不要提交真实密码。
- 数据库 schema 和 seed 数据要能支撑本地演示。
- 不依赖某个成员电脑上的绝对路径、端口密码或私有环境。
- 业务逻辑放 Service，Controller 只做参数入口和返回。

## Agent / RAG

- Agent 输出要结构化，前端可以稳定解析。
- 简历证据必须来自简历或 JD，不要补写不存在的经历。
- 最终评分、状态和排名由后端决定。
- RAG 命中知识库时要带来源。
- RAG 或模型不可用时返回安全兜底，不要让页面崩。

## 验证

没有新鲜验证结果，不说“已完成”。

前端最小检查：

```powershell
.venv\Scripts\python.exe -m compileall -q frontend frontend\pages frontend\src
.venv\Scripts\python.exe -m unittest frontend.tests.test_frontend_ci
```

项目级检查，依赖齐时再跑：

```powershell
.venv\Scripts\python.exe -m compileall -q agent_workflow\backend frontend rag scripts
.venv\Scripts\python.exe scripts\smoke_test.py
```

后端常用检查：

```powershell
cd backend
.\mvnw.cmd test
```

## 提交信息

推荐：

```text
feat: 完善简历接收中心页面
feat: 新增简历上传接口
feat: 增加简历评分流程
test: 增加 Streamlit 页面 smoke test
docs: 整理团队协作约束
fix: 修复登录状态字段兼容问题
```

避免：

```text
update
修改
随便改改
final
test
```

## 交接

一次有意义的工作结束后，更新 `.agent/progress.md`。写清：

- 完成了什么。
- 还在进行什么。
- 下次从哪里接。
- 还有什么坑。
- 跑过哪些命令，结果怎样。
