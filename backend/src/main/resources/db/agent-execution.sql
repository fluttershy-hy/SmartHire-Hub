
CREATE TABLE IF NOT EXISTS agent_conversation (
 id VARCHAR(36) PRIMARY KEY, user_id BIGINT NOT NULL, context_json LONGTEXT NOT NULL,
 updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS agent_approval (
 id VARCHAR(36) PRIMARY KEY, conversation_id VARCHAR(36) NOT NULL, user_id BIGINT NOT NULL,
 tool_name VARCHAR(80) NOT NULL, version VARCHAR(64) NOT NULL, arguments_json LONGTEXT NOT NULL,
 status VARCHAR(24) NOT NULL, result_json LONGTEXT, expires_at TIMESTAMP NOT NULL,
 created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS agent_tool_audit (
 tool_call_id VARCHAR(36) PRIMARY KEY, trace_id VARCHAR(36) NOT NULL, task_id VARCHAR(36) NOT NULL,
 user_id BIGINT NOT NULL, tool_name VARCHAR(80) NOT NULL, argument_hash VARCHAR(64) NOT NULL,
 status VARCHAR(32) NOT NULL, failure_type VARCHAR(80), duration_ms BIGINT NOT NULL DEFAULT 0,
 retries INT NOT NULL DEFAULT 0, fallback_reason VARCHAR(160), model_version VARCHAR(120),
 prompt_version VARCHAR(80), token_usage BIGINT, result_hash VARCHAR(64), routing_duration_ms BIGINT NOT NULL DEFAULT 0,
 created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
 INDEX idx_audit_task(task_id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS interview_resource_lock (
 resource_type VARCHAR(20) NOT NULL, resource_id BIGINT NOT NULL, resource_date DATE NOT NULL,
 PRIMARY KEY(resource_type,resource_id,resource_date)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS interview_request (
 request_key VARCHAR(128) PRIMARY KEY, argument_hash VARCHAR(64) NOT NULL, schedule_id BIGINT
) ENGINE=InnoDB;
