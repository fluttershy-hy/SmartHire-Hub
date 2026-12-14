package com.hragent.resume.tasks;

import com.hragent.cache.RecruitmentReadCache;
import com.hragent.cache.RecruitmentReadCache.Region;
import com.hragent.entity.Candidate;
import com.hragent.entity.RecruitJob;
import com.hragent.mapper.CandidateMapper;
import com.hragent.mapper.RecruitJobMapper;
import com.hragent.mapper.SysUserMapper;
import com.hragent.service.ResumeDocumentTextExtractor;
import com.hragent.tools.ExecutionJson;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.DependsOn;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

import java.util.*;
import java.util.concurrent.ThreadLocalRandom;

@Service
@DependsOn("resumeTaskSchema")
public class ResumeTaskStore {
    public record Claim(String taskId, Long candidateId, long version, int attempt, int maxAttempts,
                        long generation, String workerId, Candidate candidate, RecruitJob job) {}
    private final JdbcTemplate jdbc;
    private final ExecutionJson json;
    private final CandidateMapper candidates;
    private final RecruitJobMapper jobs;
    private final SysUserMapper users;
    private final ResumeVersionGuard versions;
    private final ResumePublication publication;
    private final ResumeDocumentTextExtractor extractor;
    private final RecruitmentReadCache cache;
    private final TransactionTemplate transaction;
    private final int leaseSeconds;
    private final int maxAttempts;
    private final long retryBaseMillis;

    public ResumeTaskStore(JdbcTemplate jdbc, ExecutionJson json, CandidateMapper candidates,
            RecruitJobMapper jobs, SysUserMapper users, ResumeVersionGuard versions,
            ResumePublication publication, ResumeDocumentTextExtractor extractor, RecruitmentReadCache cache,
            PlatformTransactionManager manager, @Value("${resume.tasks.lease-seconds:30}") int leaseSeconds,
            @Value("${resume.tasks.max-attempts:3}") int maxAttempts,
            @Value("${resume.tasks.retry-base-ms:1000}") long retryBaseMillis) {
        if (leaseSeconds < 3 || maxAttempts < 1 || maxAttempts > 10 || retryBaseMillis < 1)
            throw new IllegalArgumentException("Invalid resume worker configuration");
        this.jdbc = jdbc; this.json = json; this.candidates = candidates; this.jobs = jobs;
        this.users = users; this.versions = versions; this.publication = publication;
        this.cache=cache; this.extractor = extractor; this.leaseSeconds = leaseSeconds; this.maxAttempts = maxAttempts;
        this.retryBaseMillis = retryBaseMillis;
        transaction = new TransactionTemplate(manager);
        transaction.setIsolationLevel(TransactionDefinition.ISOLATION_READ_COMMITTED);
        transaction.setTimeout(15);
    }

    public int leaseSeconds() { return leaseSeconds; }

    public void authorize(Long userId) {
        var user = users.selectById(userId);
        if (user == null || !Set.of("hr", "admin").contains(user.getRole()))
            throw new SecurityException("当前账号无权处理简历任务");
    }

    private void authorizeTask(Long userId, Map<String,Object> task) {
        authorize(userId);
        var user = users.selectById(userId);
        if (number(task, "owner_id") != userId && !"admin".equals(user.getRole()))
            throw new SecurityException("无权访问其他用户的简历任务");
    }

    public Map<String,Object> submit(Long ownerId, Long candidateId, Long jobId, String text,
            String fileName, String sourceChannel, String receiver, String requestKey, String fileHash) {
        return submitVersion(ownerId, candidateId, jobId, text, fileName, sourceChannel, receiver, requestKey, fileHash, null);
    }

    private Map<String,Object> submitVersion(Long ownerId, Long candidateId, Long jobId, String text,
            String fileName, String sourceChannel, String receiver, String requestKey, String fileHash,
            Long expectedVersion) {
        authorize(ownerId);
        if (jobId == null || text == null || text.isBlank()) throw new IllegalArgumentException("岗位和简历文本不能为空");
        if (fileName == null || fileName.isBlank() || fileName.length() > 255
                || sourceChannel == null || receiver == null || sourceChannel.length() > 100 || receiver.length() > 100)
            throw new IllegalArgumentException("简历来源信息过长");
        String key = requestKey == null || requestKey.isBlank() ? UUID.randomUUID().toString() : requestKey;
        if (key.length() > 128) throw new IllegalArgumentException("幂等键过长");
        Map<String,Object> parameters = new LinkedHashMap<>();
        parameters.put("candidateId", candidateId); parameters.put("jobId", jobId);
        parameters.put("fileHash", fileHash); parameters.put("fileName", fileName);
        parameters.put("sourceChannel", sourceChannel); parameters.put("receiver", receiver);
        String hash = json.hash(parameters);
        return transaction.execute(status -> {
            String id = UUID.randomUUID().toString();
            jdbc.update("INSERT INTO resume_processing_task(task_id,owner_id,idempotency_key,argument_hash,file_name,source_channel,receiver,state,max_attempts) VALUES(?,?,?,?,?,?,?,'CREATING',?) ON DUPLICATE KEY UPDATE task_id=task_id",
                    id, ownerId, key, hash, fileName, sourceChannel, receiver, maxAttempts);
            Map<String,Object> request = jdbc.queryForMap("SELECT * FROM resume_processing_task WHERE owner_id=? AND idempotency_key=? FOR UPDATE", ownerId, key);
            if (!hash.equals(request.get("argument_hash"))) throw new IllegalArgumentException("幂等键已用于不同的上传参数");
            if (!id.equals(request.get("task_id"))) return view(ownerId, String.valueOf(request.get("task_id")));
            RecruitJob job = jobs.selectById(jobId);
            if (job == null) throw new IllegalArgumentException("招聘岗位不存在");
            Candidate snapshot;
            if (candidateId == null) {
                snapshot = new Candidate();
                snapshot.setJobId(jobId);
                snapshot.setName(extractor.guessCandidateName(text, fileName));
                snapshot.setRawResumeText(text);
                snapshot.setResumeFileUrl(fileName);
                candidates.insert(snapshot);
                cache.invalidateAfterCommit(Region.DASHBOARD);
            } else {
                snapshot = candidates.selectById(candidateId);
                if (snapshot == null || !jobId.equals(snapshot.getJobId()))
                    throw new IllegalArgumentException("候选人与招聘岗位不匹配");
            }
            Map<String,Object> current = versions.lock(snapshot.getId());
            if (expectedVersion != null && number(current, "requested_version") != expectedVersion)
                throw new IllegalStateException("简历输入已更新，请重新提交处理任务");
            long version = number(current, "requested_version") + 1;
            snapshot.setName(extractor.guessCandidateName(text, fileName));
            snapshot.setRawResumeText(text);
            snapshot.setResumeFileUrl(fileName);
            snapshot.setPhone(null); snapshot.setEmail(null);
            jdbc.update("UPDATE resume_candidate_state SET requested_version=? WHERE candidate_id=?", version, snapshot.getId());
            jdbc.update("UPDATE resume_processing_task SET state='SUPERSEDED',lease_owner=NULL,lease_until=NULL,error_type='NEWER_VERSION' WHERE candidate_id=? AND state IN ('PENDING','RETRY_WAIT','RUNNING')", snapshot.getId());
            jdbc.update("UPDATE resume_task_attempt a JOIN resume_processing_task t ON t.task_id=a.task_id SET a.state='SUPERSEDED',a.finished_at=CURRENT_TIMESTAMP(6) WHERE t.candidate_id=? AND t.state='SUPERSEDED' AND a.finished_at IS NULL", snapshot.getId());
            jdbc.update("UPDATE resume_processing_task SET candidate_id=?,resume_version=?,candidate_json=?,job_json=?,state='PENDING' WHERE task_id=?",
                    snapshot.getId(), version, json.write(snapshot), json.write(job), id);
            return view(ownerId, id);
        });
    }

    public Map<String,Object> reprocess(Long ownerId, Long candidateId, String requestKey) {
        authorize(ownerId);
        Candidate candidate = candidates.selectById(candidateId);
        if (candidate == null) throw new IllegalArgumentException("候选人不存在");
        List<Long> versions = jdbc.queryForList("SELECT requested_version FROM resume_candidate_state WHERE candidate_id=?",
                Long.class, candidateId);
        long version = versions.isEmpty() ? 0 : versions.get(0);
        if (version > 0) {
            List<String> snapshots = jdbc.queryForList("SELECT candidate_json FROM resume_processing_task WHERE candidate_id=? AND resume_version=?",
                    String.class, candidateId, version);
            if (!snapshots.isEmpty()) candidate = json.read(snapshots.get(0), Candidate.class);
        }
        return submitVersion(ownerId, candidateId, candidate.getJobId(), candidate.getRawResumeText(),
                candidate.getResumeFileUrl(), "", "", requestKey, json.hash(candidate.getRawResumeText()), version);
    }

    public Claim claim(String workerId) {
        return transaction.execute(status -> {
            // Lock only one available task; expired-lease cleanup follows the same
            // task -> attempt lock order as publication and supersession.
            List<Map<String,Object>> rows = jdbc.queryForList("SELECT * FROM resume_processing_task WHERE (state IN ('PENDING','RETRY_WAIT') AND next_attempt_at<=CURRENT_TIMESTAMP(6) AND attempt<max_attempts) OR (state='RUNNING' AND lease_until<CURRENT_TIMESTAMP(6)) ORDER BY next_attempt_at,created_at LIMIT 1 FOR UPDATE SKIP LOCKED");
            if (rows.isEmpty()) return null;
            Map<String,Object> row = rows.get(0);
            String id = (String)row.get("task_id");
            if ("RUNNING".equals(row.get("state"))) {
                jdbc.update("UPDATE resume_task_attempt SET state='LEASE_EXPIRED',error_type='LEASE_EXPIRED',finished_at=CURRENT_TIMESTAMP(6) WHERE task_id=? AND generation=? AND finished_at IS NULL", id, number(row,"generation"));
                if (number(row,"attempt") >= number(row,"max_attempts")) {
                    jdbc.update("UPDATE resume_processing_task SET state='FAILED',error_type='LEASE_EXPIRED_MAX_ATTEMPTS',lease_owner=NULL,lease_until=NULL WHERE task_id=?",id);
                    return null;
                }
            }
            long generation = number(row, "generation") + 1;
            int attempt = (int)number(row, "attempt") + 1;
            jdbc.update("UPDATE resume_processing_task SET state='RUNNING',attempt=?,generation=?,lease_owner=?,lease_until=TIMESTAMPADD(SECOND,?,CURRENT_TIMESTAMP(6)),error_type=NULL WHERE task_id=?",
                    attempt, generation, workerId, leaseSeconds, id);
            jdbc.update("INSERT INTO resume_task_attempt(task_id,generation,attempt,worker_id,state) VALUES(?,?,?,?,'RUNNING')", id, generation, attempt, workerId);
            return new Claim(id, number(row,"candidate_id"), number(row,"resume_version"), attempt,
                    (int)number(row,"max_attempts"), generation, workerId,
                    json.read((String)row.get("candidate_json"), Candidate.class),
                    json.read((String)row.get("job_json"), RecruitJob.class));
        });
    }

    public boolean heartbeat(Claim claim) {
        return jdbc.update("UPDATE resume_processing_task SET lease_until=TIMESTAMPADD(SECOND,?,CURRENT_TIMESTAMP(6)) WHERE task_id=? AND state='RUNNING' AND generation=? AND lease_owner=? AND lease_until>CURRENT_TIMESTAMP(6)",
                leaseSeconds, claim.taskId(), claim.generation(), claim.workerId()) == 1;
    }

    public boolean publish(Claim claim, PreparedResume prepared) {
        return Boolean.TRUE.equals(transaction.execute(status -> {
            Map<String,Object> state = versions.lock(claim.candidateId());
            Map<String,Object> task = jdbc.queryForMap("SELECT *,lease_until>CURRENT_TIMESTAMP(6) AS lease_valid FROM resume_processing_task WHERE task_id=? FOR UPDATE", claim.taskId());
            if (!owns(task, claim) || !leaseValid(task)
                    || number(state,"requested_version") != claim.version()) return false;
            Map<String,Object> result = publication.publish(prepared, claim.job(), (String)task.get("file_name"),
                    (String)task.get("source_channel"), (String)task.get("receiver"));
            result.put("resumeVersion", claim.version());
            result.put("taskId", claim.taskId());
            result.put("parseSource", prepared.parseSource());
            jdbc.update("INSERT INTO resume_processing_result(candidate_id,resume_version,task_id,result_json) VALUES(?,?,?,?)",
                    claim.candidateId(), claim.version(), claim.taskId(), json.write(result));
            jdbc.update("UPDATE resume_candidate_state SET published_version=? WHERE candidate_id=?", claim.version(), claim.candidateId());
            jdbc.update("UPDATE resume_processing_task SET state='SUCCEEDED',parse_source=?,lease_owner=NULL,lease_until=NULL,error_type=NULL WHERE task_id=?",
                    prepared.parseSource(), claim.taskId());
            finishAttempt(claim, "SUCCEEDED", null);
            return true;
        }));
    }

    private boolean leaseValid(Map<String,Object> task) {
        Object value = task.get("lease_valid");
        return Boolean.TRUE.equals(value) || (value instanceof Number number && number.intValue() == 1);
    }

    private boolean owns(Map<String,Object> task, Claim claim) {
        return "RUNNING".equals(task.get("state")) && number(task,"generation") == claim.generation()
                && claim.workerId().equals(task.get("lease_owner"));
    }

    public void fail(Claim claim, String errorType, boolean retryable) {
        transaction.executeWithoutResult(status -> {
            Map<String,Object> task = jdbc.queryForMap("SELECT *,lease_until>CURRENT_TIMESTAMP(6) AS lease_valid FROM resume_processing_task WHERE task_id=? FOR UPDATE", claim.taskId());
            if (!owns(task, claim) || !leaseValid(task)) return;
            boolean retry = retryable && claim.attempt() < claim.maxAttempts();
            String nextState = retry ? "RETRY_WAIT" : "FAILED";
            long backoff = Math.min(60_000L, retryBaseMillis * (1L << Math.min(claim.attempt()-1,10)));
            backoff += ThreadLocalRandom.current().nextLong(Math.max(1, backoff/4));
            jdbc.update("UPDATE resume_processing_task SET state=?,error_type=?,lease_owner=NULL,lease_until=NULL,next_attempt_at=TIMESTAMPADD(MICROSECOND,?,CURRENT_TIMESTAMP(6)) WHERE task_id=?",
                    nextState, errorType, backoff * 1000, claim.taskId());
            finishAttempt(claim, nextState, errorType);
        });
    }

    private void finishAttempt(Claim claim, String state, String errorType) {
        jdbc.update("UPDATE resume_task_attempt SET state=?,error_type=?,finished_at=CURRENT_TIMESTAMP(6) WHERE task_id=? AND generation=? AND finished_at IS NULL",
                state, errorType, claim.taskId(), claim.generation());
    }

    public Map<String,Object> retry(Long ownerId, String taskId) {
        Map<String,Object> preliminary = requireTask(taskId);
        authorizeTask(ownerId, preliminary);
        return transaction.execute(status -> {
            Map<String,Object> current = versions.lock(number(preliminary,"candidate_id"));
            Map<String,Object> task = jdbc.queryForMap("SELECT * FROM resume_processing_task WHERE task_id=? FOR UPDATE", taskId);
            if (number(task,"resume_version") != number(current,"requested_version"))
                throw new IllegalArgumentException("已有更新的简历版本，请查看最新任务");
            if ("FAILED".equals(task.get("state"))) {
                jdbc.update("UPDATE resume_processing_task SET state='PENDING',attempt=0,generation=generation+1,error_type=NULL,next_attempt_at=CURRENT_TIMESTAMP(6) WHERE task_id=? AND state='FAILED'", taskId);
            }
            return view(ownerId, taskId);
        });
    }

    private Map<String,Object> requireTask(String taskId) {
        List<Map<String,Object>> rows = jdbc.queryForList("SELECT * FROM resume_processing_task WHERE task_id=?", taskId);
        if (rows.isEmpty()) throw new IllegalArgumentException("简历任务不存在");
        return rows.get(0);
    }

    public Map<String,Object> view(Long ownerId, String taskId) {
        Map<String,Object> row = requireTask(taskId);
        authorizeTask(ownerId, row);
        Map<String,Object> view = summary(row);
        Map<String,Object> state = jdbc.queryForMap("SELECT * FROM resume_candidate_state WHERE candidate_id=?", row.get("candidate_id"));
        view.put("isCurrentVersion", number(row,"resume_version") == number(state,"requested_version"));
        if ("SUCCEEDED".equals(row.get("state"))) {
            String result = jdbc.queryForObject("SELECT result_json FROM resume_processing_result WHERE task_id=?", String.class, taskId);
            view.put("result", json.map(result));
        }
        List<Map<String,Object>> attempts = jdbc.queryForList("SELECT generation,attempt,state,error_type AS errorType,started_at AS startedAt,finished_at AS finishedAt,TIMESTAMPDIFF(MICROSECOND,started_at,finished_at)/1000 AS durationMs FROM resume_task_attempt WHERE task_id=? ORDER BY generation", taskId);
        view.put("attempts", attempts);
        return view;
    }

    public List<Map<String,Object>> list(Long ownerId) {
        authorize(ownerId);
        return jdbc.queryForList("SELECT * FROM resume_processing_task WHERE owner_id=? AND state<>'CREATING' ORDER BY created_at DESC LIMIT 50", ownerId)
                .stream().map(this::summary).toList();
    }

    private Map<String,Object> summary(Map<String,Object> row) {
        Map<String,Object> result = new LinkedHashMap<>();
        result.put("taskId", row.get("task_id"));
        result.put("candidateId", row.get("candidate_id"));
        result.put("resumeVersion", row.get("resume_version"));
        result.put("fileName", row.get("file_name"));
        Map<String,Object> job = json.map((String)row.get("job_json"));
        result.put("jobId", job.get("id"));
        result.put("jobTitle", job.get("jobTitle"));
        result.put("state", row.get("state"));
        result.put("attempt", row.get("attempt"));
        result.put("maxAttempts", row.get("max_attempts"));
        result.put("generation", row.get("generation"));
        result.put("nextAttemptAt", row.get("next_attempt_at"));
        result.put("errorType", row.get("error_type"));
        result.put("parseSource", row.get("parse_source"));
        result.put("createdAt", row.get("created_at"));
        result.put("updatedAt", row.get("updated_at"));
        return result;
    }

    private static long number(Map<String,Object> row, String key) { return ((Number)row.get(key)).longValue(); }
}
