# 招聘缓存验证

`run.py` 启动两个独立 Spring Boot JVM，连接同一个可丢弃 MySQL 和 Redis；比较关闭与开启缓存，并检查跨实例失效、权限、冷读、TTL、503、Redis 停止与重连。

要求：Java 17、Docker CLI、已初始化 `backend/db/hr_agent_mysql.sql` 的专用 MySQL 容器、带 REDIS_PASSWORD 环境变量的专用 Redis 容器，以及 Python 的 requests／aiohttp。先打包可执行后端 JAR。

在 shell 配置 `JAVA_HOME`、`SPRING_DATASOURCE_URL`、`SPRING_DATASOURCE_USERNAME`、`SPRING_DATASOURCE_PASSWORD`、`SPRING_DATA_REDIS_HOST`、`SPRING_DATA_REDIS_PORT`、`SPRING_DATA_REDIS_PASSWORD`。密码只通过环境注入。

```bash
CACHE_EVALUATION_DISPOSABLE=true \
CACHE_EVALUATION_MYSQL=<MySQL容器名> \
CACHE_EVALUATION_REDIS=<Redis容器名> \
python scripts/cache_evaluation/run.py --seconds 12 --concurrency 20,50,100
```

每组持续发送 12 秒，再等待已发请求结束。默认创建 20,000 个合成候选人和评分、100 个岗位；只清理本轮带唯一标识的记录与 Redis 键。脚本会实际停止／重启指定 Redis 容器，必须使用专用测试服务。

省略 `--seconds` 时，每组固定请求数，默认 2,000；可用 `--requests` 调整。`--rows` 控制候选人与评分数据量。使用 18111／18112 端口，遇到已有服务会终止，不停止他人的进程。

结果与日志默认在临时目录，可用 `CACHE_EVALUATION_OUTPUT` 更改。结果含正确成功率、状态分布、吞吐、延迟、数据库回源次数、Redis 异常及本地回退计数。客户端与服务同机运行；闭环压测受客户端和共享 CPU 影响，不代表生产容量。

设计与最终实测见 [recruitment-cache.md](../../docs/recruitment-cache.md)。
