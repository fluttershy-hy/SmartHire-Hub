package com.hragent.task;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;
import java.time.LocalDateTime;

/** Internal durable state. Never serialize this entity to an API response. */
@Data
@TableName("resume_processing_task")
public class ResumeTask {
    @TableId(type = IdType.INPUT)
    private String id;
    private Long requestedBy;
    private String idempotencyKey;
    private String inputHash;
    private Long jobId;
    private String fileName;
    private String resumeText;
    private String sourceChannel;
    private String receiver;
    private Long candidateId;
    private String stage;
    private String status;
    private Integer attemptCount;
    private String leaseToken;
    private LocalDateTime leaseUntil;
    private LocalDateTime nextAttemptAt;
    private String errorCode;
    private String errorMessage;
    private String resultJson;
    private LocalDateTime createdAt;
    private LocalDateTime updatedAt;
}
