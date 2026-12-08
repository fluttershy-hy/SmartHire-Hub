# DevOps 部署说明

## 本地开发启动

Windows PowerShell：

```powershell
.\scripts\run_dev.ps1
```

手动启动：

```bash
pip install -r requirements.txt
streamlit run frontend/app.py --server.port 8501 --server.headless true --global.developmentMode=false
```

访问地址：

```text
http://localhost:8501
```

## 本地质量检查

```bash
python -m compileall -q agent_workflow/backend frontend rag scripts
python scripts/smoke_test.py
```

冒烟测试会验证：

- RAG 能从 PDF 知识库返回来源
- LangGraph 能把政策问题路由到 RAG
- 前端 API 能调用工作流
- 多轮请假补全能生成申请

## Docker 构建

直接构建镜像：

```bash
docker build -t zhiqi-yunshu:latest .
```

Windows PowerShell：

```powershell
.\scripts\build_image.ps1
```

运行容器：

```bash
docker run --rm -p 8501:8501 zhiqi-yunshu:latest
```

## Docker Compose 部署

启动：

```bash
docker compose up -d --build
```

Windows PowerShell：

```powershell
.\scripts\deploy_compose.ps1
```

查看状态：

```bash
docker compose ps
docker compose logs -f
```

停止：

```bash
docker compose down
```

## GitLab CI/CD

`.gitlab-ci.yml` 包含四个阶段：

```text
validate -> test -> build -> deploy
```

- `validate`：安装依赖并做 Python 语法检查
- `test`：运行 `scripts/smoke_test.py`
- `build`：构建 Docker 镜像并推送到 GitLab Container Registry
- `deploy`：手动触发，通过 SSH 在服务器拉取最新镜像并启动容器

## CI/CD 变量

GitLab 自动提供：

```text
CI_REGISTRY
CI_REGISTRY_IMAGE
CI_REGISTRY_USER
CI_REGISTRY_PASSWORD
CI_COMMIT_SHORT_SHA
```

如果要启用生产部署，需要在 GitLab 项目设置中添加：

```text
DEPLOY_HOST              服务器 IP 或域名
DEPLOY_USER              SSH 用户名
DEPLOY_SSH_PRIVATE_KEY   SSH 私钥
```

服务器需要提前安装 Docker，并开放 8501 端口。

## 分支策略

推荐流程：

```text
feature/* -> dev -> main
```

- `feature/*`：成员个人功能分支
- `dev`：集成分支，自动运行检查、测试和镜像构建
- `main`：稳定分支，可手动触发生产部署
