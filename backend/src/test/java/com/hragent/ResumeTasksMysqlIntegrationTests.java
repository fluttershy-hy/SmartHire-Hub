package com.hragent;

import com.hragent.entity.RecruitJob;
import com.hragent.mapper.CandidateMapper;
import com.hragent.mapper.RecruitJobMapper;
import com.hragent.resume.tasks.*;
import com.hragent.service.LocalResumeParser;
import com.hragent.service.ResumeAgentClient;
import com.hragent.service.ResumeScoreService;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.jdbc.core.JdbcTemplate;
import java.util.*;
import java.util.concurrent.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

/** Real committed transactions; run only against a disposable MySQL database. */
@SpringBootTest(properties={"resume.tasks.worker-enabled=false", "resume.tasks.lease-seconds=30", "resume.tasks.retry-base-ms=1"})
@EnabledIfEnvironmentVariable(named="RUN_MYSQL_INTEGRATION_TESTS", matches="true")
class ResumeTasksMysqlIntegrationTests {
    @Autowired ResumeTaskStore store;
    @Autowired ResumeComputation computation;
    @Autowired JdbcTemplate jdbc;
    @Autowired RecruitJobMapper jobs;
    @Autowired CandidateMapper candidates;
    @Autowired ResumeScoreService scores;
    @MockBean ResumeAgentClient agent;
    Long jobId;

    @BeforeEach void setup() {
        RecruitJob job = new RecruitJob();
        job.setJobTitle("async-test-" + UUID.randomUUID());
        job.setJobDescription("Java Spring Boot MySQL");
        job.setRequiredSkills("[\"Java\",\"MySQL\"]"); job.setPreferredSkills("[]");
        jobs.insert(job); jobId=job.getId();
        when(agent.parseResume(any())).thenAnswer(call -> new LocalResumeParser().parse(call.getArgument(0)));
        when(agent.explainResume(any())).thenReturn(null);
    }

    @AfterEach void cleanup() {
        for (Long id : jdbc.queryForList("SELECT id FROM candidate WHERE job_id=?", Long.class, jobId)) {
            jdbc.update("DELETE a FROM resume_task_attempt a JOIN resume_processing_task t ON t.task_id=a.task_id WHERE t.candidate_id=?", id);
            for (String table : List.of("resume_processing_result","resume_processing_task","resume_candidate_state","resume_recommendation","resume_score","resume_profile"))
                jdbc.update("DELETE FROM " + table + " WHERE candidate_id=?", id);
            jdbc.update("DELETE FROM candidate WHERE id=?", id);
        }
        jobs.deleteById(jobId);
    }

    Map<String,Object> submit(Long candidate, String key, String text) {
        return store.submit(3L,candidate,jobId,text,"resume.txt","test","HR",key,text);
    }
    Map<String,Object> submit() { return submit(null, UUID.randomUUID().toString(), "姓名：测试甲\n技能：Java、MySQL"); }
    String id(Map<String,Object> task) { return (String)task.get("taskId"); }
    long candidate(Map<String,Object> task) { return ((Number)task.get("candidateId")).longValue(); }
    PreparedResume prepare(ResumeTaskStore.Claim claim) {
        return computation.compute(claim.candidate(),claim.job(),claim.attempt(),claim.maxAttempts());
    }
    void expire(String task) { jdbc.update("UPDATE resume_processing_task SET lease_until=TIMESTAMPADD(SECOND,-1,CURRENT_TIMESTAMP(6)) WHERE task_id=?",task); }
    void ready(String task) { jdbc.update("UPDATE resume_processing_task SET next_attempt_at=CURRENT_TIMESTAMP(6) WHERE task_id=?", task); }
    int resultCount(String task) { return jdbc.queryForObject("SELECT COUNT(*) FROM resume_processing_result WHERE task_id=?", Integer.class,task); }

    @Test void submissionReplayReturnsSameCandidateAndRejectsChangedArguments() {
        var first=submit(null,"same-key","技能：Java");
        var replay=submit(null,"same-key","技能：Java");
        assertEquals(id(first),id(replay)); assertEquals(candidate(first),candidate(replay));
        assertThrows(IllegalArgumentException.class,()->submit(null,"same-key","技能：Python"));
        assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM candidate WHERE job_id=?",Integer.class,jobId));
    }

    @Test void concurrentClaimAndDuplicatePublicationHaveOneWinner() throws Exception {
        var task=submit(); ExecutorService pool=Executors.newFixedThreadPool(2);
        try {
            CountDownLatch start=new CountDownLatch(1);
            var a=pool.submit(()->{start.await();return store.claim("worker-a");});
            var b=pool.submit(()->{start.await();return store.claim("worker-b");});
            start.countDown(); var ca=a.get(10,TimeUnit.SECONDS); var cb=b.get(10,TimeUnit.SECONDS);
            assertTrue((ca==null) != (cb==null)); var claim=ca==null?cb:ca;
            var prepared=prepare(claim);
            var pa=pool.submit(()->store.publish(claim,prepared));
            var pb=pool.submit(()->store.publish(claim,prepared));
            assertTrue(pa.get(10,TimeUnit.SECONDS) != pb.get(10,TimeUnit.SECONDS));
            assertEquals(1,resultCount(id(task)));
        } finally { pool.shutdownNow(); }
    }

    @Test void concurrentSubmissionReplaysSerializeWithoutCreatingDuplicateCandidates() throws Exception {
        ExecutorService pool=Executors.newFixedThreadPool(8);
        try {
            CountDownLatch start=new CountDownLatch(1);
            List<Future<Map<String,Object>>> results=new ArrayList<>();
            for(int n=0;n<8;n++) results.add(pool.submit(()->{start.await();return submit(null,"concurrent-key","技能：Java");}));
            start.countDown(); Set<String> ids=new HashSet<>();
            for(var future:results) ids.add(id(future.get(15,TimeUnit.SECONDS)));
            assertEquals(1,ids.size());
            assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM candidate WHERE job_id=?",Integer.class,jobId));
        } finally { pool.shutdownNow(); }
    }

    @Test void expiredWorkerCannotRenewOrPublishAfterAnotherWorkerReclaims() {
        var task=submit(); var old=store.claim("old"); var prepared=prepare(old);
        expire(id(task)); assertFalse(store.heartbeat(old));
        var current=store.claim("new"); assertEquals(old.generation()+1,current.generation());
        assertFalse(store.publish(old,prepared)); assertTrue(store.publish(current,prepare(current)));
        assertFalse(store.publish(old,prepared)); assertEquals(1,resultCount(id(task)));
        assertEquals("LEASE_EXPIRED",jdbc.queryForObject("SELECT state FROM resume_task_attempt WHERE task_id=? AND generation=?",String.class,id(task),old.generation()));
    }

    @Test void newerInputSupersedesRunningTaskWithoutOverwritingNewResult() {
        var first=submit(); var old=store.claim("old"); var oldResult=prepare(old);
        var second=submit(candidate(first),"replacement","姓名：测试乙\n技能：Python");
        assertEquals("SUPERSEDED",store.view(3L,id(first)).get("state"));
        assertFalse(store.publish(old,oldResult));
        var newest=store.claim("new"); assertTrue(store.publish(newest,prepare(newest)));
        assertEquals("测试乙",candidates.selectById(candidate(first)).getName());
        assertEquals(0,resultCount(id(first))); assertEquals(1,resultCount(id(second)));
    }

    @Test void completedResultsRemainImmutableAndLegacyWriterWaitsForNewVersion() {
        var first=submit(); var claim=store.claim("a"); assertTrue(store.publish(claim,prepare(claim)));
        String saved=jdbc.queryForObject("SELECT result_json FROM resume_processing_result WHERE task_id=?",String.class,id(first));
        submit(candidate(first),"next","姓名：测试乙\n技能：Python");
        assertThrows(IllegalStateException.class,()->scores.calculateAndSave(candidate(first)));
        assertEquals(saved,jdbc.queryForObject("SELECT result_json FROM resume_processing_result WHERE task_id=?",String.class,id(first)));
        assertEquals(false,store.view(3L,id(first)).get("isCurrentVersion"));
        assertThrows(IllegalArgumentException.class,()->store.retry(3L,id(first)));
    }

    @Test void transientFailuresHaveBoundedRetriesAndExplicitRetryIsIdempotent() {
        var task=submit();
        for(int n=1;n<=3;n++) {
            var claim=store.claim("retry"); assertEquals(n,claim.attempt()); store.fail(claim,"HTTP_503",true);
            assertEquals(n<3?"RETRY_WAIT":"FAILED",store.view(3L,id(task)).get("state")); ready(id(task));
        }
        assertNull(store.claim("exhausted"));
        var retry=store.retry(3L,id(task)); var replay=store.retry(3L,id(task));
        assertEquals(retry.get("generation"),replay.get("generation"));
        var claim=store.claim("manual"); assertEquals(1,claim.attempt());
        assertTrue(store.publish(claim,prepare(claim))); assertEquals(1,resultCount(id(task)));
    }

    @Test void lastAttemptLeaseExpiryIsTerminal() {
        var task=submit(); jdbc.update("UPDATE resume_processing_task SET max_attempts=1 WHERE task_id=?",id(task));
        store.claim("crash"); expire(id(task)); assertNull(store.claim("reaper"));
        assertEquals("FAILED",store.view(3L,id(task)).get("state"));
        assertEquals("LEASE_EXPIRED_MAX_ATTEMPTS",store.view(3L,id(task)).get("errorType"));
    }

    @Test void permanentFailureIsNotAutomaticallyRetried() {
        var task=submit(); store.fail(store.claim("invalid"),"INVALID_RESPONSE",false);
        ready(id(task)); assertNull(store.claim("next"));
        assertEquals("FAILED",store.view(3L,id(task)).get("state"));
    }

    @Test void publicationRollsBackEveryBusinessTableWhenOneWriteFails() {
        var task=submit(); var claim=store.claim("atomic"); var prepared=prepare(claim);
        String before=candidates.selectById(candidate(task)).getName();
        prepared.candidate().setName("不应保存"); prepared.profile().setSkillsJson("not-json");
        assertThrows(RuntimeException.class,()->store.publish(claim,prepared));
        assertEquals(before,candidates.selectById(candidate(task)).getName());
        assertEquals(0,resultCount(id(task))); assertEquals("RUNNING",store.view(3L,id(task)).get("state"));
        assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM resume_profile WHERE candidate_id=?",Integer.class,candidate(task)));
    }

    @Test void rolesAndTaskOwnershipAreCheckedFromDatabase() {
        var task=store.submit(1L,null,jobId,"技能：Java","a.txt","","","admin-key","hash");
        assertThrows(SecurityException.class,()->store.view(3L,id(task)));
        assertThrows(SecurityException.class,()->store.retry(3L,id(task)));
        assertThrows(SecurityException.class,()->store.view(4L,id(task)));
        assertThrows(SecurityException.class,()->store.list(4L));
        assertNotNull(store.view(1L,id(task)));
    }

    @Test void reprocessingUsesNewestUnpublishedSnapshot() {
        var first=submit(); submit(candidate(first),"replacement","姓名：测试乙\n技能：Python");
        var next=store.reprocess(3L,candidate(first),"reprocess"); var claim=store.claim("latest");
        assertEquals(3L,((Number)next.get("resumeVersion")).longValue());
        assertTrue(claim.candidate().getRawResumeText().contains("Python"));
        assertTrue(store.publish(claim,prepare(claim)));
        assertEquals(id(next),claim.taskId());
    }
}
