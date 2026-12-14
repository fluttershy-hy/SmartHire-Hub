package com.hragent;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.hragent.dto.ResumeExplainResultDTO;
import com.hragent.dto.ResumeParseRequestDTO;
import com.hragent.dto.ResumeParseResultDTO;
import com.hragent.entity.Candidate;
import com.hragent.entity.RecruitJob;
import com.hragent.entity.ResumeProfile;
import com.hragent.entity.ResumeRecommendation;
import com.hragent.entity.ResumeScore;
import com.hragent.mapper.CandidateMapper;
import com.hragent.mapper.RecruitJobMapper;
import com.hragent.mapper.ResumeProfileMapper;
import com.hragent.mapper.ResumeRecommendationMapper;
import com.hragent.mapper.ResumeScoreMapper;
import com.hragent.service.ResumeAgentClient;
import com.hragent.service.LocalResumeParser;
import com.hragent.service.ResumeScoreService;
import com.hragent.service.impl.ResumeProfileServiceImpl;
import com.hragent.service.impl.ResumeRecommendationServiceImpl;
import org.junit.jupiter.api.Test;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.web.client.RestTemplate;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class ResumeAgentServiceIntegrationTests {

    @Test
    void parseResumeReportsAgentUnavailableWithoutLeakingTransportDetails() {
        RestTemplate restTemplate = mock(RestTemplate.class);
        ResumeAgentClient client = new ResumeAgentClient(restTemplate);
        ReflectionTestUtils.setField(client, "parseUrl", "http://agent.test/agent/resume/parse");
        when(restTemplate.postForObject(any(String.class), any(ResumeParseRequestDTO.class), eq(ResumeParseResultDTO.class)))
                .thenThrow(new RuntimeException("connection timed out"));

        assertThatThrownBy(() -> client.parseResume(new ResumeParseRequestDTO()))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("Agent 服务暂不可用，请稍后重试");
    }

    @Test
    void profileParsingUsesTheConfiguredResumeAgent() {
        CandidateMapper candidateMapper = mock(CandidateMapper.class);
        RecruitJobMapper jobMapper = mock(RecruitJobMapper.class);
        ResumeProfileMapper profileMapper = mock(ResumeProfileMapper.class);
        ResumeAgentClient agentClient = mock(ResumeAgentClient.class);

        Candidate candidate = candidate(101L, 201L);
        RecruitJob job = job(201L);
        ResumeParseResultDTO agentResult = new ResumeParseResultDTO();
        agentResult.setCandidateId(101L);
        agentResult.setCandidateName("Parsed Candidate");
        ResumeParseResultDTO.Contact contact = new ResumeParseResultDTO.Contact();
        contact.setPhone("13800000000");
        contact.setEmail("parsed@example.com");
        agentResult.setContact(contact);
        agentResult.setSkills(List.of());
        agentResult.setEducation(List.of());
        agentResult.setProjects(List.of());
        agentResult.setInternships(List.of());
        agentResult.setCertificates(List.of());
        agentResult.setAwards(List.of());
        agentResult.setJdRelatedEvidence(List.of());

        when(candidateMapper.selectById(101L)).thenReturn(candidate);
        when(jobMapper.selectById(201L)).thenReturn(job);
        when(profileMapper.selectOne(any())).thenReturn(null);
        when(agentClient.parseResume(any())).thenReturn(agentResult);

        ResumeProfileServiceImpl service = new ResumeProfileServiceImpl(
                candidateMapper, jobMapper, profileMapper, agentClient, new LocalResumeParser(), new ObjectMapper(), mock(com.hragent.resume.tasks.ResumeVersionGuard.class));
        ResumeProfile profile = service.parseAndSave(101L);

        verify(agentClient).parseResume(argThat(request -> request.getCandidateId().equals(101L)
                && request.getJobId().equals(201L)
                && request.getResumeText().equals(candidate.getRawResumeText())));
        verify(profileMapper).insert(profile);
        verify(candidateMapper).updateById(org.mockito.ArgumentMatchers.<Candidate>argThat(updated -> "Parsed Candidate".equals(updated.getName())
                && "13800000000".equals(updated.getPhone())
                && "parsed@example.com".equals(updated.getEmail())));
        assertThat(profile.getSkillsJson()).isEqualTo("[]");
    }

    @Test
    void profileParsingFallsBackToTheLocalParserWhenTheAgentIsUnavailable() {
        CandidateMapper candidateMapper = mock(CandidateMapper.class);
        RecruitJobMapper jobMapper = mock(RecruitJobMapper.class);
        ResumeProfileMapper profileMapper = mock(ResumeProfileMapper.class);
        ResumeAgentClient agentClient = mock(ResumeAgentClient.class);
        Candidate candidate = candidate(101L, 201L);
        RecruitJob job = job(201L);

        when(candidateMapper.selectById(101L)).thenReturn(candidate);
        when(jobMapper.selectById(201L)).thenReturn(job);
        when(profileMapper.selectOne(any())).thenReturn(null);
        when(agentClient.parseResume(any())).thenThrow(new RuntimeException("Agent unavailable"));

        ResumeProfileServiceImpl service = new ResumeProfileServiceImpl(
                candidateMapper, jobMapper, profileMapper, agentClient, new LocalResumeParser(), new ObjectMapper(), mock(com.hragent.resume.tasks.ResumeVersionGuard.class));
        ResumeProfile profile = service.parseAndSave(101L);

        verify(profileMapper).insert(profile);
        assertThat(profile.getSkillsJson()).contains("Java", "Spring Boot", "MySQL");
    }

    @Test
    void recommendationUsesAgentExplanationAfterBackendScoreExists() {
        CandidateMapper candidateMapper = mock(CandidateMapper.class);
        RecruitJobMapper jobMapper = mock(RecruitJobMapper.class);
        ResumeProfileMapper profileMapper = mock(ResumeProfileMapper.class);
        ResumeScoreMapper scoreMapper = mock(ResumeScoreMapper.class);
        ResumeRecommendationMapper recommendationMapper = mock(ResumeRecommendationMapper.class);
        ResumeScoreService scoreService = mock(ResumeScoreService.class);
        ResumeAgentClient agentClient = mock(ResumeAgentClient.class);

        Candidate candidate = candidate(101L, 201L);
        RecruitJob job = job(201L);
        ResumeProfile profile = new ResumeProfile();
        profile.setCandidateId(101L);
        profile.setEducationJson("[]");
        profile.setSkillsJson("[]");
        profile.setProjectsJson("[]");
        profile.setInternshipsJson("[]");
        profile.setCertificatesJson("[]");
        profile.setAwardsJson("[]");
        ResumeScore score = new ResumeScore();
        score.setCandidateId(101L);
        score.setFinalScore(82.0);
        score.setScreeningStatus("RECOMMENDED");

        ResumeExplainResultDTO agentResult = new ResumeExplainResultDTO();
        agentResult.setCandidateId(101L);
        agentResult.setRecommendationReason("Agent-generated job-related explanation.");
        agentResult.setRiskNotes(List.of("Confirm project ownership."));
        agentResult.setInterviewSuggestions(List.of("Discuss a relevant project."));

        when(candidateMapper.selectById(101L)).thenReturn(candidate);
        when(jobMapper.selectById(201L)).thenReturn(job);
        when(profileMapper.selectOne(any())).thenReturn(profile);
        when(scoreMapper.selectOne(any())).thenReturn(score);
        when(recommendationMapper.selectOne(any())).thenReturn(null);
        when(agentClient.explainResume(any())).thenReturn(agentResult);

        ResumeRecommendationServiceImpl service = new ResumeRecommendationServiceImpl(
                candidateMapper, jobMapper, profileMapper, scoreMapper, recommendationMapper,
                scoreService, agentClient, new ObjectMapper(), mock(com.hragent.resume.tasks.ResumeVersionGuard.class));
        ResumeRecommendation recommendation = service.generateAndSave(101L);

        verify(agentClient).explainResume(argThat(request -> request.getCandidateId().equals(101L)
                && request.getScoreResult().getFinalScore().equals(82.0)
                && request.getScoreResult().getScreeningStatus().equals("RECOMMENDED")));
        verify(recommendationMapper).insert(recommendation);
        assertThat(recommendation.getRecommendationReason()).isEqualTo(agentResult.getRecommendationReason());
    }

    private Candidate candidate(Long candidateId, Long jobId) {
        Candidate candidate = new Candidate();
        candidate.setId(candidateId);
        candidate.setJobId(jobId);
        candidate.setName("Test Candidate");
        candidate.setRawResumeText("Name: Test Candidate\nSkills: Java, Spring Boot, MySQL");
        return candidate;
    }

    private RecruitJob job(Long jobId) {
        RecruitJob job = new RecruitJob();
        job.setId(jobId);
        job.setJobTitle("Java Developer");
        job.setJobDescription("Java, Spring Boot and MySQL experience.");
        return job;
    }
}
