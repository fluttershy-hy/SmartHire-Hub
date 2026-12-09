package com.hragent.task;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.hragent.auth.AuthenticatedUser;
import com.hragent.mapper.RecruitJobMapper;
import com.hragent.mapper.ResumeTaskMapper;
import com.hragent.service.ResumeDocumentTextExtractor;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.multipart.MultipartFile;

import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;

@Service
public class ResumeTaskService {
    private static final Logger LOG = LoggerFactory.getLogger(ResumeTaskService.class);
    private static final Set<String> TERMINAL = Set.of("SUCCEEDED", "FAILED", "CANCELLED");
    private final ResumeTaskMapper mapper;
    private final RecruitJobMapper jobMapper;
    private final ResumeDocumentTextExtractor extractor;
    private final ObjectMapper json;
    private final ResumeTaskProperties properties;
    private final TransactionTemplate transaction;

    public ResumeTaskService(ResumeTaskMapper mapper, RecruitJobMapper jobMapper,
                             ResumeDocumentTextExtractor extractor, ObjectMapper json,
                             ResumeTaskProperties properties, PlatformTransactionManager transactionManager) {
        this.mapper = mapper;
        this.jobMapper = jobMapper;
        this.extractor = extractor;
        this.json = json;
        this.properties = properties;
        this.transaction = new TransactionTemplate(transactionManager);
    }

    /** No transaction is held during document extraction. The unique index arbitrates concurrent submissions. */
    public ResumeTaskView submit(AuthenticatedUser user, String key, MultipartFile file, Long jobId,
                                 String sourceChannel, String receiver) throws Exception {
        requireRecruiter(user);
        if (key == null || !key.matches("[A-Za-z0-9._:-]{1,128}")) {
            throw new ResumeTaskException(HttpStatus.BAD_REQUEST, "请提供有效的 Idempotency-Key（1—128 位字母、数字或 ._:-）。");
        }
        if (file == null || file.isEmpty() || file.getSize() > properties.getMaxFileBytes()) {
            throw new ResumeTaskException(HttpStatus.BAD_REQUEST, "简历文件为空或超过上传大小限制。");
        }
        String filename = file.getOriginalFilename();
        if (filename == null || filename.isBlank() || filename.length() > 255) {
            throw new ResumeTaskException(HttpStatus.BAD_REQUEST, "简历文件名无效。");
        }
        sourceChannel = bounded(sourceChannel);
        receiver = bounded(receiver);
        byte[] bytes = file.getBytes();
        String hash = fingerprint(bytes, filename, jobId, sourceChannel, receiver);
        ResumeTask existing = mapper.findByKey(user.id(), key);
        if (existing != null) return duplicate(existing, hash);
        if (jobId == null || jobMapper.selectById(jobId) == null) {
            throw new ResumeTaskException(HttpStatus.BAD_REQUEST, "目标岗位不存在。");
        }
        String text;
        try { text = extractor.extract(filename, bytes); }
        catch (IllegalArgumentException invalid) {
            throw new ResumeTaskException(HttpStatus.BAD_REQUEST, "无法读取简历，请上传包含文本内容的 PDF、DOCX、TXT 或 MD 文件。");
        }
        ResumeTask task = new ResumeTask();
        task.setId(UUID.randomUUID().toString());
        task.setRequestedBy(user.id());
        task.setIdempotencyKey(key);
        task.setInputHash(hash);
        task.setJobId(jobId);
        task.setFileName(filename);
        task.setResumeText(text);
        task.setSourceChannel(sourceChannel);
        task.setReceiver(receiver);
        task.setStage("CREATE_CANDIDATE");
        task.setStatus("QUEUED");
        task.setAttemptCount(0);
        try {
            transaction.executeWithoutResult(ignored -> mapper.insert(task));
        } catch (DuplicateKeyException race) {
            ResumeTask winner = mapper.findByKey(user.id(), key);
            if (winner == null) throw race;
            return duplicate(winner, hash);
        }
        LOG.info("resumeTask taskId={} event=submitted stage={}", task.getId(), task.getStage());
        return view(mapper.selectById(task.getId()));
    }

    public ResumeTaskView get(String id, AuthenticatedUser user) {
        return view(authorize(mapper.selectById(id), user));
    }

    public ResumeTaskView cancel(String id, AuthenticatedUser user) {
        return transaction.execute(ignored -> {
            ResumeTask task = authorize(mapper.lockTask(id), user);
            if (!TERMINAL.contains(task.getStatus())) {
                task.setStatus("CANCELLED");
                task.setErrorCode(null);
                task.setErrorMessage(null);
                mapper.saveLocked(task);
                LOG.info("resumeTask taskId={} event=cancelled stage={}", id, task.getStage());
            }
            return view(mapper.selectById(id));
        });
    }

    public ResumeTaskView retry(String id, AuthenticatedUser user) {
        return transaction.execute(ignored -> {
            ResumeTask task = authorize(mapper.lockTask(id), user);
            if (!"FAILED".equals(task.getStatus())) {
                throw new ResumeTaskException(HttpStatus.CONFLICT, "只有失败的任务可以重新执行。");
            }
            task.setStatus("QUEUED");
            task.setAttemptCount(0);
            task.setNextAttemptAt(mapper.databaseNow());
            task.setErrorCode(null);
            task.setErrorMessage(null);
            mapper.saveLocked(task);
            return view(mapper.selectById(id));
        });
    }

    public List<String> readyIds() { return mapper.findReadyIds(properties.getBatchSize()); }

    public ResumeTask claim(String id) {
        String token = UUID.randomUUID().toString();
        if (mapper.claim(id, token, properties.getLeaseSeconds()) != 1) return null;
        ResumeTask task = mapper.selectById(id);
        return task != null && token.equals(task.getLeaseToken()) && "RUNNING".equals(task.getStatus()) ? task : null;
    }

    /** Fencing and business writes share a short transaction; callbacks must not perform network I/O. */
    public boolean commitStage(ResumeTask claimed, Consumer<ResumeTask> action) {
        return Boolean.TRUE.equals(transaction.execute(ignored -> {
            ResumeTask current = mapper.lockOwned(claimed.getId(), claimed.getLeaseToken());
            if (current == null) return false;
            action.accept(current);
            current.setAttemptCount(0);
            current.setNextAttemptAt(mapper.databaseNow());
            current.setErrorCode(null);
            current.setErrorMessage(null);
            mapper.saveLocked(current);
            LOG.info("resumeTask taskId={} event=stageCommitted stage={} status={}",
                    current.getId(), current.getStage(), current.getStatus());
            return true;
        }));
    }

    public void fail(ResumeTask claimed, RuntimeException failure) {
        transaction.executeWithoutResult(ignored -> {
            ResumeTask current = mapper.lockOwned(claimed.getId(), claimed.getLeaseToken());
            if (current == null) return;
            boolean retryable = isTransient(failure);
            boolean retry = retryable && current.getAttemptCount() < properties.getMaxAttempts();
            current.setStatus(retry ? "RETRY_WAIT" : "FAILED");
            boolean exhausted = current.getAttemptCount() >= properties.getMaxAttempts();
            current.setErrorCode(retry ? "TEMPORARY_FAILURE" : retryable || exhausted ? "RETRY_EXHAUSTED" : "PROCESSING_FAILED");
            current.setErrorMessage(retry ? "处理暂时失败，系统将自动重试。" : "任务处理失败，可检查输入后重试。");
            long delay = Math.min(properties.getMaxRetrySeconds(),
                    properties.getRetryBaseSeconds() * (1L << Math.min(current.getAttemptCount() - 1, 20)));
            current.setNextAttemptAt(mapper.databaseNow().plusSeconds(delay));
            mapper.saveLocked(current);
            // Exception messages and input text can contain personal data; log only the failure class.
            LOG.warn("resumeTask taskId={} event=failed stage={} attempt={} status={} failureType={}",
                    current.getId(), current.getStage(), current.getAttemptCount(), current.getStatus(),
                    failure.getClass().getSimpleName());
        });
    }

    public boolean attemptsExhausted(ResumeTask task) { return task.getAttemptCount() > properties.getMaxAttempts(); }

    public String resultJson(Map<String, Object> result) {
        try { return json.writeValueAsString(result); }
        catch (Exception ex) { throw new IllegalStateException("Cannot serialize task result", ex); }
    }

    private ResumeTaskView duplicate(ResumeTask task, String hash) {
        if (!hash.equals(task.getInputHash())) {
            throw new ResumeTaskException(HttpStatus.CONFLICT, "该 Idempotency-Key 已用于不同的上传内容。");
        }
        return view(task);
    }

    private ResumeTask authorize(ResumeTask task, AuthenticatedUser user) {
        requireRecruiter(user);
        if (task == null || (!task.getRequestedBy().equals(user.id()) && !user.hasAnyRole("admin"))) {
            throw new ResumeTaskException(HttpStatus.NOT_FOUND, "任务不存在。");
        }
        return task;
    }

    private void requireRecruiter(AuthenticatedUser user) {
        if (user == null || !user.hasAnyRole("hr", "admin")) {
            throw new ResumeTaskException(HttpStatus.FORBIDDEN, "当前账号无权执行简历处理任务。");
        }
    }

    private ResumeTaskView view(ResumeTask task) {
        Map<String, Object> result = null;
        if (task.getResultJson() != null) {
            try { result = json.readValue(task.getResultJson(), new TypeReference<>() { }); }
            catch (Exception ex) { throw new IllegalStateException("Cannot read task result", ex); }
        }
        return new ResumeTaskView(task.getId(), task.getStage(), task.getStatus(), task.getAttemptCount(),
                task.getCandidateId(), task.getErrorCode(), task.getErrorMessage(),
                task.getCreatedAt(), task.getUpdatedAt(), result);
    }

    private static boolean isTransient(Throwable failure) {
        for (Throwable cause = failure; cause != null; cause = cause.getCause()) {
            if (cause instanceof TransientDataAccessException || cause instanceof ResourceAccessException
                    || cause instanceof HttpServerErrorException
                    || cause instanceof HttpClientErrorException.TooManyRequests) return true;
        }
        return false;
    }

    private static String bounded(String value) {
        String text = value == null ? "" : value.trim();
        if (text.length() > 100) throw new ResumeTaskException(HttpStatus.BAD_REQUEST, "来源或接收人字段过长。");
        return text;
    }

    private String fingerprint(byte[] bytes, String filename, Long jobId, String source, String receiver) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        digest.update(MessageDigest.getInstance("SHA-256").digest(bytes));
        // Canonical JSON supplies unambiguous boundaries between metadata values.
        digest.update(json.writeValueAsBytes(List.of(filename, String.valueOf(jobId), source, receiver)));
        return HexFormat.of().formatHex(digest.digest());
    }
}
