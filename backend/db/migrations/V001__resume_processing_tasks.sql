-- Apply to the existing hr_agent database before enabling resume.tasks.enabled.
-- Contains no destructive changes and is compatible with MySQL 8.
CREATE TABLE IF NOT EXISTS resume_processing_task (
  id VARCHAR(36) NOT NULL PRIMARY KEY,
  requested_by BIGINT NOT NULL,
  idempotency_key VARCHAR(128) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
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
