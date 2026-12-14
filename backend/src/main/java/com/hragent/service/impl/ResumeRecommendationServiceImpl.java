package com.hragent.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.hragent.dto.ResumeExplainRequestDTO;
import com.hragent.dto.ResumeExplainResultDTO;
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
import com.hragent.service.ResumeRecommendationService;
import com.hragent.service.ResumeScoreService;
import org.springframework.stereotype.Service;
import java.util.ArrayList;
import java.util.List;

/** Creates an auditable recommendation from the locally extracted profile and score. */
@Service
public class ResumeRecommendationServiceImpl implements ResumeRecommendationService {
    private final com.hragent.resume.tasks.ResumeVersionGuard versionGuard;

    
    private final CandidateMapper candidateMapper;
    private final RecruitJobMapper recruitJobMapper;
    private final ResumeProfileMapper resumeProfileMapper;
    private final ResumeScoreMapper resumeScoreMapper;
    private final ResumeRecommendationMapper recommendationMapper;
    private final ResumeScoreService resumeScoreService;
    private final ResumeAgentClient resumeAgentClient;
    private final ObjectMapper objectMapper;

    public ResumeRecommendationServiceImpl(CandidateMapper candidateMapper,
                                           RecruitJobMapper recruitJobMapper,
                                           ResumeProfileMapper resumeProfileMapper,
                                           ResumeScoreMapper resumeScoreMapper,
                                           ResumeRecommendationMapper recommendationMapper,
                                           ResumeScoreService resumeScoreService,
                                           ResumeAgentClient resumeAgentClient,
                                           ObjectMapper objectMapper
                                        , com.hragent.resume.tasks.ResumeVersionGuard versionGuard) {
        this.versionGuard = versionGuard;
        this.candidateMapper = candidateMapper;
        this.recruitJobMapper = recruitJobMapper;
        this.resumeProfileMapper = resumeProfileMapper;
        this.resumeScoreMapper = resumeScoreMapper;
        this.recommendationMapper = recommendationMapper;
        this.resumeScoreService = resumeScoreService;
        this.resumeAgentClient = resumeAgentClient;
        this.objectMapper = objectMapper;
        
    }

    @Override
    @org.springframework.transaction.annotation.Transactional(isolation = org.springframework.transaction.annotation.Isolation.READ_COMMITTED)
    public ResumeRecommendation generateAndSave(Long candidateId) {

        versionGuard.requirePublished(candidateId);
        Candidate candidate = requireCandidate(candidateId);
        RecruitJob job = requireJob(candidate.getJobId());
        ResumeProfile profile = findProfile(candidateId);
        // Sprint2 Review FIX-01: recommendation must be based on parsed resume evidence.
        if (profile == null) throw new IllegalStateException("Resume profile must be parsed before recommendation");

        ResumeScore score = resumeScoreMapper.selectOne(
        new QueryWrapper<ResumeScore>().eq("candidate_id", candidateId)
);
// Sprint2 Review FIX-01：评分不存在时自动计算，避免推荐接口依赖前端固定调用顺序。
if (score == null) {
    score = resumeScoreService.calculateAndSave(candidateId);
}

        ResumeRecommendation recommendation = findRecommendation(candidateId);
        if (recommendation == null) {
            recommendation = new ResumeRecommendation();
            recommendation.setCandidateId(candidateId);
            recommendation.setJobId(job.getId());
        }
        ResumeRecommendation computed = generateSnapshot(candidate, job, profile, score);
        computed.setId(recommendation.getId());
        if (computed.getId() == null) recommendationMapper.insert(computed);
        else recommendationMapper.updateById(computed);
        return computed;
    }

    @Override
    public ResumeRecommendation generateSnapshot(Candidate candidate, RecruitJob job, ResumeProfile profile, ResumeScore score) {
        ResumeRecommendation recommendation = new ResumeRecommendation();
        recommendation.setCandidateId(candidate.getId());
        recommendation.setJobId(job.getId());
        ResumeExplainResultDTO explanation = requestExplanation(candidate, job, profile, score);
        recommendation.setRecommendationReason(explanation.getRecommendationReason());
        recommendation.setRiskNotesJson(toJson(explanation.getRiskNotes()));
        recommendation.setInterviewSuggestionsJson(toJson(explanation.getInterviewSuggestions()));

        return recommendation;
    }

    @Override
    public ResumeRecommendation getByCandidateId(Long candidateId) {
        ResumeRecommendation recommendation = findRecommendation(candidateId);
        if (recommendation == null) throw new IllegalArgumentException("Recommendation was not found");
        return recommendation;
    }

    @Override
    public List<ResumeRecommendation> listByJobId(Long jobId) {
        if (jobId == null) throw new IllegalArgumentException("jobId is required");
        return recommendationMapper.selectList(new QueryWrapper<ResumeRecommendation>()
                .eq("job_id", jobId).orderByDesc("created_time"));
    }

    private Candidate requireCandidate(Long candidateId) {
        if (candidateId == null) throw new IllegalArgumentException("candidateId is required");
        Candidate candidate = candidateMapper.selectById(candidateId);
        if (candidate == null) throw new IllegalArgumentException("Candidate was not found");
        return candidate;
    }

    private RecruitJob requireJob(Long jobId) {
        RecruitJob job = recruitJobMapper.selectById(jobId);
        if (job == null) throw new IllegalArgumentException("Candidate job was not found");
        return job;
    }

    private ResumeProfile findProfile(Long candidateId) {
        return resumeProfileMapper.selectOne(new QueryWrapper<ResumeProfile>().eq("candidate_id", candidateId));
    }

    private ResumeScore findScore(Long candidateId) {
        return resumeScoreMapper.selectOne(new QueryWrapper<ResumeScore>().eq("candidate_id", candidateId));
    }

    private ResumeRecommendation findRecommendation(Long candidateId) {
        return recommendationMapper.selectOne(new QueryWrapper<ResumeRecommendation>().eq("candidate_id", candidateId));
    }


    private ResumeExplainResultDTO requestExplanation(Candidate candidate,
                                                       RecruitJob job,
                                                       ResumeProfile profile,
                                                       ResumeScore score) {
        try {
            ResumeExplainRequestDTO request = new ResumeExplainRequestDTO();
            request.setCandidateId(candidate.getId());
            request.setCandidateName(candidate.getName());
            request.setJobTitle(job.getJobTitle());
            request.setStructuredResume(toStructuredResume(profile));
            request.setScoreResult(toScoreResult(score));

            ResumeExplainResultDTO response = resumeAgentClient.explainResume(request);
            validateExplanation(candidate.getId(), response);
            return response;
        } catch (RuntimeException exception) {
            return buildFallbackExplanation(candidate, job, profile, score);
        }
    }

    private ResumeExplainRequestDTO.StructuredResume toStructuredResume(ResumeProfile profile) {
        ResumeExplainRequestDTO.StructuredResume structuredResume = new ResumeExplainRequestDTO.StructuredResume();
        structuredResume.setEducation(fromJson(profile.getEducationJson()));
        structuredResume.setSkills(fromJson(profile.getSkillsJson()));
        structuredResume.setProjects(fromJson(profile.getProjectsJson()));
        structuredResume.setInternships(fromJson(profile.getInternshipsJson()));
        structuredResume.setCertificates(fromJson(profile.getCertificatesJson()));
        structuredResume.setAwards(fromJson(profile.getAwardsJson()));
        return structuredResume;
    }

    private ResumeExplainRequestDTO.ScoreResult toScoreResult(ResumeScore score) {
        ResumeExplainRequestDTO.ScoreResult result = new ResumeExplainRequestDTO.ScoreResult();
        result.setSkillScore(score.getSkillScore());
        result.setProjectScore(score.getProjectScore());
        result.setExperienceScore(score.getExperienceScore());
        result.setEducationScore(score.getEducationScore());
        result.setBonusScore(score.getBonusScore());
        result.setDeductionScore(score.getDeductionScore());
        result.setFinalScore(score.getFinalScore());
        result.setScreeningStatus(score.getScreeningStatus());
        return result;
    }

    private void validateExplanation(Long candidateId, ResumeExplainResultDTO response) {
        if (response == null || response.getCandidateId() == null || !candidateId.equals(response.getCandidateId())) {
            throw new IllegalStateException("Agent explanation candidateId does not match the request");
        }
        if (response.getRecommendationReason() == null || response.getRecommendationReason().isBlank()) {
            throw new IllegalStateException("Agent explanation is missing a recommendation reason");
        }
    }

    private ResumeExplainResultDTO buildFallbackExplanation(Candidate candidate,
                                                             RecruitJob job,
                                                             ResumeProfile profile,
                                                             ResumeScore score) {
        ResumeExplainResultDTO fallback = new ResumeExplainResultDTO();
        fallback.setCandidateId(candidate.getId());
        fallback.setRecommendationReason(buildReason(candidate, job, score));
        fallback.setRiskNotes(buildRiskNotes(profile, score));
        fallback.setInterviewSuggestions(buildInterviewSuggestions(job, score));
        return fallback;
    }

    private String buildReason(Candidate candidate, RecruitJob job, ResumeScore score) {
        String decision = "RECOMMENDED".equals(score.getScreeningStatus()) ? "Recommended for interview"
                : "PENDING_REVIEW".equals(score.getScreeningStatus()) ? "Recommended for manual review"
                : "Not recommended at this stage";
        return decision + ": " + candidate.getName() + " matched " + job.getJobTitle()
                + " with a score of " + score.getFinalScore() + ".";
    }

    private List<String> buildRiskNotes(ResumeProfile profile, ResumeScore score) {
        List<String> risks = new ArrayList<>();
        if (score.getSkillScore() != null && score.getSkillScore() < 60) risks.add("Required skill evidence is limited.");
        if (emptyJson(profile.getProjectsJson())) risks.add("No clear project experience was extracted from the resume.");
        if (emptyJson(profile.getInternshipsJson())) risks.add("No clear internship or work experience was extracted from the resume.");
        if (risks.isEmpty()) risks.add("Verify project ownership and technical depth during interview.");
        return risks;
    }

    private List<String> buildInterviewSuggestions(RecruitJob job, ResumeScore score) {
        List<String> suggestions = new ArrayList<>();
        suggestions.add("Ask the candidate to explain one project related to " + job.getJobTitle() + ".");
        suggestions.add("Verify extracted skills with a practical scenario.");
        if (score.getSkillScore() != null && score.getSkillScore() < 60) suggestions.add("Focus on required-skill gaps and the learning plan.");
        return suggestions;
    }

    private boolean emptyJson(String value) { return value == null || value.isBlank() || "[]".equals(value.trim()); }
    private Object fromJson(String value) {
        if (emptyJson(value)) return List.of();
        try { return objectMapper.readValue(value, Object.class); }
        catch (Exception ex) { throw new IllegalStateException("Resume profile JSON is invalid", ex); }
    }

    private String toJson(Object value) {
        try { return objectMapper.writeValueAsString(value); }
        catch (Exception ex) { throw new IllegalStateException("Recommendation serialization failed", ex); }
    }
}
