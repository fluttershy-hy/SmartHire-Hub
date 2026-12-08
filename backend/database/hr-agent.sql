-- MySQL dump 10.13  Distrib 8.0.46, for Win64 (x86_64)
--
-- Host: 127.0.0.1    Database: hr_agent
-- ------------------------------------------------------
-- Server version	8.0.46

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `candidate`
--

DROP TABLE IF EXISTS `candidate`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `candidate` (
  `id` bigint NOT NULL AUTO_INCREMENT COMMENT '候选人ID',
  `name` varchar(100) NOT NULL COMMENT '候选人姓名',
  `phone` varchar(30) DEFAULT NULL COMMENT '手机号',
  `email` varchar(100) DEFAULT NULL COMMENT '邮箱',
  `job_id` bigint NOT NULL COMMENT '应聘岗位ID',
  `resume_file_url` varchar(255) DEFAULT NULL COMMENT '简历文件地址，暂时可以为空',
  `raw_resume_text` text COMMENT '简历原始文本',
  `created_time` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_time` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='候选人基础信息表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `candidate`
--

LOCK TABLES `candidate` WRITE;
/*!40000 ALTER TABLE `candidate` DISABLE KEYS */;
INSERT INTO `candidate` VALUES (1,'王然','13800000001','wangran@example.com',1,'resumes/wangran.pdf','姓名：王然\n电话：13800000001\n邮箱：wangran@example.com\n教育经历：2023年9月至今，武汉大学软件工程专业本科，主修数据结构、操作系统、数据库系统、软件工程。\n技能栈：Java、Spring Boot、MyBatis-Plus、MySQL、Redis、Git、Docker。\n项目经历：智聘云枢企业HR平台。负责用户登录、请假审批、工作流状态管理和数据库表设计；使用Spring Boot和MyBatis-Plus实现REST接口，并完成Swagger测试。\n项目经历：校园二手交易系统。负责商品管理、订单状态流转和异常处理，使用MySQL完成数据持久化。\n实习经历：2026年6月至2026年7月，在某软件科技公司担任Java后端实习生，参与员工管理模块开发、接口测试和Bug修复。\n证书：大学英语六级、软件设计师。\n获奖经历：校级软件设计竞赛二等奖。\n求职意向：Java后端实习生。\n自我评价：基础扎实，能够独立定位接口和数据库问题，重视代码规范与团队协作。','2026-07-14 14:26:51','2026-07-14 08:10:29'),(2,'李明','13800000002','liming@example.com',1,'resumes/liming.pdf','姓名：李明\n电话：13800000002\n邮箱：liming@example.com\n教育经历：2023年9月至今，华中科技大学计算机科学与技术专业本科，学习Java程序设计、计算机网络、数据库原理。\n技能栈：Java、Spring Boot、SQL、MySQL、Git、Linux。\n项目经历：学生选课管理系统。负责课程查询、选课冲突校验和学生信息管理，完成Controller、Service、Mapper分层开发。\n项目经历：个人博客后端。实现用户注册登录、文章发布、评论管理和分页查询。\n实习经历：2026年1月至2026年2月，在某信息技术公司担任开发实习生，协助维护Java接口、编写测试用例并整理接口文档。\n证书：大学英语四级、全国计算机等级考试二级。\n获奖经历：学院程序设计竞赛三等奖。\n求职意向：Java后端实习生。\n自我评价：具备基础后端开发能力，项目经验较完整，希望进一步提升Redis、并发和系统设计能力。','2026-07-14 14:26:51','2026-07-14 08:10:29'),(3,'陈雪','13800000003','chenxue@example.com',2,'resumes/chenxue.pdf','姓名：陈雪\n电话：13800000003\n邮箱：chenxue@example.com\n教育经历：2022年9月至今，武汉大学人工智能专业硕士，研究方向为大语言模型应用与检索增强生成。\n技能栈：Python、LangGraph、LangChain、RAG、向量数据库、OpenAI API、SQL、Docker。\n项目经历：企业制度知识库问答系统。负责PDF解析、文本切分、向量检索、来源引用和RAG问答链路。\n项目经历：多Agent招聘辅助平台。负责意图识别、工具路由、结构化简历解析和推荐理由生成。\n实习经历：2025年7月至2025年10月，在某人工智能公司担任大模型应用实习生，参与Agent工作流开发、Prompt优化和接口联调。\n证书：大学英语六级、深度学习专项证书。\n获奖经历：全国大学生人工智能创新应用竞赛二等奖。\n求职意向：AI应用实习生。\n自我评价：熟悉大模型应用开发全流程，能完成从业务需求分析到Agent接口落地。','2026-07-14 14:26:51','2026-07-14 08:10:29'),(4,'周雨桐','13800001001','zhouyutong@example.com',1,'resumes/zhouyutong.pdf','姓名：周雨桐\n电话：13800001001\n邮箱：zhouyutong@example.com\n教育经历：2023年9月至今，中南大学软件工程专业本科，专业排名前20%。\n技能栈：Java、Spring Boot、MyBatis-Plus、MySQL、Redis、Maven、Git。\n项目经历：企业报销审批系统。负责报销申请、审批记录、权限校验和事务处理，使用统一返回结构和全局异常处理。\n项目经历：图书借阅管理系统。实现图书检索、借阅归还和逾期状态统计。\n实习经历：2026年5月至2026年7月，在某互联网公司担任Java开发实习生，参与接口开发、数据库索引优化和联调测试。\n证书：大学英语六级、软件设计师。\n获奖经历：省级大学生软件设计竞赛三等奖。\n求职意向：Java后端实习生。\n自我评价：代码习惯良好，熟悉Spring Boot分层架构，能够快速理解业务流程。','2026-07-14 11:34:41','2026-07-14 08:10:29'),(5,'许安然','13800002002','xuanran@example.com',2,'resumes/xuanran.docx','姓名：许安然\n电话：13800002002\n邮箱：xuanran@example.com\n教育经历：2023年9月至今，电子科技大学软件工程专业本科，主修机器学习、自然语言处理和软件测试。\n技能栈：Python、OpenAI API、RAG、Streamlit、FastAPI、Pandas、Docker。\n项目经历：智能简历分析系统。负责DOCX和PDF文本提取、技能识别、候选人信息结构化和结果展示。\n项目经历：校园知识助手。使用RAG实现课程资料问答，并展示命中文档和相关片段。\n实习经历：2026年1月至2026年3月，在某教育科技公司担任AI应用实习生，参与知识库清洗、接口测试和Prompt迭代。\n证书：大学英语六级、Python程序设计认证。\n获奖经历：校级人工智能应用比赛二等奖。\n求职意向：AI应用实习生。\n自我评价：具备较强的工程实现能力，能够将模型能力集成到Web应用中。','2026-07-14 11:34:41','2026-07-14 08:10:29'),(6,'孙浩然','13800002003','sunhaoran@example.com',2,'resumes/sunhaoran.pdf','姓名：孙浩然\n电话：13800002003\n邮箱：sunhaoran@example.com\n教育经历：2023年9月至今，武汉理工大学计算机科学与技术专业本科，学习机器学习、概率统计和数据库系统。\n技能栈：Python、Pandas、Scikit-learn、SQL、FastAPI、Git。\n项目经历：新闻文本分类项目。完成数据预处理、特征提取、模型训练和准确率对比分析。\n项目经历：招聘数据分析看板。使用Pandas和Plotly统计候选人来源、评分分布和招聘漏斗。\n实习经历：2026年2月至2026年4月，在某数据服务公司担任数据开发实习生，负责数据清洗、报表生成和接口数据核验。\n证书：大学英语四级、数据分析基础认证。\n获奖经历：学院数据分析挑战赛三等奖。\n求职意向：AI应用实习生。\n自我评价：数据处理基础较好，具备模型应用和接口开发经验，正在补充LangGraph与RAG能力。','2026-07-14 11:34:41','2026-07-14 08:10:29');
/*!40000 ALTER TABLE `candidate` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `interview_room`
--

DROP TABLE IF EXISTS `interview_room`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `interview_room` (
  `id` bigint NOT NULL AUTO_INCREMENT COMMENT '会议室ID',
  `room_name` varchar(100) NOT NULL COMMENT '会议室名称',
  `created_time` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_time` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='面试会议室表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `interview_room`
--

LOCK TABLES `interview_room` WRITE;
/*!40000 ALTER TABLE `interview_room` DISABLE KEYS */;
INSERT INTO `interview_room` VALUES (1,'第一会议室','2026-07-14 14:26:51','2026-07-14 14:26:51'),(2,'第二会议室','2026-07-14 14:26:51','2026-07-14 14:26:51');
/*!40000 ALTER TABLE `interview_room` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `interview_schedule`
--

DROP TABLE IF EXISTS `interview_schedule`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `interview_schedule` (
  `id` bigint NOT NULL AUTO_INCREMENT COMMENT '面试安排ID',
  `candidate_id` bigint NOT NULL COMMENT '候选人ID',
  `job_id` bigint NOT NULL COMMENT '岗位ID',
  `interviewer_id` bigint NOT NULL COMMENT '面试官ID',
  `room_id` bigint NOT NULL COMMENT '会议室ID',
  `interview_date` date NOT NULL COMMENT '面试日期',
  `start_time` time NOT NULL COMMENT '开始时间',
  `end_time` time NOT NULL COMMENT '结束时间',
  `duration_minutes` int NOT NULL COMMENT '面试时长',
  `status` varchar(30) DEFAULT 'SCHEDULED' COMMENT '状态：SCHEDULED/CANCELED/FINISHED',
  `created_time` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_time` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='面试排期结果表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `interview_schedule`
--

LOCK TABLES `interview_schedule` WRITE;
/*!40000 ALTER TABLE `interview_schedule` DISABLE KEYS */;
INSERT INTO `interview_schedule` VALUES (1,1,1,2,1,'2026-07-20','10:00:00','11:00:00',60,'SCHEDULED','2026-07-14 14:26:51','2026-07-14 14:26:51'),(2,3,2,3,2,'2026-07-21','14:00:00','15:00:00',60,'SCHEDULED','2026-07-14 14:26:51','2026-07-14 14:26:51');
/*!40000 ALTER TABLE `interview_schedule` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `interviewer_availability`
--

DROP TABLE IF EXISTS `interviewer_availability`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `interviewer_availability` (
  `id` bigint NOT NULL AUTO_INCREMENT COMMENT '面试官可用时间ID',
  `interviewer_id` bigint NOT NULL COMMENT '面试官用户ID',
  `available_date` date NOT NULL COMMENT '可用日期',
  `start_time` time NOT NULL COMMENT '开始时间',
  `end_time` time NOT NULL COMMENT '结束时间',
  `created_time` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_time` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='面试官可用时间表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `interviewer_availability`
--

LOCK TABLES `interviewer_availability` WRITE;
/*!40000 ALTER TABLE `interviewer_availability` DISABLE KEYS */;
/*!40000 ALTER TABLE `interviewer_availability` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `leave_request`
--

DROP TABLE IF EXISTS `leave_request`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `leave_request` (
  `id` bigint NOT NULL AUTO_INCREMENT COMMENT '请假申请ID',
  `user_id` bigint NOT NULL COMMENT '申请人ID',
  `start_time` date NOT NULL COMMENT '开始日期',
  `end_time` date NOT NULL COMMENT '结束日期',
  `days` int NOT NULL COMMENT '请假天数',
  `reason` varchar(255) NOT NULL COMMENT '请假原因',
  `status` varchar(30) NOT NULL DEFAULT 'PENDING' COMMENT '状态：PENDING/APPROVED/REJECTED/CANCELED',
  `create_time` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='请假申请表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `leave_request`
--

LOCK TABLES `leave_request` WRITE;
/*!40000 ALTER TABLE `leave_request` DISABLE KEYS */;
INSERT INTO `leave_request` VALUES (1,3,'2026-07-15','2026-07-15',1,'生病','PENDING','2026-07-15 11:43:03'),(2,3,'2026-07-15','2026-07-15',1,'生病','PENDING','2026-07-15 14:22:42');
/*!40000 ALTER TABLE `leave_request` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `recruit_job`
--

DROP TABLE IF EXISTS `recruit_job`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `recruit_job` (
  `id` bigint NOT NULL AUTO_INCREMENT COMMENT '招聘岗位ID',
  `job_title` varchar(100) NOT NULL COMMENT '岗位名称',
  `job_description` text NOT NULL COMMENT '岗位JD描述',
  `required_skills` text COMMENT '必需技能，JSON字符串存储',
  `preferred_skills` text COMMENT '加分技能，JSON字符串存储',
  `created_time` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_time` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='招聘岗位表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `recruit_job`
--

LOCK TABLES `recruit_job` WRITE;
/*!40000 ALTER TABLE `recruit_job` DISABLE KEYS */;
INSERT INTO `recruit_job` VALUES (1,'Java 后端实习生','负责 Spring Boot 后端接口开发、MySQL 数据库设计和业务流程实现','Java,Spring Boot,MySQL,SQL','Redis,Docker,Git','2026-07-14 14:26:51','2026-07-14 14:26:51'),(2,'AI 应用实习生','负责 RAG 知识库、Agent 工作流和大模型应用开发','Python,LangGraph,RAG,SQL','OpenAI,向量数据库,Docker','2026-07-14 14:26:51','2026-07-14 14:26:51');
/*!40000 ALTER TABLE `recruit_job` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `resume_info`
--

DROP TABLE IF EXISTS `resume_info`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `resume_info` (
  `id` bigint NOT NULL AUTO_INCREMENT COMMENT '简历ID',
  `job_id` bigint NOT NULL COMMENT '关联招聘任务ID',
  `candidate_name` varchar(100) NOT NULL COMMENT '候选人姓名',
  `resume_text` text NOT NULL COMMENT '简历文本内容',
  `score` double DEFAULT '0' COMMENT '综合评分',
  `skills` varchar(500) DEFAULT NULL COMMENT '技能标签',
  `recommendation` varchar(255) DEFAULT NULL COMMENT '推荐建议',
  `create_time` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='简历信息表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `resume_info`
--

LOCK TABLES `resume_info` WRITE;
/*!40000 ALTER TABLE `resume_info` DISABLE KEYS */;
/*!40000 ALTER TABLE `resume_info` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `resume_profile`
--

DROP TABLE IF EXISTS `resume_profile`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `resume_profile` (
  `id` bigint NOT NULL AUTO_INCREMENT COMMENT '简历结构化信息ID',
  `candidate_id` bigint NOT NULL COMMENT '候选人ID',
  `education_json` text COMMENT '教育经历JSON',
  `skills_json` text COMMENT '技能JSON',
  `projects_json` text COMMENT '项目经历JSON',
  `internships_json` text COMMENT '实习经历JSON',
  `certificates_json` text COMMENT '证书JSON',
  `awards_json` text COMMENT '奖项JSON',
  `jd_related_evidence_json` text COMMENT '与JD相关的证据JSON',
  `created_time` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_time` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Agent解析后的简历结构化信息表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `resume_profile`
--

LOCK TABLES `resume_profile` WRITE;
/*!40000 ALTER TABLE `resume_profile` DISABLE KEYS */;
INSERT INTO `resume_profile` VALUES (1,3,'[{\"school\":\"\",\"major\":\"\",\"degree\":\"硕士\",\"startDate\":null,\"endDate\":null}]','[{\"name\":\"Python\",\"type\":\"\",\"evidence\":\"Resume text explicitly mentions Python.\"},{\"name\":\"SQL\",\"type\":\"\",\"evidence\":\"Resume text explicitly mentions SQL.\"},{\"name\":\"LangChain\",\"type\":\"\",\"evidence\":\"Resume text explicitly mentions LangChain.\"},{\"name\":\"LangGraph\",\"type\":\"\",\"evidence\":\"Resume text explicitly mentions LangGraph.\"},{\"name\":\"RAG\",\"type\":\"\",\"evidence\":\"Resume text explicitly mentions RAG.\"},{\"name\":\"OpenAI\",\"type\":\"\",\"evidence\":\"Resume text explicitly mentions OpenAI.\"},{\"name\":\"大模型\",\"type\":\"\",\"evidence\":\"Resume text explicitly mentions 大模型.\"}]','[{\"name\":\"企业制度知识库问答系统。负责PDF解析、文本切分、向量检索、来源引用和RAG问答链路\",\"description\":\"企业制度知识库问答系统。负责PDF解析、文本切分、向量检索、来源引用和RAG问答链路\",\"technologies\":[\"RAG\"],\"responsibilities\":[],\"evidence\":\"企业制度知识库问答系统。负责PDF解析、文本切分、向量检索、来源引用和RAG问答链路\"},{\"name\":\"多Agent招聘辅助平台。负责意图识别、工具路由、结构化简历解析和推荐理由生成\",\"description\":\"多Agent招聘辅助平台。负责意图识别、工具路由、结构化简历解析和推荐理由生成\",\"technologies\":[],\"responsibilities\":[],\"evidence\":\"多Agent招聘辅助平台。负责意图识别、工具路由、结构化简历解析和推荐理由生成\"}]','[{\"company\":\"\",\"position\":\"\",\"description\":\"2025年7月至2025年10月，在某人工智能公司担任大模型应用实习生，参与Agent工作流开发、Prompt优化和接口联调\"}]','[\"大学英语六级、深度学习专项证书\"]','[]','[\"Resume text explicitly mentions RAG, which also appears in the job description.\",\"Resume text explicitly mentions 大模型, which also appears in the job description.\"]','2026-07-14 15:39:03','2026-07-14 15:39:03'),(2,1,'[{\"school\":\"\",\"major\":\"\",\"degree\":\"本科\",\"startDate\":null,\"endDate\":null}]','[{\"name\":\"Java\",\"type\":\"\",\"evidence\":\"Resume text explicitly mentions Java.\"},{\"name\":\"Spring Boot\",\"type\":\"\",\"evidence\":\"Resume text explicitly mentions Spring Boot.\"},{\"name\":\"SQL\",\"type\":\"\",\"evidence\":\"Resume text explicitly mentions SQL.\"},{\"name\":\"MySQL\",\"type\":\"\",\"evidence\":\"Resume text explicitly mentions MySQL.\"},{\"name\":\"Redis\",\"type\":\"\",\"evidence\":\"Resume text explicitly mentions Redis.\"}]','[{\"name\":\"智聘云枢企业HR平台。负责用户登录、请假审批、工作流状态管理和数据库表设计；使用Spring Boot和MyBatis-Plus实现REST接口，并完成Swagger测试\",\"description\":\"智聘云枢企业HR平台。负责用户登录、请假审批、工作流状态管理和数据库表设计；使用Spring Boot和MyBatis-Plus实现REST接口，并完成Swagger测试\",\"technologies\":[\"Spring Boot\"],\"responsibilities\":[],\"evidence\":\"智聘云枢企业HR平台。负责用户登录、请假审批、工作流状态管理和数据库表设计；使用Spring Boot和MyBatis-Plus实现REST接口，并完成Swagger测试\"},{\"name\":\"校园二手交易系统。负责商品管理、订单状态流转和异常处理，使用MySQL完成数据持久化\",\"description\":\"校园二手交易系统。负责商品管理、订单状态流转和异常处理，使用MySQL完成数据持久化\",\"technologies\":[\"SQL\",\"MySQL\"],\"responsibilities\":[],\"evidence\":\"校园二手交易系统。负责商品管理、订单状态流转和异常处理，使用MySQL完成数据持久化\"}]','[{\"company\":\"\",\"position\":\"\",\"description\":\"2026年6月至2026年7月，在某软件科技公司担任Java后端实习生，参与员工管理模块开发、接口测试和Bug修复\"}]','[\"大学英语六级、软件设计师\"]','[]','[\"Resume text explicitly mentions Spring Boot, which also appears in the job description.\",\"Resume text explicitly mentions SQL, which also appears in the job description.\",\"Resume text explicitly mentions MySQL, which also appears in the job description.\"]','2026-07-15 11:42:24','2026-07-15 11:42:24');
/*!40000 ALTER TABLE `resume_profile` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `resume_recommendation`
--

DROP TABLE IF EXISTS `resume_recommendation`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `resume_recommendation` (
  `id` bigint NOT NULL AUTO_INCREMENT COMMENT '推荐理由ID',
  `candidate_id` bigint NOT NULL COMMENT '候选人ID',
  `job_id` bigint NOT NULL COMMENT '岗位ID',
  `recommendation_reason` text COMMENT '推荐理由',
  `risk_notes_json` text COMMENT '风险提示JSON',
  `interview_suggestions_json` text COMMENT '面试建议JSON',
  `created_time` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_time` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Agent生成的推荐理由表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `resume_recommendation`
--

LOCK TABLES `resume_recommendation` WRITE;
/*!40000 ALTER TABLE `resume_recommendation` DISABLE KEYS */;
INSERT INTO `resume_recommendation` VALUES (1,3,2,'Recommended for interview: 陈雪 matched AI 应用实习生 with a score of 88.0.','[\"Verify project ownership and technical depth during interview.\"]','[\"Ask the candidate to explain one project related to AI 应用实习生.\",\"Verify extracted skills with a practical scenario.\"]','2026-07-15 11:24:27','2026-07-15 11:24:27');
/*!40000 ALTER TABLE `resume_recommendation` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `resume_score`
--

DROP TABLE IF EXISTS `resume_score`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `resume_score` (
  `id` bigint NOT NULL AUTO_INCREMENT COMMENT '简历评分结果ID',
  `candidate_id` bigint NOT NULL COMMENT '候选人ID',
  `job_id` bigint NOT NULL COMMENT '岗位ID',
  `skill_score` double DEFAULT '0' COMMENT '技能匹配分',
  `project_score` double DEFAULT '0' COMMENT '项目相关分',
  `experience_score` double DEFAULT '0' COMMENT '实习实践分',
  `education_score` double DEFAULT '0' COMMENT '教育背景分',
  `bonus_score` double DEFAULT '0' COMMENT '加分项',
  `deduction_score` double DEFAULT '0' COMMENT '扣分项',
  `final_score` double DEFAULT '0' COMMENT '最终总分',
  `screening_status` varchar(30) DEFAULT 'PENDING_REVIEW' COMMENT '筛选状态：RECOMMENDED/PENDING_REVIEW/NOT_RECOMMENDED',
  `created_time` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_time` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='后端评分结果表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `resume_score`
--

LOCK TABLES `resume_score` WRITE;
/*!40000 ALTER TABLE `resume_score` DISABLE KEYS */;
INSERT INTO `resume_score` VALUES (1,1,1,85,80,75,80,5,0,82.5,'RECOMMENDED','2026-07-14 14:26:51','2026-07-14 14:26:51'),(2,2,1,65,60,55,75,0,0,64.5,'PENDING_REVIEW','2026-07-14 14:26:51','2026-07-14 14:26:51'),(3,3,2,90,85,80,80,5,0,88,'RECOMMENDED','2026-07-14 14:26:51','2026-07-14 14:26:51');
/*!40000 ALTER TABLE `resume_score` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `salary_record`
--

DROP TABLE IF EXISTS `salary_record`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `salary_record` (
  `id` bigint NOT NULL AUTO_INCREMENT COMMENT '薪资记录ID',
  `user_id` bigint NOT NULL COMMENT '员工ID',
  `salary_month` varchar(20) NOT NULL COMMENT '薪资月份，例如 2026-07',
  `base_salary` decimal(10,2) NOT NULL COMMENT '基本工资',
  `bonus` decimal(10,2) DEFAULT '0.00' COMMENT '奖金',
  `deduction` decimal(10,2) DEFAULT '0.00' COMMENT '扣款',
  `social_security` decimal(10,2) DEFAULT '0.00' COMMENT '社保',
  `tax` decimal(10,2) DEFAULT '0.00' COMMENT '个税',
  `actual_salary` decimal(10,2) NOT NULL COMMENT '实发工资',
  `create_time` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='薪资记录表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `salary_record`
--

LOCK TABLES `salary_record` WRITE;
/*!40000 ALTER TABLE `salary_record` DISABLE KEYS */;
INSERT INTO `salary_record` VALUES (1,1,'2026-07',8000.00,1000.00,200.00,500.00,300.00,8000.00,'2026-07-14 14:26:50'),(2,2,'2026-07',12000.00,2000.00,0.00,800.00,700.00,12500.00,'2026-07-14 14:26:50'),(3,3,'2026-07',10000.00,1500.00,100.00,700.00,600.00,10100.00,'2026-07-14 14:26:50');
/*!40000 ALTER TABLE `salary_record` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `sys_user`
--

DROP TABLE IF EXISTS `sys_user`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `sys_user` (
  `id` bigint NOT NULL AUTO_INCREMENT COMMENT '用户ID',
  `username` varchar(50) NOT NULL COMMENT '登录用户名',
  `password` varchar(100) NOT NULL COMMENT '登录密码',
  `name` varchar(50) NOT NULL COMMENT '真实姓名',
  `department` varchar(50) DEFAULT NULL COMMENT '部门',
  `role` varchar(30) NOT NULL DEFAULT 'employee' COMMENT '角色：employee/hr/manager/admin',
  `manager_id` bigint DEFAULT NULL COMMENT '直属主管ID',
  `create_time` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `username` (`username`)
) ENGINE=InnoDB AUTO_INCREMENT=5 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='用户表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `sys_user`
--

LOCK TABLES `sys_user` WRITE;
/*!40000 ALTER TABLE `sys_user` DISABLE KEYS */;
INSERT INTO `sys_user` VALUES (1,'zhangsan','123456','张三','研发部','employee',2,'2026-07-14 14:26:50'),(2,'manager','123456','王主管','研发部','manager',NULL,'2026-07-14 14:26:50'),(3,'hr','$2a$10$Uzo7bR4rhQU0WudVi6rgjuOjaj2PMn.BPMNcd.iqMKMrH0UKVoxgG','李HR','人事部','hr',NULL,'2026-07-14 14:26:50'),(4,'admin','123456','管理员','系统部','admin',NULL,'2026-07-14 14:26:50');
/*!40000 ALTER TABLE `sys_user` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `workflow_instance`
--

DROP TABLE IF EXISTS `workflow_instance`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `workflow_instance` (
  `id` bigint NOT NULL AUTO_INCREMENT COMMENT '流程实例ID',
  `business_type` varchar(30) NOT NULL COMMENT '业务类型：LEAVE/EXPENSE',
  `business_id` bigint NOT NULL COMMENT '业务单据ID，例如请假ID',
  `state` varchar(30) NOT NULL DEFAULT 'APPROVING' COMMENT '流程状态：APPROVING/FINISHED/REJECTED',
  `current_approver_id` bigint DEFAULT NULL COMMENT '当前审批人ID',
  `create_time` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='流程实例表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `workflow_instance`
--

LOCK TABLES `workflow_instance` WRITE;
/*!40000 ALTER TABLE `workflow_instance` DISABLE KEYS */;
INSERT INTO `workflow_instance` VALUES (1,'LEAVE',1,'APPROVING',NULL,'2026-07-15 11:43:03'),(2,'LEAVE',2,'APPROVING',NULL,'2026-07-15 14:22:42');
/*!40000 ALTER TABLE `workflow_instance` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `workflow_record`
--

DROP TABLE IF EXISTS `workflow_record`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `workflow_record` (
  `id` bigint NOT NULL AUTO_INCREMENT COMMENT '审批记录ID',
  `workflow_id` bigint NOT NULL COMMENT '流程实例ID',
  `approver_id` bigint NOT NULL COMMENT '审批人ID',
  `result` varchar(30) NOT NULL COMMENT '审批结果：PASS/REJECT',
  `comment` varchar(255) DEFAULT NULL COMMENT '审批意见',
  `create_time` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '审批时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='审批记录表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `workflow_record`
--

LOCK TABLES `workflow_record` WRITE;
/*!40000 ALTER TABLE `workflow_record` DISABLE KEYS */;
/*!40000 ALTER TABLE `workflow_record` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Dumping events for database 'hr_agent'
--

--
-- Dumping routines for database 'hr_agent'
--
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-07-16  9:37:09
