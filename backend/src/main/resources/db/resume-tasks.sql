CREATE TABLE IF NOT EXISTS resume_candidate_state (
 candidate_id BIGINT NOT NULL PRIMARY KEY,
 requested_version BIGINT NOT NULL DEFAULT 0,
 published_version BIGINT NOT NULL DEFAULT 0
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS resume_processing_task (
 task_id CHAR(36) NOT NULL PRIMARY KEY,
 owner_id BIGINT NOT NULL,
 idempotency_key VARCHAR(128) NOT NULL,
 argument_hash CHAR(64) NOT NULL,
 candidate_id BIGINT,
 resume_version BIGINT,
 candidate_json LONGTEXT,
 job_json LONGTEXT,
 file_name VARCHAR(255) NOT NULL,
 source_channel VARCHAR(100) NOT NULL,
 receiver VARCHAR(100) NOT NULL,
 state VARCHAR(24) NOT NULL,
 attempt INT NOT NULL DEFAULT 0,
 max_attempts INT NOT NULL DEFAULT 3,
 generation BIGINT NOT NULL DEFAULT 0,
 lease_owner VARCHAR(80),
 lease_until DATETIME(6),
 next_attempt_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 error_type VARCHAR(80),
 parse_source VARCHAR(30),
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
 UNIQUE KEY uq_resume_task_request(owner_id,idempotency_key),
 UNIQUE KEY uq_resume_task_version(candidate_id,resume_version),
 KEY idx_resume_task_ready(state,next_attempt_at,created_at),
 KEY idx_resume_task_lease(state,lease_until),
 KEY idx_resume_task_owner(owner_id,created_at)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS resume_processing_result (
 candidate_id BIGINT NOT NULL,
 resume_version BIGINT NOT NULL,
 task_id CHAR(36) NOT NULL,
 result_json LONGTEXT NOT NULL,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 PRIMARY KEY(candidate_id,resume_version),
 UNIQUE KEY uq_resume_result_task(task_id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS resume_task_attempt (
 task_id CHAR(36) NOT NULL,
 generation BIGINT NOT NULL,
 attempt INT NOT NULL,
 worker_id VARCHAR(80) NOT NULL,
 state VARCHAR(24) NOT NULL,
 error_type VARCHAR(80),
 started_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 finished_at DATETIME(6),
 PRIMARY KEY(task_id,generation)
) ENGINE=InnoDB;
