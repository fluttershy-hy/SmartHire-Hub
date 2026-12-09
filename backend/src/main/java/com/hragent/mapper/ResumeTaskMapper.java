package com.hragent.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.hragent.task.ResumeTask;
import org.apache.ibatis.annotations.*;
import java.util.List;

@Mapper
public interface ResumeTaskMapper extends BaseMapper<ResumeTask> {
    @Select("SELECT CURRENT_TIMESTAMP(3)")
    java.time.LocalDateTime databaseNow();

    @Select("SELECT * FROM resume_processing_task WHERE requested_by=#{userId} AND idempotency_key=#{key}")
    ResumeTask findByKey(@Param("userId") Long userId, @Param("key") String key);

    @Select("""
        SELECT id FROM resume_processing_task
        WHERE (status IN ('QUEUED', 'RETRY_WAIT') AND next_attempt_at <= CURRENT_TIMESTAMP(3))
           OR (status = 'RUNNING' AND lease_until <= CURRENT_TIMESTAMP(3))
        ORDER BY created_at, id LIMIT #{limit}
        """)
    List<String> findReadyIds(@Param("limit") int limit);

    @Update("""
        UPDATE resume_processing_task SET status='RUNNING', lease_token=#{token},
          lease_until=TIMESTAMPADD(SECOND, #{leaseSeconds}, CURRENT_TIMESTAMP(3)),
          attempt_count=attempt_count+1, updated_at=CURRENT_TIMESTAMP(3)
        WHERE id=#{id} AND (
          (status IN ('QUEUED', 'RETRY_WAIT') AND next_attempt_at <= CURRENT_TIMESTAMP(3))
          OR (status='RUNNING' AND lease_until <= CURRENT_TIMESTAMP(3)))
        """)
    int claim(@Param("id") String id, @Param("token") String token, @Param("leaseSeconds") int leaseSeconds);

    @Select("""
        SELECT * FROM resume_processing_task WHERE id=#{id} AND status='RUNNING'
        AND lease_token=#{token} AND lease_until > CURRENT_TIMESTAMP(3) FOR UPDATE
        """)
    ResumeTask lockOwned(@Param("id") String id, @Param("token") String token);

    @Select("SELECT * FROM resume_processing_task WHERE id=#{id} FOR UPDATE")
    ResumeTask lockTask(@Param("id") String id);

    /** Explicit nullable assignments clear leases and errors at each transition. */
    @Update("""
        UPDATE resume_processing_task SET candidate_id=#{candidateId}, stage=#{stage}, status=#{status},
          attempt_count=#{attemptCount}, lease_token=NULL, lease_until=NULL,
          next_attempt_at=#{nextAttemptAt}, error_code=#{errorCode}, error_message=#{errorMessage},
          result_json=#{resultJson}, updated_at=CURRENT_TIMESTAMP(3) WHERE id=#{id}
        """)
    int saveLocked(ResumeTask task);
}
