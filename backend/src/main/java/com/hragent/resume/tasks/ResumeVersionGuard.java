package com.hragent.resume.tasks;

import org.springframework.context.annotation.DependsOn;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import java.util.Map;

@Component
@DependsOn("resumeTaskSchema")
public class ResumeVersionGuard {
    private final JdbcTemplate jdbc;
    public ResumeVersionGuard(JdbcTemplate jdbc) { this.jdbc = jdbc; }

    public Map<String,Object> lock(Long candidateId) {
        if (!TransactionSynchronizationManager.isActualTransactionActive())
            throw new IllegalStateException("Resume publication requires a transaction");
        // ON DUPLICATE KEY UPDATE obtains an exclusive lock immediately. INSERT
        // IGNORE gives concurrent readers shared locks that can deadlock when
        // both subsequently upgrade to SELECT FOR UPDATE.
        jdbc.update("INSERT INTO resume_candidate_state(candidate_id) VALUES(?) ON DUPLICATE KEY UPDATE candidate_id=VALUES(candidate_id)", candidateId);
        return jdbc.queryForMap("SELECT * FROM resume_candidate_state WHERE candidate_id=? FOR UPDATE", candidateId);
    }

    public void requirePublished(Long candidateId) {
        Map<String,Object> version = lock(candidateId);
        if (((Number)version.get("requested_version")).longValue() != ((Number)version.get("published_version")).longValue())
            throw new IllegalStateException("最新简历尚未发布，请在后台任务中查看进度或重试");
    }
}
