# Sprint 2 刘新宇代码审查记录

> 被审查人：殷嘉忆  
> 审查人：刘新宇  
> 初审日期：2026 年 7 月 14 日  
> 补充审查日期：2026 年 7 月 15 日

## 一、Review 基本信息

- 审查模块：Streamlit 招聘助手交互、登录状态处理、Agent 意图分类与面试安排
- 审查方式：静态代码检查、相关提交对比、自动化测试证据核对、前后端联调场景复现
- 主要文件：
  - `frontend/src/api_client.py`
  - `frontend/src/state.py`
  - `frontend/pages/2_AI_Chat.py`
  - `agent_workflow/backend/agent/api.py`
  - `backend/src/main/java/com/hragent/service/RecruitmentIntentClassifier.java`
  - `backend/src/main/java/com/hragent/service/impl/AgentServiceImpl.java`

## 二、Review 重点

1. 认证失效后是否停止业务流程，避免产生伪造成功结果。
2. 切换用户或令牌过期后，上一账号的业务状态是否完全清理。
3. Agent 的意图分类、槽位补全和工具调用是否受后端规则约束。
4. 中文输入、中文响应和接口字符集是否保持一致。
5. 自动化测试、覆盖率报告和人工联调现象能否相互印证。

## 三、Review 发现的问题

| 序号 | 风险 | 文件及位置 | 发现的问题 | 修改建议 | 处理结果 |
| --- | --- | --- | --- | --- | --- |
| 1 | 高 | `frontend/src/api_client.py`，HTTP 异常处理；`frontend/pages/2_AI_Chat.py`，提交消息后处理 | 接口返回 401 后若仍沿用本地演示结果，用户可能误以为面试安排或回复已成功提交。 | 将 401 与网络失败分离；清理登录状态，停止当前写操作成功态，并引导用户重新登录。 | 已修改，待复审 |
| 2 | 高 | `frontend/src/state.py`，`expire_current_user()` | 登录失效后若未清理面试安排和已生成问题等会话状态，切换账号可能看到上一账号的残留数据。 | 统一清理令牌、当前用户和与招聘操作相关的会话键，并补充账号切换场景测试。 | 已修改，待复审 |
| 3 | 中 | `frontend/pages/2_AI_Chat.py`，业务详情渲染 | 长面试题放入两列表格单元格时难以完整阅读，影响演示和人工核对。 | 将 `questions` 从普通字段表格分离，以逐题、全宽、自动换行的容器展示。 | 已修改，待复审 |
| 4 | 中 | `agent_workflow/backend/agent/api.py`，`/agent/intent/classify` | 未显式声明 UTF-8 时，Windows PowerShell 等客户端可能按本地代码页显示中文 `reason` 字段。 | 响应头设为 `application/json; charset=utf-8`，并以自动化测试锁定该接口契约。 | 已修改，待复审 |
| 5 | 高 | `backend/src/main/java/com/hragent/service/RecruitmentIntentClassifier.java` | 外部分类结果若不受约束，可能把未授权或低置信度的意图送入业务流程。 | 仅接受后端允许的意图集合，置信度低于阈值或调用失败时返回空值并使用本地规则。 | 已修改，待复审 |
| 6 | 高 | `backend/src/main/java/com/hragent/service/impl/AgentServiceImpl.java`，`collectScheduleSlots()` | 面试官文本无法匹配数据库人员时，若猜测人员 ID 或直接写库，会产生错误排期。 | 面试官、时间或地点缺失时返回 `WAITING_FOR_INFO`；仅在实体匹配成功且冲突校验通过后创建排期。 | 已修改，待复审 |
| 7 | 中 | `backend/src/main/java/com/hragent/service/impl/AgentServiceImpl.java`，`chat()`、`jobLookup()`、`recruitmentReport()` | 中文用户请求会收到硬编码英文 `reply`、`summary` 和 `steps`，与简体中文前端不一致。联调中输入“你好”已复现。 | 该模块不属于前端负责范围，请联系对应负责人处理。 | 待修改 |
| 8 | 高 | `backend/src/main/java/com/hragent/service/impl/AgentServiceImpl.java`，`fallbackIntent()`、`jobLookup()` | “我现在有几个岗位？”因包含“岗位”被路由为 `jd_lookup`，随后要求补充具体岗位或 JD，没有调用招聘统计工具查询真实岗位数量。 | 该模块不属于前端负责范围，请联系对应负责人处理。 | 待修改 |

## 四、问题与证据对应

| 问题 | 现有证据 | 仍需补充 |
| --- | --- | --- |
| 401 后不产生成功态 | 前端认证错误处理与会话清理测试 | 浏览器真实令牌过期截图 |
| 切换账号不残留状态 | 前端账号切换回归测试 | 两个真实账号切换截图 |
| 长面试题完整展示 | 页面渲染测试 | 实际长问题页面截图 |
| Agent UTF-8 响应 | Agent API 自动化测试 | PowerShell 或浏览器中文响应截图 |
| 意图白名单和阈值 | 分类器测试及覆盖率报告 | 分类服务不可用时的现场记录 |
| 面试排期槽位校验 | 后端排期逻辑和已有测试记录 | 缺少面试官时的追问截图 |
| 中文响应一致性 | “你好”返回英文的联调记录 | 修复 Commit 与复测截图 |
| 岗位数量意图路由 | “我现在有几个岗位？”误进入 JD 查询的联调记录 | 修复 Commit、真实岗位数量及工具调用截图 |

## 五、Review 总结

本次 Review 重点检查认证失效、会话隔离、Agent 路由边界、排期写库条件和中文交互一致性。原有 6 项问题已有修改记录，但仍需由审查人结合当前版本完成现场复测。补充联调发现的英文响应和岗位数量误路由问题尚未处理，说明 Agent 虽然能够返回响应，但不能据此认定完整业务链路已经通过。

问题 7 影响中文界面的一致性；问题 8 会使用户无法得到真实岗位统计结果，优先级更高。两项问题均位于后端 Agent 编排层，应由对应负责人处理后重新进行真实数据联调。

## 六、Review 证据

- 审查提交：`f208c3b`、`e0fd3f9`、`d75dc6e`、`2ec9e4d`、`938d2c9`
- 自动化测试记录：前端、个性化面试问题与 Agent API 共 78 项通过
- 核心模块覆盖率：77%，满足不低于 60% 的门禁，见 `docs/sprint2_coverage_report.md`
- 人工联调记录：“你好”返回英文通用提示；“我现在有几个岗位？”被误路由到 JD 查询
- 待补充：最新测试终端截图、HTML 行覆盖截图、问题 7 和问题 8 的修复 Commit 与复测截图

## 七、Review 结论

- [ ] 通过
- [x] 修改后复审
- [ ] 不通过

结论说明：原有问题需完成当前版本复测，新增问题 7、8 修复前不建议将 Agent 中文问答和岗位统计标记为验收通过。

Review 人签名：刘新宇

确认日期：2026 年 7 月 15 日
