# Ragas 评测说明

本评测针对 `rag.retriever.answer_policy_question()` 的完整检索与回答链路，评测集位于
`rag/evaluation_dataset.json`，覆盖年假、请假、薪资和招聘评分知识。

## 指标

| 指标 | 含义 | 通过阈值 |
| --- | --- | ---: |
| faithfulness | 回答是否能由检索片段支持 | 0.70 |
| answer_relevancy | 回答是否直接回应问题 | 0.60 |
| context_precision | 靠前检索片段是否真正有用 | 0.60 |
| context_recall | 检索片段是否覆盖参考答案 | 0.70 |
| source_hit_rate | 是否命中人工标注的知识文件 | 1.00 |

Ragas 指标需要评判模型，因此结果会有少量波动。来源命中率是确定性指标，用于快速发现知识文件路由错误。

## 安装

Ragas 0.4 的 LangChain 依赖与应用运行环境不同，必须使用隔离环境：

```powershell
.venv\Scripts\python.exe -m venv .venv-ragas
.venv-ragas\Scripts\python.exe -m pip install -r requirements-ragas.txt
```

评测默认使用 `.env` 中的 DashScope 兼容服务、`qwen-plus` 评判模型和
`text-embedding-v3`。也可单独配置：

```text
RAGAS_API_KEY=
RAGAS_API_BASE=
RAGAS_JUDGE_MODEL=glm-4.7-flash
RAGAS_EMBEDDING_MODEL=text-embedding-v3
RAGAS_TIMEOUT=60
```

## 执行

完整评测：

```powershell
.venv-ragas\Scripts\python.exe scripts\evaluate_ragas.py --fail-on-threshold
```

快速验证一条用例：

```powershell
.venv-ragas\Scripts\python.exe scripts\evaluate_ragas.py --limit 1
```

评测脚本会调用 `.venv` 中的应用代码采集真实回答，再在 `.venv-ragas` 中评分。完整结果写入
`docs/ragas_evaluation_results.json`。可通过 `RAGAS_APP_PYTHON` 指定其他应用解释器。

默认 `--answer-mode fallback` 关闭被测链路自身的生成模型和远程向量索引，使用当前代码
即时构建内存索引，评估可重复的检索和抽取回答，同时避免复用旧 Chroma 切分结果。
如需连同在线回答生成一起评测，使用 `--answer-mode live`。

## 2026-07-16 优化结果

使用 6 条完整评测集、确定性回答模式和 `qwen-plus` 评判模型。优化前后对比如下：

| 指标 | 优化前 | 优化后 | 结果 |
| --- | ---: | ---: | --- |
| faithfulness | 1.0000 | 1.0000 | 保持 |
| answer_relevancy | 0.8888 | 0.8823 | 基本持平 |
| context_precision | 0.6574 | 0.9167 | 提升 0.2593 |
| context_recall | 1.0000 | 1.0000 | 保持 |
| source_hit_rate | 1.0000 | 1.0000 | 保持 |

本次优化增加通用问题焦点与标题重排序、来源/章节去重、列表摘要识别和动态结果数量控制；
跨文档请假类型使用同一条聚合证据并保留多来源元数据。请假类型、薪资构成和候选人评分维度
的上下文精确率均达到 1.0；病假证明由 0.3333 提升到 0.5，仍是下一步优化点。正式结果见
`docs/ragas_evaluation_results.json`。
