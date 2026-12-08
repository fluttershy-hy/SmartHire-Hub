package com.hragent;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.hragent.entity.Candidate;
import com.hragent.entity.RecruitJob;
import com.hragent.entity.ResumeProfile;
import com.hragent.entity.ResumeRecommendation;
import com.hragent.entity.ResumeScore;
import com.hragent.mapper.RecruitJobMapper;
import com.hragent.service.CandidateService;
import com.hragent.service.ResumeDocumentTextExtractor;
import com.hragent.service.ResumeIngestionService;
import com.hragent.service.ResumeProfileService;
import com.hragent.service.ResumeRecommendationService;
import com.hragent.service.ResumeScoreService;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockMultipartFile;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class ResumeIngestionServiceTests {

    @Test
    void returnsThePersistedParseScoreAndRecommendationResults() throws Exception {
        CandidateService candidateService = mock(CandidateService.class);
        ResumeProfileService profileService = mock(ResumeProfileService.class);
        ResumeScoreService scoreService = mock(ResumeScoreService.class);
        ResumeRecommendationService recommendationService = mock(ResumeRecommendationService.class);
        RecruitJobMapper jobMapper = mock(RecruitJobMapper.class);

        RecruitJob job = new RecruitJob();
        job.setId(7L);
        job.setJobTitle("Java Developer");
        job.setJobDescription("Java and Spring Boot");
        when(jobMapper.selectById(7L)).thenReturn(job);

        Candidate createdCandidate = new Candidate();
        createdCandidate.setId(21L);
        createdCandidate.setName("resume");
        when(candidateService.createCandidate(any())).thenReturn(createdCandidate);

        Candidate persistedCandidate = new Candidate();
        persistedCandidate.setId(21L);
        persistedCandidate.setJobId(7L);
        persistedCandidate.setName("Parsed Candidate");
        persistedCandidate.setPhone("13800000000");
        persistedCandidate.setEmail("parsed@example.com");
        when(candidateService.getCandidateById(21L)).thenReturn(persistedCandidate);

        ResumeProfile profile = new ResumeProfile();
        profile.setId(31L);
        profile.setEducationJson("[{\"school\":\"Example University\",\"major\":\"Software Engineering\",\"degree\":\"Bachelor\"}]");
        profile.setSkillsJson("[{\"name\":\"Java\",\"type\":\"programming\",\"evidence\":\"Skills: Java\"}]");
        profile.setProjectsJson("[]");
        profile.setInternshipsJson("[]");
        profile.setCertificatesJson("[]");
        profile.setAwardsJson("[]");
        profile.setJdRelatedEvidenceJson("[\"Java\"]");
        when(profileService.parseAndSave(21L)).thenReturn(profile);

        ResumeScore score = new ResumeScore();
        score.setId(41L);
        score.setFinalScore(88.0);
        score.setSkillScore(30.0);
        score.setProjectScore(24.0);
        score.setExperienceScore(16.0);
        score.setEducationScore(12.0);
        score.setBonusScore(6.0);
        score.setDeductionScore(0.0);
        score.setScreeningStatus("RECOMMENDED");
        when(scoreService.calculateAndSave(21L)).thenReturn(score);

        ResumeRecommendation recommendation = new ResumeRecommendation();
        recommendation.setId(51L);
        recommendation.setRecommendationReason("Relevant Java evidence supports an interview.");
        recommendation.setRiskNotesJson("[\"Confirm project ownership.\"]");
        recommendation.setInterviewSuggestionsJson("[\"Discuss Java concurrency.\"]");
        when(recommendationService.generateAndSave(21L)).thenReturn(recommendation);

        ResumeIngestionService service = new ResumeIngestionService(
                new ResumeDocumentTextExtractor(), candidateService, profileService, scoreService,
                recommendationService, jobMapper, new ObjectMapper());
        MockMultipartFile file = new MockMultipartFile("file", "resume.txt", "text/plain",
                "Name: Parsed Candidate\nSkills: Java".getBytes(StandardCharsets.UTF_8));

        Map<String, Object> result = service.ingest(file, "Java Developer", 7L, "campus", "HR");

        assertThat(result).containsKeys("parsedResume", "scoreResult", "recommendationResult");
        Map<?, ?> parsedResume = (Map<?, ?>) result.get("parsedResume");
        Map<?, ?> scoreResult = (Map<?, ?>) result.get("scoreResult");
        Map<?, ?> recommendationResult = (Map<?, ?>) result.get("recommendationResult");
        assertThat(parsedResume.get("candidateName")).isEqualTo("Parsed Candidate");
        assertThat(parsedResume.get("skills")).isEqualTo(List.of(Map.of(
                "name", "Java", "type", "programming", "evidence", "Skills: Java")));
        assertThat(scoreResult.get("finalScore")).isEqualTo(88.0);
        assertThat(recommendationResult.get("riskNotes")).isEqualTo(List.of("Confirm project ownership."));

        Map<String, Object> reprocessed = service.reprocess(21L);
        assertThat(reprocessed.get("candidateId")).isEqualTo(21L);
        assertThat(reprocessed).containsKeys("parsedResume", "scoreResult", "recommendationResult");
    }
}
