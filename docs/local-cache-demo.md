# 本地运行与查看缓存效果

以下主流程使用 Windows PowerShell、JDK 17、Python 3.11 和 Docker Desktop（Linux 容器模式）。先将运行包解压到新目录。所有终端先进入解压后的项目根目录，也就是包含 backend、frontend 的目录。各个 PowerShell 窗口的环境变量独立，按下面各窗口的命令分别设置。

下载包包含本轮源码，以及 `backend/target/hr-agent-backend-0.0.1-SNAPSHOT.jar`，可直接运行后端。它不包含个人 `.env`、本机数据库配置或云端密码。云端的新增代码没有自动同步到你电脑；请使用本轮下载包，或自行把这些改动同步到本地仓库。

如果通过 GitHub 拉取代码，使用包含本轮改动的功能分支。Git 仓库同步源码，JAR 属于本地编译产物；先在项目根目录执行一次构建，再按后面的步骤运行：

```powershell
.\backend\mvnw.cmd -f backend/pom.xml -DskipTests package org.springframework.boot:spring-boot-maven-plugin:3.2.5:repackage
```

后续在同一分支执行 `git pull --ff-only` 获取新提交，再重新构建并重启 Java。数据库与 Redis 通过 Docker 卷／容器保存在各自机器上，Git 负责同步代码和配置示例。

仅查看 Redis 缓存可先完成步骤 1、2、5，无需启动 Agent／前端，也无需模型 API Key。

## 1. 窗口 A：启动 MySQL 和 Redis

先打开 Docker Desktop，再在项目根目录执行：

```powershell
$env:LOCAL_MYSQL_PASSWORD = "LocalMysql_2026!"
$env:REDIS_PASSWORD = "LocalRedis_2026!"
docker compose -f backend/docker-compose.local.yml up -d --wait
docker compose -f backend/docker-compose.local.yml ps
```

这两组密码是本地演示示例，可以自行替换；后端窗口必须使用同样的值。

MySQL 使用本机 13306 端口，用户 smarthire、数据库 hr_agent；首次启动自动执行 `backend/db/hr_agent_mysql.sql` 创建表和演示数据。Redis 使用 16380 端口。无需另外安装 Windows MySQL 服务或手动建表。

MySQL 数据保存在 Docker 卷中，之后启动会继续使用。修改环境变量不会修改已经初始化的数据库密码，后续请使用首次设置的值。

## 2. 窗口 B：启动 Java 后端

先确认 `java -version` 使用 JDK 17，再执行：

```powershell
$env:SERVER_PORT = "8081"
$env:SPRING_DATASOURCE_URL = "jdbc:mysql://127.0.0.1:13306/hr_agent?useUnicode=true&characterEncoding=utf-8&serverTimezone=Asia/Shanghai&allowPublicKeyRetrieval=true"
$env:SPRING_DATASOURCE_USERNAME = "smarthire"
$env:SPRING_DATASOURCE_PASSWORD = "LocalMysql_2026!"

$env:RECRUITMENT_CACHE_ENABLED = "true"
$env:RECRUITMENT_CACHE_NAMESPACE = "smarthire:local:hr_agent"
$env:SPRING_DATA_REDIS_HOST = "127.0.0.1"
$env:SPRING_DATA_REDIS_PORT = "16380"
$env:SPRING_DATA_REDIS_PASSWORD = "LocalRedis_2026!"

$env:RESUME_AGENT_PARSE_URL = "http://127.0.0.1:8000/agent/resume/parse"
$env:RESUME_AGENT_EXPLAIN_URL = "http://127.0.0.1:8000/agent/resume/explain"
$env:RECRUITMENT_AGENT_INTENT_CLASSIFIER_URL = "http://127.0.0.1:8000/agent/intent/classify"
$env:POLICY_AGENT_QUERY_URL = "http://127.0.0.1:8000/agent/policy/query"

java -jar .\backend\target\hr-agent-backend-0.0.1-SNAPSHOT.jar
```

保持窗口运行。浏览器打开 `http://localhost:8081/swagger-ui/index.html`，能显示接口页说明后端已监听。

如果你使用自己的源码目录且没有这个 JAR，先在项目根目录打包一次，再执行上面的启动命令：

```powershell
.\backend\mvnw.cmd -f backend/pom.xml -DskipTests package org.springframework.boot:spring-boot-maven-plugin:3.2.5:repackage
```

无需复制 application-example.yml；本指南用环境变量指定数据库、端口和缓存开关。源码改动后需要重新打包、停止旧 Java 进程再启动。

## 3. 窗口 C：安装 Python 依赖并启动 Agent

首次运行：

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

随后启动规则模式 Agent，便于先跑通业务：

```powershell
$env:HR_AGENT_INTENT_LLM_ENABLED = "0"
$env:HR_AGENT_PARSE_LLM_ENABLED = "0"
.\.venv\Scripts\python.exe -m uvicorn agent_workflow.backend.agent.api:app --host 127.0.0.1 --port 8000
```

保持窗口运行，打开 `http://localhost:8000/health` 确认服务正常。规则模式能演示简历处理和工具链路；真实大模型及在线向量 RAG 需要另行配置模型凭据。

## 4. 窗口 D：启动前端

等待窗口 C 的依赖安装完成，再在另一个项目根目录终端运行：

```powershell
$env:FRONTEND_BACKEND_BASE_URL = "http://127.0.0.1:8081"
$env:FRONTEND_AI_SERVICE_URL = "http://127.0.0.1:8000"
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.port 8501 --server.headless true
```

浏览器打开 **http://localhost:8501**。

使用首次初始化的演示账号：HR 为 `hr / 123456`，管理员为 `admin / 123456`。可以按“岗位 JD 管理 → 简历接收 → 候选人评分 → 面试排期 → 招聘看板”体验。简历接收页打开“后台处理，可离开页面后继续”，可查看异步任务。

## 5. 窗口 E：直接看到缓存命中

缓存效果主要体现在重复请求的回源次数和耗时。前端本身也有缓存，直接请求后端接口更容易观察 Redis 这一层。

下面脚本登录管理员，连续读取看板 5 次，再打印运行指标：

```powershell
$login = Invoke-RestMethod -Method Post `
  -Uri "http://localhost:8081/api/user/login" `
  -ContentType "application/json" `
  -Body '{"username":"admin","password":"123456"}'

if ($login.code -ne 200) { throw $login.message }
$headers = @{ Authorization = "Bearer $($login.data.token)" }

1..5 | ForEach-Object {
  $response = Invoke-RestMethod `
    -Uri "http://localhost:8081/api/dashboard/recruitment" `
    -Headers $headers
  if ($response.code -ne 200) { throw $response.message }
}

$metrics = Invoke-RestMethod `
  -Uri "http://localhost:8081/api/system/recruitment-cache" `
  -Headers $headers
$metrics.data | ConvertTo-Json -Depth 5
```

预期看到：

- enabled 为 true。
- dashboard.cacheHits 随重复请求增长。
- dashboard.dbLoads 通常只增加 0～1：缓存已热时为 0，首次需要回源时为 1。
- redisErrors 保持 0。

默认缓存 15～18 秒过期，再次访问会重建。指标从后端启动后累计，关注每次操作前后的变化。接口仅管理员可读。

在前端修改岗位 JD 并保存后，再请求岗位列表或看板，invalidations 应增长，后续读取会重新加载新数据。可把脚本中的看板地址换成 `http://localhost:8081/api/recruit/list`，观察 jobs 指标。

## 6. 观察 Redis 故障回退

回到保留了数据库／Redis 密码环境变量的窗口 A：

```powershell
docker compose -f backend/docker-compose.local.yml stop recruitment-cache
```

重新执行步骤 5 的看板请求和指标查询：请求应继续成功，redisErrors 会增长，短时重复读取可命中 fallbackHits，dbLoads 不随每个请求逐次增加。

恢复 Redis：

```powershell
docker compose -f backend/docker-compose.local.yml start recruitment-cache
```

等待几秒后重复请求，检查 Redis 命中恢复。这个实验只停止本地演示 Redis；MySQL 和后端保持运行。

## 停止服务

Java、Agent、前端窗口分别按 Ctrl+C。基础服务在窗口 A 执行：

```powershell
docker compose -f backend/docker-compose.local.yml down
```

该命令保留 MySQL 数据卷，下次可继续使用。

## 常见情况

- 本地库只有少量演示数据：延迟差异未必明显。先观察命中与回源指标；2 万条数据的受控压力测试和口径见 `docs/recruitment-cache.md`、`scripts/cache_evaluation/README.md`。
- 想复现压力实验：测试脚本会启动两个 JVM、写入并清理带标记的合成数据，还会停止测试 Redis。请单独创建可丢弃测试服务，不直接对当前演示数据运行。
- 指标 enabled 为 false：确认在启动 Java 的同一个 PowerShell 窗口设置 RECRUITMENT_CACHE_ENABLED=true，并重启后端。
- 端口被占用：更换端口后同步修改连接地址。两个 Docker 服务的宿主机端口可通过 LOCAL_MYSQL_PORT、LOCAL_REDIS_PORT 配置。
- 连接数据库失败：检查 Docker 服务状态、13306 端口、smarthire 用户及首次初始化时的密码；缓存开关不会修复 MySQL 配置错误。
- 启动了旧服务：停止旧进程，使用本包 JAR 或重新打包后的 JAR；仅刷新浏览器不会加载新的 Java 代码。
- 没有 py 命令：用已安装 Python 3.11 的 python 命令创建虚拟环境。若已有可用 .venv，可跳过重建和重复安装。

macOS／Linux 使用相同 Docker 配置和端口：把 PowerShell 的 `$env:NAME="value"` 改为 `export NAME='value'`，Python 改用 `python3.11 -m venv .venv` 与 `.venv/bin/python`，路径分隔符改为 `/`，其余服务命令相同。没有预编译 JAR 时使用 `sh backend/mvnw -f backend/pom.xml ...` 打包。
