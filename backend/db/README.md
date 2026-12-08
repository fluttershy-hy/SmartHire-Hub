# 后端数据库初始化

本目录提供与 `backend/src/main/java/com/hragent/entity` 中实体类对应的 MySQL 8.0+ 初始化脚本。

```powershell
mysql -u root -p < backend/db/hr_agent_mysql.sql
```

脚本会创建 `hr_agent` 数据库、全部业务表、索引、外键和最小演示数据。演示账号均使用 `123456`：`admin`、`manager`、`hr`、`employee`。

启动后端前，在同一终端配置数据库连接：

```powershell
$env:SPRING_DATASOURCE_URL = "jdbc:mysql://localhost:3306/hr_agent?useUnicode=true&characterEncoding=utf-8&serverTimezone=Asia/Shanghai"
$env:SPRING_DATASOURCE_USERNAME = "root"
$env:SPRING_DATASOURCE_PASSWORD = "你的MySQL密码"
```

再执行：

```powershell
cd backend
mvn spring-boot:run
```

上传后的结构化解析、评分和推荐已在 Java 后端本地完成，不需要单独启动 8000 端口的简历 Agent 服务。

> 演示数据的明文密码仅为了兼容当前原型中的登录逻辑，不能用于正式部署。
