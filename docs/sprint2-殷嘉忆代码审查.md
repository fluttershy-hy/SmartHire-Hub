# Sprint 2 殷嘉忆代码审查记录

> 被审查人：刘新宇  
> 审查人：殷嘉忆  
> 审查日期：2026 年 7 月 14 日  
> 复审确认日期：2026 年 7 月 15 日

## 一、Review 基本信息

- 审查模块：Streamlit 前端页面、接口适配、状态管理与联调交互
- 主要文件：
  - `frontend/app.py`
  - `frontend/pages/1_Login.py`
  - `frontend/pages/2_AI_Chat.py`
  - `frontend/pages/3_Workflows.py`
  - `frontend/pages/4_File_Upload.py`
  - `frontend/pages/5_Dashboard.py`
  - `frontend/pages/6_System_Status.py`
  - `frontend/pages/7_Job_JD.py`
  - `frontend/src/api.py`
  - `frontend/src/api_client.py`
  - `frontend/src/agent_api.py`
  - `frontend/src/state.py`
  - `frontend/src/styles.py`
  - `frontend/tests/test_frontend_ci.py`
  - `frontend/tests/test_personalized_interview_questions.py`

## 二、Review 发现的问题

| 序号 | 文件及位置 | 发现的问题 | 修改建议 | 处理结果 |
| --- | --- | --- | --- | --- |
| 1 | `frontend/pages/2_AI_Chat.py`，`build_chat_reply()`、`submit_message()` | 接口返回 401 后，`expire_current_user()` 会清除 `chat_messages`，但提交函数随后仍继续追加回复，AppTest 已复现 `AttributeError`。 | 401 后终止本次提交，或在追加消息前重新初始化状态；增加页面级 401 回归测试。 | 待修改 |
| 2 | `frontend/pages/4_File_Upload.py`，岗位加载错误处理 | 岗位接口返回 401 时只显示提示，没有统一清理失效登录状态。切换页面后可能继续保留过期令牌。 | 401 时调用统一登录失效处理，停止当前页面业务流程，并提供重新登录入口。 | 待修改 |
| 3 | `frontend/src/api.py`，请假相关接口 | 请假创建、查询和审批失败后仍可能返回 `DEMO-LEAVE`、本地记录或模拟审批结果，与真实联调要求冲突。 | 写操作失败时不生成本地成功结果，明确区分 401、403 和网络异常。 | 待修改 |
| 4 | `frontend/src/state.py`、`frontend/pages/7_Job_JD.py` | 状态清理使用 `selected_job_jd_id`，页面实际使用 `selected_backend_job_id`。切换用户后，旧岗位选择可能残留。 | 统一状态键，并增加切换用户后岗位选择被清空的测试。 | 待修改 |
| 5 | `frontend/pages/7_Job_JD.py`，批量导入岗位 JD | 同一批文件同时有成功和失败时，只要存在成功项就会立即 `st.rerun()`，失败信息会随刷新消失。 | 将批量结果保存在会话状态中，刷新后继续展示每个文件的结果。 | 待修改 |
| 6 | `frontend/src/api_client.py`，`_friendly_error()` | 通用错误仍提示“当前展示本地业务数据”，但部分招聘页面已取消本地兜底，文案与实际行为不一致。 | 改成与真实行为一致的服务不可用提示；确实使用本地数据的页面单独说明。 | 待修改 |

## 三、Review 总结

前端主流程已经具备真实登录、岗位与候选人展示、简历上传、评分与面试等基本能力，测试也覆盖了较多接口和页面状态。当前最需要处理的是登录过期后的状态一致性，以及请假模块残留的本地成功结果。问题 1、2、3 应优先修复，再复测账号切换、令牌过期和写操作失败场景。

## 四、Review 证据

- 审查提交：`c5aa4b0`、`f7300b0`、`d55ccfc`、`839b1c1`、`f208c3b`、`e0fd3f9`、`d4be4cf`
- 修改 Commit：待上述问题修复后填写
- 自动化测试：前端两组测试共 86 项通过
- 已复现问题：AI 对话收到 HTTP 401 后出现 `chat_messages` 缺失异常
- 测试截图：待补充

## 五、Review 结论

- [ ] 通过
- [x] 修改后复审
- [ ] 不通过

Review 人签名：殷嘉忆

确认日期：2026 年 7 月 15 日
