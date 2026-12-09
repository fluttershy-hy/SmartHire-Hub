package com.hragent.task;

import java.time.LocalDateTime;
import java.util.Map;

/** Polling response deliberately excludes resume text, lease tokens, and idempotency keys. */
public record ResumeTaskView(String taskId, String stage, String status, int attemptCount,
                             Long candidateId, String errorCode, String errorMessage,
                             LocalDateTime createdAt, LocalDateTime updatedAt,
                             Map<String, Object> result) { }
