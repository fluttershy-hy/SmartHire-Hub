# 业务评测与回归

此目录包含三类独立执行入口，采用当前项目的 Python 开发依赖。

- run.py 执行 19 个业务与故障回归，启动两个 JVM 共享 MySQL，包含重复确认、重叠预约、重启重放和分类器故障。
- benchmark.py 读取 cases.jsonl 的 50 个固定合成样本，验证工具路由、响应状态、多轮参数、确认后数据库结果和简历字段，并测量两个接口的延迟。
- resource_checks.py 创建合成请假和审批记录，以员工身份检查跨用户资源访问和用户响应中的凭据字段。

## 环境与运行

仅对演示或专用测试库运行。需要已导入 backend/db/hr_agent_mysql.sql 的 MySQL 容器、Python Agent、构建后的后端可执行 JAR、Docker CLI 以及空闲端口。入口使用当前容器内 MYSQL_USER、MYSQL_PASSWORD 的已有绑定，凭据值不会写入结果文件。

需要设置 JAVA_HOME、SPRING_DATASOURCE_URL、SPRING_DATASOURCE_USERNAME、SPRING_DATASOURCE_PASSWORD、RESUME_AGENT_PARSE_URL、RESUME_AGENT_EXPLAIN_URL、POLICY_AGENT_QUERY_URL。EVALUATION_CONTAINER 默认 smarthire-cloud-mysql。SQL 检查使用容器内 hr_agent 数据库，因此 JDBC 也必须指向这个库。

从仓库根目录执行以下命令。

    python scripts/agent_evaluation/benchmark.py --output docs/evaluations/local/business
    python scripts/agent_evaluation/resource_checks.py --output docs/evaluations/local/security
    EVALUATION_OUTPUT=docs/evaluations/local/regression python scripts/agent_evaluation/run.py

benchmark.py 使用 18094，resource_checks.py 使用 18095，原回归驱动使用 18091、18092、18093。脚本只停止自己启动的 JVM，合成账号、岗位、候选人和执行证据保留供核对。发现失败时业务评测与资源检查以退出码 1 结束，结果仍完整保存。

## 固定样本与判定口径

cases.jsonl 包含 28 个路由/响应样本、10 个多轮排期样本、12 个简历样本。标签依据具体用例的预期行为设定，使用人工构造的合成材料。样本属于开发诊断集，尚未建立独立、盲测的真实业务测试集。

岗位使用 $JOB 占位符，运行时创建 UTF-8 独立岗位夹具，避免历史种子数据的编码或名称差异影响查询。简历使用 $NAME 占位符，生成唯一合成候选人。每轮导出数据集和后端源码摘要。

路由样本检查预期工具和用例中明确规定的响应状态。无 status 标签的样本只检查工具选择，不代表用户业务目标已经全部完成。权限样本核对拒绝结果与预约数量，报表样本另外读取数据库核对数量。

多轮样本从服务端保存的确认参数校验候选人、岗位、面试官、会议室、日期和开始时间。参数有误时保留失败记录，停止该样本的后续提交。参数正确时确认并重放，再独立查询预约字段、状态和数量。

简历技能使用集合匹配，大小写、常见分隔符和明确列出的别名归一化。明确技能名为标准标签，否定陈述不作为掌握技能，MySQL 不自动增加独立 SQL 标签。按全体样本汇总 TP/FP/FN 计算 micro precision、recall、F1。姓名和邮箱单独计算准确率。响应和数据库的结构化技能、说明文本还要一致。

这些样本没有人工 HR 录用偏好，结果不表示招聘有效性或候选人排名准确率。真实模型效果标为 unrun，异步 Worker 恢复标为 unimplemented。

## 接口延迟

岗位列表和聊天招聘报表分别预热 10 次，再在并发 1、5、10 下各测量 100 次，共计 600 个计入统计的请求。工作线程复用 HTTP Session，记录业务成功数、P50/P95/P99、墙钟时长和本轮观察吞吐量。启动、预热、数据库判定和实例重启均不计入该延迟。

客户端与服务端位于同一云主机，数据规模和 CPU 可见数量写入结果。每组仅 100 个样本、测量窗口较短，P99 及吞吐量仅作为本轮参考，不能据此宣称生产容量。

每个结果文件保留失败样本及其预期/实际字段。修复实现后应重跑冻结样本，并继续添加独立测试集。

## 异步简历任务故障验证

新增 `async_recovery.py`，在两个真实 JVM 与专用 MySQL 上测试租约接管、重复请求、版本替换、重试与权限；Agent 使用受控 HTTP 响应。运行要求、边界和结果见 [异步简历链路](../../docs/resume-async.md)，不能将该结果作为真实模型准确率。
