package com.hragent.cache;

import com.hragent.dto.*;
import com.hragent.entity.*;
import com.hragent.mapper.*;
import com.hragent.resume.tasks.*;
import com.hragent.service.*;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(properties={"resume.tasks.worker-enabled=false","recruitment.cache.enabled=true","recruitment.cache.namespace=cache-mysql-tests"})
@EnabledIfEnvironmentVariable(named="RUN_CACHE_MYSQL_TESTS",matches="true")
class RecruitmentCacheMysqlIntegrationTests {
    @Autowired RecruitmentReadCache cache;
    @Autowired RecruitService jobs;
    @Autowired CandidateService candidates;
    @Autowired ResumeScoreService scoring;
    @Autowired ResumeTaskStore tasks;
    @Autowired ResumeProfileMapper profiles;
    @Autowired JdbcTemplate jdbc;
    @Autowired PlatformTransactionManager manager;
    Long jobId;

    @BeforeEach void setup() {
        var dto=new RecruitCreateDTO();dto.setJobTitle("cache-it-"+UUID.randomUUID());dto.setJobDescription("Java MySQL");
        dto.setRequiredSkills("[\"Java\"]");dto.setPreferredSkills("[]");jobId=jobs.createRecruitJob(dto).getId();
    }
    @AfterEach void cleanup() {
        for(Long id:jdbc.queryForList("SELECT id FROM candidate WHERE job_id=?",Long.class,jobId)) {
            jdbc.update("DELETE a FROM resume_task_attempt a JOIN resume_processing_task t ON t.task_id=a.task_id WHERE t.candidate_id=?",id);
            for(String table:List.of("resume_processing_result","resume_processing_task","resume_candidate_state")) jdbc.update("DELETE FROM "+table+" WHERE candidate_id=?",id);
            jdbc.update("DELETE FROM candidate WHERE id=?",id);
        }
        jdbc.update("DELETE FROM recruit_job WHERE id=?",jobId);
        cache.invalidateAfterCommit(RecruitmentReadCache.Region.JOBS,RecruitmentReadCache.Region.DASHBOARD);
    }
    CandidateCreateDTO candidateDto() {
        var dto=new CandidateCreateDTO();dto.setJobId(jobId);dto.setName("集成测试");dto.setRawResumeText("技能：Java MySQL");return dto;
    }
    long invalidations() { return ((Number)((Map<?,?>)cache.metrics().get("dashboard")).get("invalidations")).longValue(); }

    @Test void aggregateMatchesIndependentQueriesIncludingEmptyGroupsAndThresholds() {
        var before=cache.dashboard();
        List<Double> values=List.of(0.0,59.99,60.0,79.99,80.0,100.0);
        for(double value:values) {
            long id=candidates.createCandidate(candidateDto()).getId();
            jdbc.update("INSERT INTO resume_score(candidate_id,job_id,final_score,screening_status) VALUES(?,?,?,'PENDING_REVIEW')",id,jobId,value);
        }
        cache.invalidateAfterCommit(RecruitmentReadCache.Region.DASHBOARD);var result=cache.dashboard();
        assertEquals(before.getCandidateCount()+6,result.getCandidateCount());
        assertEquals(before.getScoreDistribution().get("high")+2,result.getScoreDistribution().get("high"));
        assertEquals(before.getScoreDistribution().get("middle")+2,result.getScoreDistribution().get("middle"));
        assertEquals(before.getScoreDistribution().get("low")+2,result.getScoreDistribution().get("low"));
        assertEquals(jdbc.queryForObject("SELECT COUNT(*) FROM recruit_job",Long.class),result.getJobCount());
        var scores=jdbc.queryForList("SELECT final_score FROM resume_score",Double.class);
        double expected=scores.isEmpty()?0:Math.round(scores.stream().mapToDouble(Double::doubleValue).sum()/scores.size()*10.0)/10.0;
        assertEquals(expected,result.getAverageScore());
    }

    @Test void committedJobUpdatesInvalidateListAndDashboard() {
        var before=cache.dashboard();var listed=jobs.listRecruitJobs();
        assertTrue(listed.stream().anyMatch(job->job.getId().equals(jobId)));
        var dto=new RecruitCreateDTO();dto.setJobTitle("updated-"+UUID.randomUUID());dto.setJobDescription("changed JD");
        jobs.updateRecruitJob(jobId,dto);
        assertEquals(dto.getJobTitle(),jobs.listRecruitJobs().stream().filter(job->job.getId().equals(jobId)).findFirst().orElseThrow().getJobTitle());
        assertEquals(before.getJobCount(),cache.dashboard().getJobCount());
    }

    @Test void rolledBackCandidateWriteDoesNotInvalidateOrLeakIntoCachedResult() {
        var before=cache.dashboard();long invalidated=invalidations();
        assertThrows(IllegalStateException.class,()->new TransactionTemplate(manager).execute(status->{
            candidates.createCandidate(candidateDto());assertEquals(before.getCandidateCount(),cache.dashboard().getCandidateCount());
            throw new IllegalStateException("rollback test");
        }));
        assertEquals(invalidated,invalidations());assertEquals(before.getCandidateCount(),cache.dashboard().getCandidateCount());
        assertEquals(0L,jdbc.queryForObject("SELECT COUNT(*) FROM candidate WHERE job_id=?",Long.class,jobId));
    }

    @Test void committedLegacyScoreInvalidatesStatistics() {
        Long id=candidates.createCandidate(candidateDto()).getId();var before=cache.dashboard();
        var profile=new ResumeProfile();profile.setCandidateId(id);profile.setSkillsJson("[{\"name\":\"Java\",\"evidence\":\"Java\"}]");profiles.insert(profile);
        scoring.calculateAndSave(id);
        var after=cache.dashboard();
        assertEquals(before.getPendingReviewCount()+before.getRecommendedCount()+before.getNotRecommendedCount()+1,
                after.getPendingReviewCount()+after.getRecommendedCount()+after.getNotRecommendedCount());
    }

    @Test void asyncEnqueueAndPublicationBothInvalidateStatisticsAfterCommit() {
        var before=cache.dashboard();var task=tasks.submit(3L,null,jobId,"技能：Java","a.txt","test","HR",UUID.randomUUID().toString(),"hash");
        assertEquals(before.getCandidateCount()+1,cache.dashboard().getCandidateCount());var claim=tasks.claim("cache-it");
        var profile=new ResumeProfile();profile.setCandidateId(claim.candidateId());profile.setSkillsJson("[]");
        var score=new ResumeScore();score.setCandidateId(claim.candidateId());score.setJobId(jobId);score.setFinalScore(80.0);score.setScreeningStatus("RECOMMENDED");
        var recommendation=new ResumeRecommendation();recommendation.setCandidateId(claim.candidateId());recommendation.setJobId(jobId);recommendation.setRecommendationReason("技能证据待核实");
        assertTrue(tasks.publish(claim,new PreparedResume(claim.candidate(),profile,score,recommendation,"REMOTE")));
        assertEquals(before.getRecommendedCount()+1,cache.dashboard().getRecommendedCount());
        assertEquals("SUCCEEDED",tasks.view(3L,task.get("taskId").toString()).get("state"));
    }
}
