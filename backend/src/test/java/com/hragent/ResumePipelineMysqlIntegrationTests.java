package com.hragent;

import com.hragent.dto.AgentChatDTO;
import com.hragent.entity.RecruitJob;
import com.hragent.mapper.CandidateMapper;
import com.hragent.mapper.RecruitJobMapper;
import com.hragent.mapper.ResumeProfileMapper;
import com.hragent.mapper.ResumeRecommendationMapper;
import com.hragent.mapper.ResumeScoreMapper;
import com.hragent.service.AgentService;
import com.hragent.service.ResumeIngestionService;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.transaction.annotation.Transactional;

import java.nio.charset.StandardCharsets;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Real MySQL smoke test for the complete resume workflow. It is opt-in so a
 * normal `mvn test` never writes to a developer's local database.
 *
 * Run with RUN_MYSQL_INTEGRATION_TESTS=true and the normal SPRING_DATASOURCE_*
 * variables. The test transaction is rolled back automatically.
 */
@SpringBootTest(properties="resume.tasks.worker-enabled=false")
@Transactional
@EnabledIfEnvironmentVariable(named = "RUN_MYSQL_INTEGRATION_TESTS", matches = "true")
class ResumePipelineMysqlIntegrationTests {

    @Autowired private ResumeIngestionService ingestionService;
    @Autowired private AgentService agentService;
    @Autowired private RecruitJobMapper jobMapper;
    @Autowired private CandidateMapper candidateMapper;
    @Autowired private ResumeProfileMapper profileMapper;
    @Autowired private ResumeScoreMapper scoreMapper;
    @Autowired private ResumeRecommendationMapper recommendationMapper;

    @Test
    void uploadParseScoreRecommendAndAgentQueryUseMysql() throws Exception {
        RecruitJob job = new RecruitJob();
        job.setJobTitle("integration-test-java-role");
        job.setJobDescription("Java Spring Boot and MySQL backend development");
        job.setRequiredSkills("[\"Java\", \"Spring Boot\", \"MySQL\"]");
        job.setPreferredSkills("[\"Docker\"]");
        jobMapper.insert(job);

        MockMultipartFile file = new MockMultipartFile("file", "resume.txt", "text/plain",
                "姓名：集成测试候选人\n技能：Java、Spring Boot、MySQL、Docker\n项目经历：开发招聘管理系统\n".getBytes(StandardCharsets.UTF_8));
        Map<String, Object> result = ingestionService.ingest(file, job.getJobTitle(), job.getId(), "test", "tester");

        Long candidateId = ((Number) result.get("candidateId")).longValue();
        assertNotNull(candidateMapper.selectById(candidateId));
        assertNotNull(profileMapper.selectOne(new com.baomidou.mybatisplus.core.conditions.query.QueryWrapper<com.hragent.entity.ResumeProfile>()
                .eq("candidate_id", candidateId)));
        assertNotNull(scoreMapper.selectOne(new com.baomidou.mybatisplus.core.conditions.query.QueryWrapper<com.hragent.entity.ResumeScore>()
                .eq("candidate_id", candidateId)));
        assertNotNull(recommendationMapper.selectOne(new com.baomidou.mybatisplus.core.conditions.query.QueryWrapper<com.hragent.entity.ResumeRecommendation>()
                .eq("candidate_id", candidateId)));

        AgentChatDTO agentRequest = new AgentChatDTO();
        agentRequest.setUserId(3L);
        agentRequest.setUserRole("hr");
        agentRequest.setMessage("report");
        Map<String, Object> agentResult = agentService.chat(agentRequest);
        assertEquals("SUCCESS", agentResult.get("status"));
        assertTrue(agentResult.containsKey("payload"));
    }
}
