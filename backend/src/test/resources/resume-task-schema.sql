CREATE TABLE IF NOT EXISTS recruit_job (
  id BIGINT NOT NULL AUTO_INCREMENT,
  job_title VARCHAR(150) NOT NULL,
  job_description TEXT NOT NULL,
  required_skills LONGTEXT DEFAULT NULL,
  preferred_skills LONGTEXT DEFAULT NULL,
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
  education_json LONGTEXT DEFAULT NULL,
  skills_json LONGTEXT DEFAULT NULL,
  projects_json LONGTEXT DEFAULT NULL,
  internships_json LONGTEXT DEFAULT NULL,
  certificates_json LONGTEXT DEFAULT NULL,
  awards_json LONGTEXT DEFAULT NULL,
  jd_related_evidence_json LONGTEXT DEFAULT NULL,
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
  risk_notes_json LONGTEXT DEFAULT NULL,
  interview_suggestions_json LONGTEXT DEFAULT NULL,
  created_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_resume_recommendation_candidate_job (candidate_id, job_id),
  CONSTRAINT fk_resume_recommendation_candidate FOREIGN KEY (candidate_id) REFERENCES candidate(id) ON DELETE CASCADE,
  CONSTRAINT fk_resume_recommendation_job FOREIGN KEY (job_id) REFERENCES recruit_job(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Apply to the existing hr_agent database before enabling resume.tasks.enabled.
-- Contains no destructive changes and is compatible with MySQL 8.
CREATE TABLE IF NOT EXISTS resume_processing_task (
  id VARCHAR(36) NOT NULL PRIMARY KEY,
  requested_by BIGINT NOT NULL,
  idempotency_key VARCHAR(128) NOT NULL,
  input_hash CHAR(64) NOT NULL,
  job_id BIGINT NOT NULL,
  file_name VARCHAR(255) NOT NULL,
  resume_text LONGTEXT NOT NULL,
  source_channel VARCHAR(100) NOT NULL,
  receiver VARCHAR(100) NOT NULL,
  candidate_id BIGINT NULL,
  stage VARCHAR(32) NOT NULL,
  status VARCHAR(20) NOT NULL,
  attempt_count INT NOT NULL DEFAULT 0,
  lease_token VARCHAR(36) NULL,
  lease_until DATETIME(3) NULL,
  next_attempt_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  error_code VARCHAR(40) NULL,
  error_message VARCHAR(255) NULL,
  result_json LONGTEXT NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  UNIQUE KEY uk_resume_task_request (requested_by, idempotency_key),
  KEY idx_resume_task_ready (status, next_attempt_at),
  KEY idx_resume_task_lease (status, lease_until)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
