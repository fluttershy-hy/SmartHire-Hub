# Sprint 2 后端代码 Review 记录

## Review 基本信息

- 被审查人：胡莹
- 组员复核人：__唐薇薇______
- 审查时间：2026 年 7 月 14 日
- 审查模块：Java 后端、Agent 联调与数据库脚本
- 审查文件：
  - ResumeRecommendationServiceImpl.java
  - ResumeProfileServiceImpl.java
  - ResumeScoreServiceImpl.java
  - DashboardServiceImpl.java
  - ResumeAgentClient.java
  - backend/database/hr-agent.sql

## Review 发现的问题

| 序号 | 文件及方法 | 发现的问题 | 修改建议 | 处理结果 |
|---|---|---|---|---|
| 1 | ResumeRecommendationServiceImpl 的推荐生成方法 | 原流程要求前端必须先调用评分接口，再调用推荐接口；如果评分记录不存在，推荐功能会失败，接口之间存在固定调用顺序依赖 | 生成推荐理由前先查询评分记录；没有评分时调用 calculateAndSave(candidateId) 自动计算并保存 | 已修改 |
| 2 | ResumeScoreServiceImpl 的评分保存方法 | 同一候选人重复评分时，可能生成多条评分数据，导致完整评估和看板统计结果不准确 | 评分前查询已有评分；不存在则新增，存在则覆盖更新 | 待修改 |


## Review 总结

本次主要检查了简历解析、后端评分、推荐理由生成、Agent 调用、招聘看板及数据库脚本。主要问题集中在重复请求、空数据、外部 Agent 服务异常和接口调用顺序依赖方面。

已经完成推荐接口自动补评分和数据库脚本安全化处理。下一步补充重复解析、重复评分、Agent 异常和看板空值处理。
