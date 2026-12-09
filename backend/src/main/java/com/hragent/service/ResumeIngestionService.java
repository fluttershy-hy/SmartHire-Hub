package com.hragent.service;

import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.hragent.dto.CandidateCreateDTO;
import com.hragent.entity.Candidate;
import com.hragent.entity.RecruitJob;
import com.hragent.entity.ResumeProfile;
import com.hragent.entity.ResumeRecommendation;
import com.hragent.entity.ResumeScore;
import com.hragent.mapper.RecruitJobMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.multipart.MultipartFile;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@Service
public class ResumeIngestionService {
    private final ResumeDocumentTextExtractor textExtractor;
    private final CandidateService candidateService;
    private final ResumeProfileService profileService;
    private final ResumeScoreService scoreService;
    private final ResumeRecommendationService recommendationService;
    private final RecruitJobMapper jobMapper;
    private final ObjectMapper objectMapper;

    public ResumeIngestionService(ResumeDocumentTextExtractor textExtractor, CandidateService candidateService,
                                  ResumeProfileService profileService, ResumeScoreService scoreService,
                                  ResumeRecommendationService recommendationService, RecruitJobMapper jobMapper,
                                  ObjectMapper objectMapper) {
        this.textExtractor = textExtractor;
        this.candidateService = candidateService;
        this.profileService = profileService;
        this.scoreService = scoreService;
        this.recommendationService = recommendationService;
        this.jobMapper = jobMapper;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public Map<String, Object> ingest(MultipartFile file, String targetPosition, Long jobId, String sourceChannel, String receiver) throws Exception {
        RecruitJob job = jobId == null
                ? jobMapper.selectOne(new QueryWrapper<RecruitJob>().eq("job_title", targetPosition).last("LIMIT 1"))
                : jobMapper.selectById(jobId);
        if (job == null) throw new IllegalArgumentException("Target position was not found: " + targetPosition);
        String text = textExtractor.extract(file.getOriginalFilename(), file.getBytes());
        CandidateCreateDTO dto = new CandidateCreateDTO();
        dto.setJobId(job.getId());
        dto.setName(textExtractor.guessCandidateName(text, file.getOriginalFilename()));
        dto.setResumeFileUrl(file.getOriginalFilename());
        dto.setRawResumeText(text);
        Candidate candidate = candidateService.createCandidate(dto);
        ResumeProfile profile = profileService.parseAndSave(candidate.getId());
        candidate = candidateService.getCandidateById(candidate.getId());
        ResumeScore score = scoreService.calculateAndSave(candidate.getId());
        ResumeRecommendation recommendation = recommendationService.generateAndSave(candidate.getId());

        return buildProcessingResult(candidate, job, file.getOriginalFilename(), sourceChannel, receiver,
                profile, score, recommendation);
    }

    /** Rebuilds the structured profile, score and recommendation without creating a duplicate candidate. */
    @Transactional
    public Map<String, Object> reprocess(Long candidateId) {
        Candidate candidate = candidateService.getCandidateById(candidateId);
        RecruitJob job = jobMapper.selectById(candidate.getJobId());
        if (job == null) throw new IllegalArgumentException("Target position was not found for candidate: " + candidateId);
        ResumeProfile profile = profileService.parseAndSave(candidateId);
        candidate = candidateService.getCandidateById(candidateId);
        ResumeScore score = scoreService.calculateAndSave(candidateId);
        ResumeRecommendation recommendation = recommendationService.generateAndSave(candidateId);

        return buildProcessingResult(candidate, job, candidate.getResumeFileUrl(), "", "",
                profile, score, recommendation);
    }

    /** Reads committed stage results without calling an Agent or recomputing a score. */
    public Map<String, Object> readProcessingResult(Long candidateId, String fileName, String sourceChannel, String receiver) {
        Candidate candidate = candidateService.getCandidateById(candidateId);
        RecruitJob job = jobMapper.selectById(candidate.getJobId());
        if (job == null) throw new IllegalArgumentException("岗位不存在");
        return buildProcessingResult(candidate, job, fileName, sourceChannel, receiver,
                profileService.getByCandidateId(candidateId), scoreService.getByCandidateId(candidateId),
                recommendationService.getByCandidateId(candidateId));
    }

    private Map<String, Object> buildProcessingResult(Candidate candidate, RecruitJob job, String fileName,
                                                       String sourceChannel, String receiver, ResumeProfile profile,
                                                       ResumeScore score, ResumeRecommendation recommendation) {
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("candidateId", candidate.getId());
        data.put("candidateName", candidate.getName());
        data.put("jobId", job.getId());
        data.put("targetPosition", job.getJobTitle());
        data.put("fileName", fileName);
        data.put("sourceChannel", sourceChannel);
        data.put("receiver", receiver);
        data.put("status", "PARSED");
        data.put("nextStep", "VIEW_RECOMMENDATION");
        data.put("matchScore", score.getFinalScore());
        data.put("screeningStatus", score.getScreeningStatus());
        data.put("recommendation", recommendation.getRecommendationReason());
        data.put("parsedResume", buildParsedResume(candidate, profile));
        data.put("scoreResult", buildScoreResult(score));
        data.put("recommendationResult", buildRecommendationResult(recommendation));
        data.put("backendSteps", List.of(
                Map.of("step", "document_text_extraction", "ok", true),
                Map.of("step", "resume_profile_parsing", "ok", profile.getId() != null),
                Map.of("step", "resume_scoring", "ok", score.getId() != null),
                Map.of("step", "recommendation_generation", "ok", recommendation.getId() != null)
        ));
        return data;
    }

    private Map<String, Object> buildParsedResume(Candidate candidate, ResumeProfile profile) {
        Map<String, Object> parsedResume = new LinkedHashMap<>();
        parsedResume.put("candidateName", candidate.getName());
        Map<String, Object> contact = new LinkedHashMap<>();
        contact.put("phone", candidate.getPhone());
        contact.put("email", candidate.getEmail());
        parsedResume.put("contact", contact);
        parsedResume.put("education", readStoredList(profile.getEducationJson()));
        parsedResume.put("skills", readStoredList(profile.getSkillsJson()));
        parsedResume.put("projects", readStoredList(profile.getProjectsJson()));
        parsedResume.put("internships", readStoredList(profile.getInternshipsJson()));
        parsedResume.put("certificates", readStoredList(profile.getCertificatesJson()));
        parsedResume.put("awards", readStoredList(profile.getAwardsJson()));
        parsedResume.put("jdRelatedEvidence", readStoredList(profile.getJdRelatedEvidenceJson()));
        return parsedResume;
    }

    private Map<String, Object> buildScoreResult(ResumeScore score) {
        Map<String, Object> scoreResult = new LinkedHashMap<>();
        scoreResult.put("skillScore", score.getSkillScore());
        scoreResult.put("projectScore", score.getProjectScore());
        scoreResult.put("experienceScore", score.getExperienceScore());
        scoreResult.put("educationScore", score.getEducationScore());
        scoreResult.put("bonusScore", score.getBonusScore());
        scoreResult.put("deductionScore", score.getDeductionScore());
        scoreResult.put("finalScore", score.getFinalScore());
        scoreResult.put("screeningStatus", score.getScreeningStatus());
        return scoreResult;
    }

    private Map<String, Object> buildRecommendationResult(ResumeRecommendation recommendation) {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("recommendationReason", recommendation.getRecommendationReason());
        result.put("riskNotes", readStoredList(recommendation.getRiskNotesJson()));
        result.put("interviewSuggestions", readStoredList(recommendation.getInterviewSuggestionsJson()));
        return result;
    }

    private List<?> readStoredList(String value) {
        if (value == null || value.isBlank()) {
            return List.of();
        }
        try {
            return objectMapper.readValue(value, List.class);
        } catch (JsonProcessingException exception) {
            throw new IllegalStateException("Stored resume result could not be read", exception);
        }
    }
}
