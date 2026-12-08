# 简历 Agent 约束

这份文档说清楚 Agent 能做什么、不能做什么。核心原则很简单：Agent 帮忙读简历和写解释，最终业务结论由后端负责。

## 职责边界

Agent 负责：

- 从简历文本中提取结构化信息。
- 根据后端传来的评分上下文生成推荐理由、风险提示和面试建议。
- 在服务不可用时提供确定性的兜底解释。

后端负责：

- 最终评分。
- 筛选状态。
- 候选人排名。
- 数据库保存。
- 查询接口。

前端负责：

- 页面展示。
- 用户交互状态。
- 错误提示和刷新。

Agent 的解析或解释响应里不能出现这些字段：

```text
finalScore
screeningStatus
rank
passed
```

这些字段属于后端。

## 证据和公平性

评分和解释只能使用岗位相关证据：

- 技能。
- 项目。
- 实习或工作实践。
- 教育背景和专业相关性。
- 证书。
- 公开作品或作品集。
- JD 相关关键词。

不要使用这些无关或敏感信息：

- 性别。
- 年龄。
- 籍贯。
- 民族。
- 婚育状态。
- 外貌或照片。
- 政治面貌。
- 家庭背景。

不要编造经历。未知列表返回 `[]`，未知单值返回 `null`。

## 简历解析接口

接口：

```text
POST /agent/resume/parse
```

请求至少包含：

```json
{
  "jobId": 2001,
  "candidateId": 1001,
  "jobTitle": "Java 后端实习生",
  "jobDescription": "岗位 JD 文本",
  "resumeText": "候选人简历文本"
}
```

返回必须原样保留 `candidateId`，只能返回这些字段：

```json
{
  "candidateId": 1001,
  "candidateName": "张三",
  "contact": {
    "phone": "13800000000",
    "email": "zhangsan@example.com"
  },
  "education": [],
  "skills": [
    {
      "name": "Java",
      "type": "backend",
      "evidence": "技能栏出现 Java"
    }
  ],
  "projects": [],
  "internships": [],
  "certificates": [],
  "awards": [],
  "jdRelatedEvidence": []
}
```

## 推荐解释接口

接口：

```text
POST /agent/resume/explain
```

调用顺序是：后端先算分并保存，再把不可改的评分上下文传给 Agent。

返回只能包含：

```json
{
  "candidateId": 1001,
  "recommendationReason": "围绕岗位相关能力解释后端评分结果。",
  "riskNotes": ["待面试核实的岗位能力。"],
  "interviewSuggestions": ["建议围绕项目职责追问。"]
}
```

Agent 不得改写分数、状态、排名或是否通过。

## 后端执行顺序

```text
上传 JD / 简历
  -> Agent 解析
  -> 校验 Agent 响应
  -> 保存结构化档案
  -> 后端评分
  -> 保存评分
  -> Agent 解释
  -> 校验解释
  -> 保存推荐理由
  -> 列表和详情展示
```

## 必须保留的保护

`agent_workflow/backend/agent/resume_screening.py` 里应保留这些能力：

- `validate_parse_response()`：拒绝多余字段、候选人 ID 被篡改、类型不稳定的响应。
- `calculate_resume_score()`：只根据岗位相关证据评分。
- `validate_explain_response()`：防止解释改写后端结论或使用敏感信息。
- `build_explanation()`：Agent 不可用时给出确定性兜底。

## 失败时怎么处理

- 解析失败或返回非法 JSON：不继续评分，候选人进入人工复核。
- 岗位相关证据不足：可以保存，但低分或低置信度，提示面试核实。
- 解释里出现敏感信息或试图改写评分：拒绝该解释，使用后端兜底。
