# 成员B：最小可运行 LangGraph 工作流

## 已实现流程

```text
用户输入
↓
意图识别 recognize_intent
↓
权限校验 check_permission
↓
工具路由 route_tool
↓
工具执行 run_*_tool
↓
回复生成 generate_answer
```

## 当前支持的意图

| 意图 | 触发示例 | 工具 |
| --- | --- | --- |
| policy_query | 公司报销政策是什么？ | query_policy_tool |
| leave_query | 我还有几天年假？ | query_leave_balance_tool |
| leave_apply | 我想请假三天 | create_leave_request_tool |
| resume_match | 帮我看简历和岗位匹配度 | resume_match_tool |

## AgentState 状态结构

| 字段 | 说明 |
| --- | --- |
| user_input | 用户本轮输入 |
| user_id / user_role | 用户身份与角色 |
| history | 多轮对话历史 |
| intent | 当前识别出的核心意图 |
| intent_confidence / intent_reason | 意图置信度与识别原因 |
| slots | 从输入中抽取出的业务参数 |
| missing_slots | 当前意图还缺少的信息 |
| waiting_for_slots | 是否正在等待用户补充信息 |
| pending_intent / pending_slots / pending_missing_slots | 多轮对话中挂起的意图、已收集参数和仍缺少的信息 |
| auth_passed / auth_message | 权限校验结果 |
| route_target / route_reason | 工具路由目标和路由原因 |
| tool_name / tool_args / tool_result | 工具名称、工具参数和执行结果 |
| final_answer | 最终返回给用户的回复 |
| trace | 工作流节点记录 |

## 模块说明

- `backend/agent/intent_recognizer.py`：第 3 步意图识别模块，负责识别核心意图、生成置信度、抽取槽位、检查缺失信息。
- `backend/agent/tool_router.py`：第 4 步工具路由模块，负责根据意图选择工具、构造工具参数、执行已选工具。
- `backend/agent/workflow.py`：LangGraph 编排层，只负责把意图识别、权限校验、槽位检查、工具路由、回复生成串起来。

## 多轮对话示例

```text
用户：我要请假
系统：还需要补充：请假天数、开始日期。例如：请三天，从明天开始。
用户：三天，从明天开始
系统：请假申请已生成，等待主管审批。申请编号：LR-0001。类型：年假，开始日期：明天，天数：3 天。
```

## 聊天页面联调

`frontend/chat_app.py` 已经接入多轮状态管理：

- 页面保存 `pending_context`，用于记录上一轮挂起的意图和已收集槽位。
- 用户补充信息时，页面会把 `pending_context` 和聊天历史一起传给 `run_agent()`。
- 工作流完成工具调用后，页面会自动清空挂起状态。
- 左侧流程状态区展示当前意图、置信度、缺失信息、是否等待补充、工具路由原因。

## 运行方式

先安装依赖：

```bash
pip install -r requirements.txt
```

运行 demo：

```bash
python -m backend.agent.demo "我还有几天年假？"
python -m backend.agent.demo "帮我看这份 Java 简历和岗位匹配度" --role hr
```

运行聊天页面：

```bash
streamlit run frontend/chat_app.py --global.developmentMode=false
```

## 后续接入点

- 成员C完成 RAG 知识库后，替换 `query_policy_tool`。
- 成员D完成业务后端后，替换 `query_leave_balance_tool` 和 `create_leave_request_tool`。
- 成员A完成聊天页面后，页面调用 `run_agent()` 即可得到意图、工具名和最终回复。
