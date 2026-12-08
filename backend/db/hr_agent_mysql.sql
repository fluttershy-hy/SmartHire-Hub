-- 智企云枢 HR Agent 数据库初始化脚本
-- 适用版本：MySQL 8.0+，字符集：utf8mb4
-- 执行方式：mysql -u root -p < backend/db/hr_agent_mysql.sql

CREATE DATABASE IF NOT EXISTS hr_agent
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;

USE hr_agent;

CREATE TABLE IF NOT EXISTS sys_user (
  id BIGINT NOT NULL AUTO_INCREMENT,
  username VARCHAR(64) NOT NULL,
  password VARCHAR(255) NOT NULL,
  name VARCHAR(100) NOT NULL,
  department VARCHAR(100) DEFAULT NULL,
  role VARCHAR(32) NOT NULL DEFAULT 'employee',
  manager_id BIGINT DEFAULT NULL,
  create_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_sys_user_username (username),
  KEY idx_sys_user_manager_id (manager_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS recruit_job (
  id BIGINT NOT NULL AUTO_INCREMENT,
  job_title VARCHAR(150) NOT NULL,
  job_description TEXT NOT NULL,
  required_skills JSON DEFAULT NULL,
  preferred_skills JSON DEFAULT NULL,
  created_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_recruit_job_title (job_title)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS candidate (
  id BIGINT NOT NULL AUTO_INCREMENT,
  name VARCHAR(100) NOT NULL,
  phone VARCHAR(32) DEFAULT NULL,
  email VARCHAR(255) DEFAULT NULL,
  job_id BIGINT NOT NULL,
  resume_file_url VARCHAR(512) DEFAULT NULL,
  raw_resume_text LONGTEXT DEFAULT NULL,
  created_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_candidate_job_id (job_id),
  KEY idx_candidate_name (name),
  CONSTRAINT fk_candidate_job FOREIGN KEY (job_id) REFERENCES recruit_job(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS resume_profile (
  id BIGINT NOT NULL AUTO_INCREMENT,
  candidate_id BIGINT NOT NULL,
  education_json JSON DEFAULT NULL,
  skills_json JSON DEFAULT NULL,
  projects_json JSON DEFAULT NULL,
  internships_json JSON DEFAULT NULL,
  certificates_json JSON DEFAULT NULL,
  awards_json JSON DEFAULT NULL,
  jd_related_evidence_json JSON DEFAULT NULL,
  created_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_resume_profile_candidate_id (candidate_id),
  CONSTRAINT fk_resume_profile_candidate FOREIGN KEY (candidate_id) REFERENCES candidate(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS resume_score (
  id BIGINT NOT NULL AUTO_INCREMENT,
  candidate_id BIGINT NOT NULL,
  job_id BIGINT NOT NULL,
  skill_score DECIMAL(5,2) NOT NULL DEFAULT 0.00,
  project_score DECIMAL(5,2) NOT NULL DEFAULT 0.00,
  experience_score DECIMAL(5,2) NOT NULL DEFAULT 0.00,
  education_score DECIMAL(5,2) NOT NULL DEFAULT 0.00,
  bonus_score DECIMAL(5,2) NOT NULL DEFAULT 0.00,
  deduction_score DECIMAL(5,2) NOT NULL DEFAULT 0.00,
  final_score DECIMAL(5,2) NOT NULL DEFAULT 0.00,
  screening_status VARCHAR(32) NOT NULL DEFAULT 'PENDING_REVIEW',
  created_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_resume_score_candidate_id (candidate_id),
  KEY idx_resume_score_job_status (job_id, screening_status),
  CONSTRAINT fk_resume_score_candidate FOREIGN KEY (candidate_id) REFERENCES candidate(id) ON DELETE CASCADE,
  CONSTRAINT fk_resume_score_job FOREIGN KEY (job_id) REFERENCES recruit_job(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS resume_recommendation (
  id BIGINT NOT NULL AUTO_INCREMENT,
  candidate_id BIGINT NOT NULL,
  job_id BIGINT NOT NULL,
  recommendation_reason TEXT DEFAULT NULL,
  risk_notes_json JSON DEFAULT NULL,
  interview_suggestions_json JSON DEFAULT NULL,
  created_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_resume_recommendation_candidate_job (candidate_id, job_id),
  CONSTRAINT fk_resume_recommendation_candidate FOREIGN KEY (candidate_id) REFERENCES candidate(id) ON DELETE CASCADE,
  CONSTRAINT fk_resume_recommendation_job FOREIGN KEY (job_id) REFERENCES recruit_job(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 兼容早期 ResumeInfo 实体；当前主流程使用 candidate/resume_profile/resume_score。
CREATE TABLE IF NOT EXISTS resume_info (
  id BIGINT NOT NULL AUTO_INCREMENT,
  job_id BIGINT DEFAULT NULL,
  candidate_name VARCHAR(100) NOT NULL,
  resume_text LONGTEXT DEFAULT NULL,
  score DECIMAL(5,2) DEFAULT NULL,
  skills TEXT DEFAULT NULL,
  recommendation TEXT DEFAULT NULL,
  create_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_resume_info_job_id (job_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS interview_room (
  id BIGINT NOT NULL AUTO_INCREMENT,
  room_name VARCHAR(100) NOT NULL,
  created_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_interview_room_name (room_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS interviewer_availability (
  id BIGINT NOT NULL AUTO_INCREMENT,
  interviewer_id BIGINT NOT NULL,
  available_date DATE NOT NULL,
  start_time TIME NOT NULL,
  end_time TIME NOT NULL,
  created_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_interviewer_availability (interviewer_id, available_date, start_time, end_time),
  KEY idx_interviewer_availability_date (available_date),
  CONSTRAINT fk_interviewer_availability_user FOREIGN KEY (interviewer_id) REFERENCES sys_user(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS interview_schedule (
  id BIGINT NOT NULL AUTO_INCREMENT,
  candidate_id BIGINT NOT NULL,
  job_id BIGINT NOT NULL,
  interviewer_id BIGINT NOT NULL,
  room_id BIGINT NOT NULL,
  interview_date DATE NOT NULL,
  start_time TIME NOT NULL,
  end_time TIME NOT NULL,
  duration_minutes INT NOT NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'SCHEDULED',
  created_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_interview_schedule_candidate_date (candidate_id, interview_date),
  KEY idx_interview_schedule_interviewer_date (interviewer_id, interview_date),
  KEY idx_interview_schedule_room_date (room_id, interview_date),
  KEY idx_interview_schedule_job_date (job_id, interview_date),
  CONSTRAINT fk_interview_schedule_candidate FOREIGN KEY (candidate_id) REFERENCES candidate(id),
  CONSTRAINT fk_interview_schedule_job FOREIGN KEY (job_id) REFERENCES recruit_job(id),
  CONSTRAINT fk_interview_schedule_interviewer FOREIGN KEY (interviewer_id) REFERENCES sys_user(id),
  CONSTRAINT fk_interview_schedule_room FOREIGN KEY (room_id) REFERENCES interview_room(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS leave_request (
  id BIGINT NOT NULL AUTO_INCREMENT,
  user_id BIGINT NOT NULL,
  start_time DATE NOT NULL,
  end_time DATE NOT NULL,
  days INT NOT NULL,
  reason VARCHAR(1000) NOT NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  create_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_leave_request_user_time (user_id, create_time),
  KEY idx_leave_request_status (status),
  CONSTRAINT fk_leave_request_user FOREIGN KEY (user_id) REFERENCES sys_user(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS workflow_instance (
  id BIGINT NOT NULL AUTO_INCREMENT,
  business_type VARCHAR(32) NOT NULL,
  business_id BIGINT NOT NULL,
  state VARCHAR(32) NOT NULL DEFAULT 'APPROVING',
  current_approver_id BIGINT DEFAULT NULL,
  create_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_workflow_business (business_type, business_id),
  KEY idx_workflow_pending (current_approver_id, state, create_time),
  CONSTRAINT fk_workflow_approver FOREIGN KEY (current_approver_id) REFERENCES sys_user(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS workflow_record (
  id BIGINT NOT NULL AUTO_INCREMENT,
  workflow_id BIGINT NOT NULL,
  approver_id BIGINT NOT NULL,
  result VARCHAR(32) NOT NULL,
  comment VARCHAR(1000) DEFAULT NULL,
  create_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_workflow_record_workflow_time (workflow_id, create_time),
  CONSTRAINT fk_workflow_record_workflow FOREIGN KEY (workflow_id) REFERENCES workflow_instance(id) ON DELETE CASCADE,
  CONSTRAINT fk_workflow_record_approver FOREIGN KEY (approver_id) REFERENCES sys_user(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS salary_record (
  id BIGINT NOT NULL AUTO_INCREMENT,
  user_id BIGINT NOT NULL,
  salary_month CHAR(7) NOT NULL,
  base_salary DECIMAL(12,2) NOT NULL DEFAULT 0.00,
  bonus DECIMAL(12,2) NOT NULL DEFAULT 0.00,
  deduction DECIMAL(12,2) NOT NULL DEFAULT 0.00,
  social_security DECIMAL(12,2) NOT NULL DEFAULT 0.00,
  tax DECIMAL(12,2) NOT NULL DEFAULT 0.00,
  actual_salary DECIMAL(12,2) NOT NULL DEFAULT 0.00,
  create_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_salary_record_user_month (user_id, salary_month),
  CONSTRAINT fk_salary_record_user FOREIGN KEY (user_id) REFERENCES sys_user(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 仅用于本地演示。当前后端登录逻辑仍使用明文密码，正式环境须改为 BCrypt 后再替换本段数据。
INSERT INTO sys_user (id, username, password, name, department, role, manager_id)
VALUES
  (1, 'admin', '$2b$10$HYdsyF83PuDFTCTlmLngMO6LwnqSTYqTtMIVj7d9QjPmJLHqrrPlq', '系统管理员', '平台运维组', 'admin', NULL),
  (2, 'manager', '$2b$10$HYdsyF83PuDFTCTlmLngMO6LwnqSTYqTtMIVj7d9QjPmJLHqrrPlq', '王主管', '研发部', 'manager', NULL),
  (3, 'hr', '$2b$10$HYdsyF83PuDFTCTlmLngMO6LwnqSTYqTtMIVj7d9QjPmJLHqrrPlq', '陈HR', '人力资源部', 'hr', 1),
  (4, 'employee', '$2b$10$HYdsyF83PuDFTCTlmLngMO6LwnqSTYqTtMIVj7d9QjPmJLHqrrPlq', '张三', '研发部', 'employee', 2)
ON DUPLICATE KEY UPDATE
  name = VALUES(name), department = VALUES(department), role = VALUES(role), manager_id = VALUES(manager_id);

INSERT INTO recruit_job (id, job_title, job_description, required_skills, preferred_skills)
VALUES
  (1, 'AI 应用实习生', '参与 RAG、Agent 工作流和企业知识库应用开发。', JSON_ARRAY('Python', 'FastAPI', 'RAG', 'LangGraph'), JSON_ARRAY('Docker')),
  (2, 'Java 后端实习生', '负责 Spring Boot 接口、数据库设计和业务流程开发。', JSON_ARRAY('Java', 'Spring Boot', 'MySQL', 'RESTful API'), JSON_ARRAY('Redis', 'Docker')),
  (3, '前端开发实习生', '负责 Vue3 页面、组件开发和接口联调。', JSON_ARRAY('Vue3', 'TypeScript', '组件化', '接口对接'), JSON_ARRAY('可视化看板')),
  (4, '产品助理', '负责需求分析、原型设计、数据整理和沟通协作。', JSON_ARRAY('需求分析', '原型设计', '数据整理', '沟通协作'), JSON_ARRAY('HR系统'))
ON DUPLICATE KEY UPDATE
  job_description = VALUES(job_description), required_skills = VALUES(required_skills), preferred_skills = VALUES(preferred_skills);

INSERT INTO candidate (id, name, phone, email, job_id, resume_file_url, raw_resume_text)
VALUES
  (1, '候选人A', '13800000001', 'candidate-a@example.com', 1, 'candidate_a.txt', '本科，熟悉 Python、FastAPI、RAG、LangGraph，参与过企业知识库 Agent 项目。'),
  (2, '候选人B', '13800000002', 'candidate-b@example.com', 2, 'candidate_b.txt', '本科，熟悉 Java、Spring Boot、MySQL、SQL，完成过后台接口开发项目。')
ON DUPLICATE KEY UPDATE
  name = VALUES(name), job_id = VALUES(job_id), raw_resume_text = VALUES(raw_resume_text);

INSERT INTO resume_score (candidate_id, job_id, skill_score, project_score, experience_score, education_score, bonus_score, deduction_score, final_score, screening_status)
VALUES
  (1, 1, 90, 85, 75, 80, 5, 0, 85, 'RECOMMENDED'),
  (2, 2, 90, 80, 75, 80, 5, 0, 84, 'RECOMMENDED')
ON DUPLICATE KEY UPDATE
  skill_score = VALUES(skill_score), project_score = VALUES(project_score), experience_score = VALUES(experience_score),
  education_score = VALUES(education_score), bonus_score = VALUES(bonus_score), deduction_score = VALUES(deduction_score),
  final_score = VALUES(final_score), screening_status = VALUES(screening_status);

INSERT INTO interview_room (id, room_name)
VALUES (1, 'A-301'), (2, '线上会议室')
ON DUPLICATE KEY UPDATE room_name = VALUES(room_name);

INSERT INTO interviewer_availability (interviewer_id, available_date, start_time, end_time)
VALUES (2, CURRENT_DATE + INTERVAL 1 DAY, '09:00:00', '18:00:00')
ON DUPLICATE KEY UPDATE end_time = VALUES(end_time);

INSERT INTO salary_record (user_id, salary_month, base_salary, bonus, deduction, social_security, tax, actual_salary)
VALUES (4, DATE_FORMAT(CURRENT_DATE, '%Y-%m'), 8000, 500, 0, 400, 180, 7920)
ON DUPLICATE KEY UPDATE actual_salary = VALUES(actual_salary);
