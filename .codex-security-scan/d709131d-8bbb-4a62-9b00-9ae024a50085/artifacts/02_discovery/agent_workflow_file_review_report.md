# Agent Workflow File-Review Discovery Report

Scope: `agent_workflow` permission checks, intent recognition, tool routing, and mock business tools.

## Candidates

### CS-AW-001 - 客户端可控 user_id/user_role 导致工资条跨员工披露

- Disposition: `reportable`
- Affected locations: `agent_workflow/frontend/chat_app.py:91-92`, `agent_workflow/frontend/chat_app.py:51-59`, `agent_workflow/frontend/chat_app.py:129`, `agent_workflow/frontend/chat_app.py:149`, `agent_workflow/backend/agent/workflow.py:19-37`, `agent_workflow/backend/agent/workflow.py:174-185`, `agent_workflow/backend/agent/intents.py:49-57`, `agent_workflow/backend/agent/intents.py:155-156`, `agent_workflow/backend/agent/intents.py:230-242`, `agent_workflow/backend/agent/tool_router.py:112-118`, `agent_workflow/backend/agent/tools.py:112-155`, `agent_workflow/backend/agent/tools.py:206-218`, `agent_workflow/backend/agent/workflow.py:92-106`
- Attacker-controlled source: Streamlit 侧栏身份选择、用户编号输入框，以及聊天文本中的目标员工号/姓名。
- Broken control/sink: 工资授权信任前端传入的 `user_id` / `user_role`；对象级校验只比较同样可伪造的字段，随后返回工资明细。
- Impact: 普通用户可冒充管理员、主管或目标员工读取工资条、扣款和实发工资。
- Plausibility: 前端值直接进入 `run_agent` 状态，`check_permission` 只做角色级检查，`query_salary_tool` 使用传入字段执行访问判断。
- Closest control/counterevidence: HR 角色被拒绝，但 employee/admin/manager 字符串仍由客户端选择；没有服务端会话或员工目录绑定。
- Candidate-local validation evidence: 静态数据流闭环成立；动态 PoC 因本机 Python 不可用未执行。
- Candidate-local attack-path facts: 攻击者选择管理员或伪造目标员工编号，发送工资查询，最终回复输出工资明细。

### CS-AW-002 - 客户端可控 user_id 导致他人假期余额披露

- Disposition: `reportable`
- Affected locations: `agent_workflow/frontend/chat_app.py:91-92`, `agent_workflow/frontend/chat_app.py:51-59`, `agent_workflow/frontend/chat_app.py:98`, `agent_workflow/frontend/chat_app.py:129`, `agent_workflow/frontend/chat_app.py:149`, `agent_workflow/backend/agent/workflow.py:19-37`, `agent_workflow/backend/agent/workflow.py:174-185`, `agent_workflow/backend/agent/intents.py:31-39`, `agent_workflow/backend/agent/intents.py:134-136`, `agent_workflow/backend/agent/tool_router.py:106-107`, `agent_workflow/backend/agent/tool_router.py:139-140`, `agent_workflow/backend/agent/tools.py:15-20`, `agent_workflow/backend/agent/tools.py:93-95`, `agent_workflow/backend/agent/workflow.py:75-79`
- Attacker-controlled source: Streamlit 用户编号输入框。
- Broken control/sink: `leave_query` 没有后端身份绑定或对象级授权；工具以传入 `user_id` 作为查询键。
- Impact: 普通用户可读取其他员工年假/病假余额。
- Plausibility: 前端 `user_id` 到 `MOCK_LEAVE_BALANCE.get(user_id)` 没有任何认证主体转换或范围校验。
- Closest control/counterevidence: `check_permission` 对 `leave_query` 的角色级放行覆盖 employee/hr/manager/admin；没有更近控制。
- Candidate-local validation evidence: 静态数据流闭环成立；动态 PoC 因本机 Python 不可用未执行。
- Candidate-local attack-path facts: 攻击者把侧栏用户编号改为目标员工编号并询问年假余额，最终回复披露余额。

### CS-AW-003 - 客户端可控 user_id 导致可代他人创建请假申请

- Disposition: `reportable`
- Affected locations: `agent_workflow/frontend/chat_app.py:91-92`, `agent_workflow/frontend/chat_app.py:51-59`, `agent_workflow/frontend/chat_app.py:129`, `agent_workflow/frontend/chat_app.py:149`, `agent_workflow/backend/agent/workflow.py:19-62`, `agent_workflow/backend/agent/workflow.py:174-185`, `agent_workflow/backend/agent/intents.py:40-48`, `agent_workflow/backend/agent/intents.py:137-150`, `agent_workflow/backend/agent/tool_router.py:108-109`, `agent_workflow/backend/agent/tool_router.py:142-149`, `agent_workflow/backend/agent/tools.py:98-109`, `agent_workflow/backend/agent/workflow.py:80-86`
- Attacker-controlled source: Streamlit 用户编号输入框和聊天文本中的请假参数。
- Broken control/sink: 请假创建工具未将申请主体绑定到已认证员工；信任前端传入的 `state.user_id`。
- Impact: 普通用户可为他人生成 `pending_approval` 请假申请，真实后端接入后可污染审批/考勤流程。
- Plausibility: `create_leave_request_tool` 直接读取 `state.user_id` 并返回申请编号；前置节点只检查角色和必填槽位。
- Closest control/counterevidence: required-slot 检查只保证天数/日期存在；没有主体合法性校验。
- Candidate-local validation evidence: 静态数据流闭环成立；动态 PoC 因本机 Python 不可用未执行。
- Candidate-local attack-path facts: 攻击者伪造目标用户编号并提交完整请假描述，工具生成目标主体的申请。

## Suppressed / Not Applicable Surfaces

- Tool-name injection: `tool_router.py` 使用固定 `TOOL_REGISTRY` 和 `get_tool_name(intent)` 映射；用户文本不能直接指定任意 handler。未发现任意工具名注入。
- RAG prompt injection crossing tool boundaries: `tools.py:60-90` 只在 `policy_query` 中调用 `answer_policy_question` 并返回文本；`rag/retriever.py:78-102` 将检索结果拼成回答，没有将检索文本送回意图识别或工具路由。未发现跨工具边界路径。
- Unsafe import/path manipulation: `tools.py:10-12` 与 `chat_app.py:11-13` 插入的是基于 `__file__` 的固定项目路径，未发现用户可控路径输入；作为硬化关注点但不产出候选。
