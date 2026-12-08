# 智企云枢 HR Agent 工作流说明

本项目实现了一个面向企业招聘与员工服务场景的 HR Agent 原型。当前重点完成的是成员B负责的 Agent 工作流、意图识别、工具路由、多轮对话补全和聊天页面联调。

## 功能概览

当前 Agent 支持 4 个核心意图：

| 意图 | 示例输入 | 调用工具 |
| --- | --- | --- |
| `policy_query` | 公司报销政策是什么？ | `query_policy_tool` |
| `leave_query` | 我还有几天年假？ | `query_leave_balance_tool` |
| `leave_apply` | 我想请三天年假 | `create_leave_request_tool` |
| `resume_match` | 帮我看简历和岗位匹配度 | `resume_match_tool` |

## 工作流实现思路

LangGraph 工作流采用节点式编排，每个节点只负责一个清晰任务：

```text
用户输入
↓
recognize_intent       意图识别与槽位抽取
↓
check_permission       权限校验
↓
check_required_slots   缺失信息检查
↓
select_tool            工具路由
↓
run_tool               工具执行
↓
generate_answer        生成最终回复
```

核心代码位于：

```text
backend/agent/
├── state.py              # AgentState 状态结构
├── intents.py            # 意图定义、关键词、槽位规则
├── intent_recognizer.py  # 意图识别模块
├── tool_router.py        # 工具路由模块
├── tools.py              # mock 工具实现
├── workflow.py           # LangGraph 工作流编排
└── demo.py               # 命令行演示入口
```

## 状态结构设计

工作流通过 `AgentState` 在节点之间传递上下文，主要字段包括：

| 字段 | 说明 |
| --- | --- |
| `user_input` | 用户本轮输入 |
| `user_id` / `user_role` | 用户编号和角色 |
| `history` | 多轮聊天历史 |
| `intent` | 当前识别出的意图 |
| `intent_confidence` | 意图识别置信度 |
| `intent_reason` | 意图识别原因 |
| `slots` | 从用户输入中抽取出的业务参数 |
| `missing_slots` | 当前意图还缺少的信息 |
| `waiting_for_slots` | 是否正在等待用户补充信息 |
| `pending_intent` | 被挂起、等待补全的意图 |
| `pending_slots` | 已经收集到的槽位 |
| `pending_missing_slots` | 仍然缺失的槽位 |
| `auth_passed` / `auth_message` | 权限校验结果 |
| `route_target` / `route_reason` | 工具路由目标和原因 |
| `tool_name` / `tool_args` / `tool_result` | 工具名称、参数和执行结果 |
| `final_answer` | 返回给用户的最终回复 |

## 多轮对话补全

如果用户输入缺少必要信息，工作流不会直接调用工具，而是先追问缺失字段，并把当前任务保存为挂起状态。

示例：

```text
用户：我要请假
系统：还需要补充：请假天数、开始日期。例如：请三天，从明天开始。

用户：三天，从明天开始
系统：请假申请已生成，等待主管审批。申请编号：LR-0001。类型：年假，开始日期：明天，天数：3 天。
```

实现方式：

- `intent_recognizer.py` 判断是否存在 `pending_intent`。
- 如果存在挂起意图，下一轮输入会优先用于补全上一轮槽位。
- `check_required_slots` 判断槽位是否完整。
- 槽位完整后进入 `select_tool` 和 `run_tool`。
- 聊天页面在工具执行完成后清空挂起状态。

## 工具路由设计

工具路由由 `tool_router.py` 负责，主要完成三件事：

1. 根据 `intent` 找到对应工具。
2. 根据 `slots` 构造 `tool_args`。
3. 执行已选择的工具并写入 `tool_result`。

当前工具均为 mock 实现，后续可以替换为真实接口：

```text
query_policy_tool          后续接入成员C的 RAG 知识库
query_leave_balance_tool   后续接入成员D的假勤数据接口
create_leave_request_tool  后续接入成员D的请假申请接口
resume_match_tool          后续扩展为简历岗位多维评分算法
```

## 聊天页面

聊天页面位于：

```text
frontend/chat_app.py
```

页面功能：

- 选择用户身份：员工、HR、管理员
- 输入用户编号
- 快捷问题按钮
- 聊天消息展示
- 多轮补全状态保存
- 左侧展示意图、置信度、缺失信息、工具路由原因

## 运行方式

安装依赖：

```bash
pip install -r requirements.txt
```

运行命令行 demo：

```bash
python -m backend.agent.demo "我还有几天年假？"
python -m backend.agent.demo "我想请三天年假"
python -m backend.agent.demo "帮我看这份 Java 简历和岗位匹配度" --role hr
```

运行聊天页面：

```bash
streamlit run frontend/chat_app.py --global.developmentMode=false
```

打开页面：

```text
http://localhost:8501
```

## 演示建议

可以按以下顺序展示：

1. 输入“公司报销政策是什么？”展示政策问答意图。
2. 输入“我还有几天年假？”展示假期查询工具。
3. 输入“我要请假”，展示缺失信息追问。
4. 继续输入“三天，从明天开始”，展示多轮补全和请假申请生成。
5. 使用员工身份输入“帮我看简历和岗位匹配度”，展示权限拦截。
6. 切换 HR 身份后再次输入简历匹配问题，展示工具路由成功。

## 后续扩展方向

- 接入真实 RAG 知识库，替换政策问答 mock 工具。
- 接入业务后端接口，替换假勤查询和请假申请 mock 工具。
- 扩展简历岗位匹配评分算法。
- 增加面试排期、候选人评估报告等 HR 场景。
