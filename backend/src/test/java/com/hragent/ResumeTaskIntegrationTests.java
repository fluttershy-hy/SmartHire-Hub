package com.hragent;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.hragent.auth.AuthenticatedUser;
import com.hragent.auth.ApiAuthenticationFilter;
import com.hragent.auth.JwtTokenService;
import com.hragent.controller.ResumeTaskController;
import com.hragent.entity.SysUser;
import com.hragent.exception.GlobalExceptionHandler;
import com.hragent.dto.ResumeParseResultDTO;
import com.hragent.mapper.ResumeTaskMapper;
import com.hragent.service.*;
import com.hragent.service.impl.ResumeScoreServiceImpl;
import com.hragent.task.*;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.boot.test.mock.mockito.SpyBean;
import org.springframework.dao.CannotAcquireLockException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

/** Uses real SQL claims, row locks, rollback, and business persistence; never requires a model key. */
@SpringBootTest(properties = {
        "spring.datasource.url=jdbc:h2:mem:resume_tasks;MODE=MySQL;DATABASE_TO_LOWER=TRUE;DB_CLOSE_DELAY=-1;LOCK_TIMEOUT=10000",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.datasource.username=sa", "spring.datasource.password=",
        "spring.sql.init.mode=always", "spring.sql.init.schema-locations=classpath:resume-task-schema.sql",
        "resume.tasks.enabled=false", "resume.tasks.lease-seconds=5", "resume.tasks.max-attempts=3"
})
class ResumeTaskIntegrationTests {
    private final AuthenticatedUser hr = new AuthenticatedUser(3L, "hr", "hr");
    @Autowired ResumeTaskService tasks;
    @Autowired ResumeTaskProcessor processor;
    @Autowired ResumeTaskMapper taskMapper;
    @Autowired JdbcTemplate jdbc;
    @Autowired CandidateService candidates;
    @Autowired ResumeDocumentTextExtractor extractor;
    @Autowired ResumeProfileService profiles;
    @Autowired ResumeRecommendationService recommendations;
    @Autowired ResumeIngestionService ingestion;
    @Autowired ObjectMapper json;
    @Autowired JwtTokenService tokens;
    @SpyBean ResumeScoreServiceImpl scores;
    @MockBean ResumeAgentClient agent;

    @BeforeEach
    void resetDatabase() {
        for (String table : List.of("resume_processing_task", "resume_recommendation", "resume_score", "resume_profile", "candidate", "recruit_job")) {
            jdbc.update("DELETE FROM " + table);
        }
        jdbc.update("INSERT INTO recruit_job (id, job_title, job_description, required_skills, preferred_skills) VALUES (7, 'Java role', 'Java Spring Boot MySQL', '[\"Java\"]', '[\"Docker\"]')");
        when(agent.parseResume(any())).thenThrow(new IllegalStateException("offline"));
        when(agent.explainResume(any())).thenThrow(new IllegalStateException("offline"));
    }

    @Test
    void completesPersistedPipelineWithFallbackAndNoNetworkCallInsideTransaction() throws Exception {
        doAnswer(call -> {
            assertThat(TransactionSynchronizationManager.isActualTransactionActive()).isFalse();
            throw new IllegalStateException("offline");
        }).when(agent).parseResume(any());
        doAnswer(call -> {
            assertThat(TransactionSynchronizationManager.isActualTransactionActive()).isFalse();
            throw new IllegalStateException("offline");
        }).when(agent).explainResume(any());
        ResumeTaskView task = submit("complete");
        assertThat(count("candidate")).isZero();
        for (int i = 0; i < 4; i++) assertThat(processor.process(task.taskId())).isTrue();
        ResumeTaskView result = tasks.get(task.taskId(), hr);
        assertThat(result.status()).isEqualTo("SUCCEEDED");
        assertThat(result.stage()).isEqualTo("COMPLETE");
        assertThat(result.result()).containsKeys("candidateId", "parsedResume", "scoreResult", "recommendationResult");
        for (String table : List.of("candidate", "resume_profile", "resume_score", "resume_recommendation")) {
            assertThat(count(table)).isEqualTo(1);
        }
        assertThat(processor.process(task.taskId())).isFalse();
        assertThat(json.writeValueAsString(result)).doesNotContain("resumeText", "leaseToken", "idempotencyKey", "rawResumeText");
    }

    @Test
    void replayReturnsSameTaskAndDifferentInputConflicts() throws Exception {
        ResumeTaskView original = submit("replay");
        assertThat(submit("replay").taskId()).isEqualTo(original.taskId());
        assertThatThrownBy(() -> tasks.submit(hr, "replay", file("Changed resume"), 7L, "", ""))
                .isInstanceOf(ResumeTaskException.class)
                .satisfies(ex -> assertThat(((ResumeTaskException) ex).status().value()).isEqualTo(409));
        assertThat(count("resume_processing_task")).isEqualTo(1);
    }

    @Test
    void simultaneousSubmissionsAndWorkerClaimsHaveOneWinner() throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            CountDownLatch start = new CountDownLatch(1);
            Callable<String> submit = () -> { start.await(); return submit("concurrent").taskId(); };
            Future<String> a = pool.submit(submit);
            Future<String> b = pool.submit(submit);
            start.countDown();
            String id = a.get(10, TimeUnit.SECONDS);
            assertThat(b.get(10, TimeUnit.SECONDS)).isEqualTo(id);
            CountDownLatch claimStart = new CountDownLatch(1);
            Callable<ResumeTask> claim = () -> { claimStart.await(); return tasks.claim(id); };
            Future<ResumeTask> ca = pool.submit(claim);
            Future<ResumeTask> cb = pool.submit(claim);
            claimStart.countDown();
            assertThat(List.of(ca.get(10, TimeUnit.SECONDS) == null, cb.get(10, TimeUnit.SECONDS) == null))
                    .containsExactlyInAnyOrder(true, false);
            assertThat(count("resume_processing_task")).isEqualTo(1);
        } finally { pool.shutdownNow(); }
    }

    @Test
    void newProcessorResumesAfterCommittedStageWithoutDuplicatingCandidate() throws Exception {
        String id = submit("restart").taskId();
        processor.process(id);
        processor.process(id);
        assertThat(tasks.get(id, hr).stage()).isEqualTo("SCORE");
        ResumeTaskProcessor restarted = new ResumeTaskProcessor(tasks, candidates, extractor, profiles, scores, recommendations, ingestion);
        restarted.process(id);
        restarted.process(id);
        assertThat(tasks.get(id, hr).status()).isEqualTo("SUCCEEDED");
        assertThat(count("candidate")).isEqualTo(1);
        verify(agent, times(1)).parseResume(any());
    }

    @Test
    void expiredLeaseCannotCommitEvenAfterAnotherWorkerClaimsTask() throws Exception {
        String id = submit("fence").taskId();
        ResumeTask old = tasks.claim(id);
        jdbc.update("UPDATE resume_processing_task SET lease_until=TIMESTAMPADD(SECOND,-10,CURRENT_TIMESTAMP) WHERE id=?", id);
        ResumeTask replacement = tasks.claim(id);
        assertThat(replacement).isNotNull();
        assertThat(replacement.getLeaseToken()).isNotEqualTo(old.getLeaseToken());
        AtomicBoolean staleWrite = new AtomicBoolean();
        assertThat(tasks.commitStage(old, current -> staleWrite.set(true))).isFalse();
        assertThat(staleWrite).isFalse();
        assertThat(tasks.commitStage(replacement, current -> current.setStatus("CANCELLED"))).isTrue();
        assertThat(tasks.get(id, hr).status()).isEqualTo("CANCELLED");
    }

    @Test
    void cancellationDuringAgentCallPreventsLateBusinessWrites() throws Exception {
        String id = submit("cancel-running").taskId();
        processor.process(id);
        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        doAnswer(call -> {
            entered.countDown();
            assertThat(release.await(10, TimeUnit.SECONDS)).isTrue();
            ResumeParseResultDTO result = new ResumeParseResultDTO();
            result.setCandidateId(call.getArgument(0, com.hragent.dto.ResumeParseRequestDTO.class).getCandidateId());
            result.setCandidateName("Late result");
            return result;
        }).when(agent).parseResume(any());
        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            Future<Boolean> run = pool.submit(() -> processor.process(id));
            assertThat(entered.await(10, TimeUnit.SECONDS)).isTrue();
            assertThat(tasks.cancel(id, hr).status()).isEqualTo("CANCELLED");
            release.countDown();
            run.get(10, TimeUnit.SECONDS);
            assertThat(count("resume_profile")).isZero();
            assertThat(jdbc.queryForObject("SELECT name FROM candidate", String.class)).isNotEqualTo("Late result");
            assertThat(processor.process(id)).isFalse();
        } finally { release.countDown(); pool.shutdownNow(); }
    }

    @Test
    void transientFailureBacksOffAndRetriesOnlyFailedStage() throws Exception {
        String id = submit("retry").taskId();
        processor.process(id);
        processor.process(id);
        Long candidateId = tasks.get(id, hr).candidateId();
        doThrow(new CannotAcquireLockException("temporary")).doCallRealMethod().when(scores).calculateAndSave(candidateId);
        processor.process(id);
        assertThat(tasks.get(id, hr).status()).isEqualTo("RETRY_WAIT");
        assertThat(tasks.get(id, hr).stage()).isEqualTo("SCORE");
        assertThat(processor.process(id)).isFalse();
        jdbc.update("UPDATE resume_processing_task SET next_attempt_at=TIMESTAMPADD(SECOND,-1,CURRENT_TIMESTAMP) WHERE id=?", id);
        processor.process(id);
        processor.process(id);
        assertThat(tasks.get(id, hr).status()).isEqualTo("SUCCEEDED");
        verify(agent, times(1)).parseResume(any());
        assertThat(count("candidate")).isEqualTo(1);
    }

    @Test
    void permanentFailureNeedsExplicitRetryAndKeepsCompletedStages() throws Exception {
        String id = submit("manual").taskId();
        processor.process(id);
        processor.process(id);
        Long candidateId = tasks.get(id, hr).candidateId();
        doThrow(new IllegalArgumentException("private input must not leak")).when(scores).calculateAndSave(candidateId);
        processor.process(id);
        ResumeTaskView failed = tasks.get(id, hr);
        assertThat(failed.status()).isEqualTo("FAILED");
        assertThat(failed.errorMessage()).doesNotContain("private input");
        assertThat(processor.process(id)).isFalse();
        doCallRealMethod().when(scores).calculateAndSave(candidateId);
        assertThat(tasks.retry(id, hr).stage()).isEqualTo("SCORE");
        processor.process(id);
        processor.process(id);
        assertThat(tasks.get(id, hr).status()).isEqualTo("SUCCEEDED");
        assertThat(count("candidate")).isEqualTo(1);
        verify(agent, times(1)).parseResume(any());
    }

    @Test
    void repeatedWorkerCrashesExhaustAttemptBudget() throws Exception {
        String id = submit("budget").taskId();
        jdbc.update("UPDATE resume_processing_task SET status='RUNNING', attempt_count=3, lease_token='dead', lease_until=TIMESTAMPADD(SECOND,-10,CURRENT_TIMESTAMP) WHERE id=?", id);
        processor.process(id);
        assertThat(tasks.get(id, hr).status()).isEqualTo("FAILED");
        assertThat(count("candidate")).isZero();
    }

    @Test
    void businessWriteAndStageProgressRollBackTogether() throws Exception {
        String id = submit("rollback").taskId();
        ResumeTask claimed = tasks.claim(id);
        assertThatThrownBy(() -> tasks.commitStage(claimed, task -> {
            jdbc.update("INSERT INTO candidate(name, job_id, raw_resume_text) VALUES ('rollback',7,'Java')");
            task.setStage("PARSE");
            throw new IllegalStateException("simulated persistence failure");
        })).isInstanceOf(IllegalStateException.class);
        assertThat(count("candidate")).isZero();
        assertThat(tasks.get(id, hr).stage()).isEqualTo("CREATE_CANDIDATE");
    }

    @Test
    void taskOwnershipAndRoleAreCheckedInsideService() throws Exception {
        String id = submit("owner").taskId();
        AuthenticatedUser otherHr = new AuthenticatedUser(8L, "other", "hr");
        assertThatThrownBy(() -> tasks.get(id, otherHr)).isInstanceOf(ResumeTaskException.class)
                .satisfies(ex -> assertThat(((ResumeTaskException) ex).status().value()).isEqualTo(404));
        AuthenticatedUser employee = new AuthenticatedUser(3L, "employee", "employee");
        assertThatThrownBy(() -> tasks.get(id, employee)).isInstanceOf(ResumeTaskException.class)
                .satisfies(ex -> assertThat(((ResumeTaskException) ex).status().value()).isEqualTo(403));
        assertThat(tasks.get(id, new AuthenticatedUser(1L, "admin", "admin")).taskId()).isEqualTo(id);
        tasks.cancel(id, hr);
        assertThat(submit("owner").status()).isEqualTo("CANCELLED");
        assertThat(tasks.claim(id)).isNull();
        assertThatThrownBy(() -> tasks.retry(id, hr)).isInstanceOf(ResumeTaskException.class);
    }

    @Test
    void apiReturnsAcceptedAndUsesRealHttpErrorStatusesWithoutExposingInternalState() throws Exception {
        MockMvc mvc = MockMvcBuilders.standaloneSetup(new ResumeTaskController(tasks))
                .addFilters(new ApiAuthenticationFilter(tokens, json))
                .setControllerAdvice(new GlobalExceptionHandler()).build();
        SysUser user = new SysUser(); user.setId(hr.id()); user.setUsername(hr.username()); user.setRole(hr.role());
        String authorization = "Bearer " + tokens.issue(user);
        mvc.perform(multipart("/api/resume/tasks").file(file("Skills: Java")).param("jobId", "7"))
                .andExpect(status().isUnauthorized());
        mvc.perform(multipart("/api/resume/tasks").file(file("Skills: Java")).param("jobId", "7")
                .header("Authorization", authorization))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.code").value(400));
        mvc.perform(multipart("/api/resume/tasks").file(file("Skills: Java")).param("jobId", "7")
                .header("Authorization", authorization).header("Idempotency-Key", "http-test"))
                .andExpect(status().isAccepted()).andExpect(jsonPath("$.data.taskId").isString())
                .andExpect(jsonPath("$.data.status").value("QUEUED"))
                .andExpect(jsonPath("$.data.resumeText").doesNotExist())
                .andExpect(jsonPath("$.data.leaseToken").doesNotExist());
        mvc.perform(multipart("/api/resume/tasks").file(file("Changed contents")).param("jobId", "7")
                .header("Authorization", authorization).header("Idempotency-Key", "http-test"))
                .andExpect(status().isConflict()).andExpect(jsonPath("$.code").value(409));
    }

    @Test
    void thirdTransientFailureBecomesTerminal() throws Exception {
        String id = submit("exhausted").taskId();
        processor.process(id);
        processor.process(id);
        Long candidateId = tasks.get(id, hr).candidateId();
        jdbc.update("UPDATE resume_processing_task SET attempt_count=2 WHERE id=?", id);
        doThrow(new CannotAcquireLockException("temporary")).when(scores).calculateAndSave(candidateId);
        processor.process(id);
        assertThat(tasks.get(id, hr).status()).isEqualTo("FAILED");
        assertThat(tasks.get(id, hr).errorCode()).isEqualTo("RETRY_EXHAUSTED");
        assertThat(tasks.claim(id)).isNull();
    }

    private ResumeTaskView submit(String key) throws Exception {
        return tasks.submit(hr, key, file("姓名：张三\n技能：Java、Spring Boot、MySQL\n项目经历：招聘平台，负责 Java 接口开发。"), 7L, "", "");
    }

    private MockMultipartFile file(String text) {
        return new MockMultipartFile("file", "resume.txt", "text/plain", text.getBytes(StandardCharsets.UTF_8));
    }

    private int count(String table) { return jdbc.queryForObject("SELECT COUNT(*) FROM " + table, Integer.class); }
}
