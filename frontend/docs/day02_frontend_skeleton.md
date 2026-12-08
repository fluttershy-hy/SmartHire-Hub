# 前端阶段性交付说明

## 当前目标

成员 A 负责前端与页面展示。当前前端已从通用企业流程页面调整为 **HR 招聘智能助手** 页面，重点支持答辩展示和后续后端/AI 联调。

## 已完成内容

- 创建 `frontend/app.py` 作为 Streamlit 入口页。
- 创建 `frontend/pages/` 多页面结构：
  - `1_Login.py`：登录页
  - `2_AI_Chat.py`：AI 招聘助手
  - `3_Workflows.py`：候选人评分与面试安排
  - `4_File_Upload.py`：简历接收中心
  - `5_Dashboard.py`：招聘数据看板
  - `6_System_Status.py`：系统状态
- 页面文件名统一使用英文，避免 Git、命令行和部署环境的中文路径兼容问题。
- 创建公共模块：
  - `frontend/src/config.py`：项目名称、角色、接口地址配置
  - `frontend/src/mock_data.py`：HR 招聘本地业务数据和 Agent 兜底回复
  - `frontend/src/api.py`：后端/AI 统一接口封装
  - `frontend/src/styles.py`：统一页面样式和侧边栏导航
  - `frontend/src/state.py`：登录角色和聊天记录状态
- 添加 `frontend/requirements.txt` 依赖文件。
- 前端工作内容集中在 `frontend/` 目录中，避免修改项目根目录总 README。

## 当前页面主线

```text
登录页
-> AI 招聘助手
-> 简历接收中心
-> 候选人评分与面试安排
-> 招聘数据看板
-> 系统状态
```

## 当前状态

前端页面已具备 HR 招聘主线演示能力。真实后端和 AI 服务未完全稳定时，前端通过本地业务数据兜底，保证页面可以继续演示。

后续真实接口优先在 `frontend/src/api.py` 中接入，页面层尽量少改。

## 推荐后续接口

```text
POST /api/resume/upload
GET  /api/resume/list
GET  /api/resume/detail/{resumeId}
POST /api/resume/score
POST /api/resume/match
POST /api/interview/schedule
GET  /api/dashboard/recruitment
POST /api/agent/chat
```

## 本地验证命令

```bash
.venv\Scripts\python.exe -m compileall -q frontend frontend\pages frontend\src
.venv\Scripts\python.exe -m unittest frontend.tests.test_frontend_ci
```

## 下一步建议

- 后端组提供 HR 招聘模块 Swagger 接口。
- AI 组确认简历解析、评分、岗位匹配、面试问题生成的输入输出字段。
- 前端在 `frontend/src/api.py` 中接入真实接口，页面保留业务兜底。
- 测试与文档组整理演示截图、测试用例和答辩流程。
