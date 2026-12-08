# Sprint 2 核心函数覆盖率报告

> 生成日期：2026-07-14  
> 门禁：核心函数单元测试覆盖率 ≥60%

## 覆盖范围

本报告只统计 Sprint 2 中与个人负责功能直接相关、且可在本地无外部服务条件下稳定验证的核心模块：

- `frontend/src/api_client.py`：后端错误归类、401 鉴权失败处理；
- `frontend/src/agent_api.py`：Agent 调用适配与错误状态传递；
- `frontend/src/state.py`：登录状态和 Agent 会话清理；
- `agent_workflow/backend/agent/api.py`：Agent HTTP 契约、意图分类与制度问答路由；
- `agent_workflow/backend/agent/llm_intent_classifier.py`：规则优先、LLM 兜底、置信度和响应 JSON 校验。

未将页面脚本、演示数据、历史工具库和外部模型/数据库依赖模块纳入此门禁分母；这些模块需要各自的集成或端到端测试，不能用本报告替代。

## 执行结果

| 模块 | 覆盖率 |
| --- | ---: |
| Agent HTTP 接口 | 76% |
| LLM 意图分类器 | 85% |
| 前端 Agent API 适配 | 72% |
| 前端 HTTP 客户端 | 83% |
| 前端会话状态 | 63% |
| **核心模块合计** | **77%** |

结论：**77% ≥ 60%，通过 Sprint 2 核心函数覆盖率门禁。**

## 覆盖的关键场景

- 规则能够识别批量筛选、JD 解析、简历解析和简历+面试组合请求；
- 单关键词请求在未开启 LLM 时走规则兜底；
- 歧义请求可接受高置信度 LLM 分类，非法 LLM 意图会被拒绝；
- LLM JSON 响应、置信度截断、网络请求超时参数均有单元测试；
- 401 鉴权错误、前端会话清理、Agent API 错误传递和长面试题展示仍纳入前端回归。

## 复现命令

先安装开发依赖：

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

再运行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_sprint2_coverage.ps1
```

报告输出：

- `coverage.xml`：可供 IDE/CI 读取的 XML 报告；
- `htmlcov/index.html`：本地浏览器查看的明细报告。

这两类生成文件已加入 `.gitignore`，每次验收前重新运行脚本即可得到新的结果。
