package com.hragent.resume.tasks;

import com.hragent.dto.ResumeParseRequestDTO;
import com.hragent.dto.ResumeParseResultDTO;
import com.hragent.entity.Candidate;
import com.hragent.entity.RecruitJob;
import com.hragent.entity.ResumeProfile;
import com.hragent.service.LocalResumeParser;
import com.hragent.service.ResumeAgentClient;
import com.hragent.service.ResumeRecommendationService;
import com.hragent.service.ResumeScoreService;
import com.hragent.tools.ExecutionJson;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientResponseException;

/** Remote computation runs without holding a database transaction. */
@Service
public class ResumeComputation {
    private final ResumeAgentClient agent;
    private final LocalResumeParser localParser;
    private final ResumeScoreService scoring;
    private final ResumeRecommendationService recommendations;
    private final ExecutionJson json;
    private final boolean allowFallback;

    public ResumeComputation(ResumeAgentClient agent, LocalResumeParser localParser,
            ResumeScoreService scoring, ResumeRecommendationService recommendations,
            ExecutionJson json, @Value("${resume.tasks.local-fallback:true}") boolean allowFallback) {
        this.agent = agent;
        this.localParser = localParser;
        this.scoring = scoring;
        this.recommendations = recommendations;
        this.json = json;
        this.allowFallback = allowFallback;
    }

    public PreparedResume compute(Candidate candidate, RecruitJob job, int attempt, int maxAttempts) {
        ResumeParseRequestDTO request = new ResumeParseRequestDTO();
        request.setCandidateId(candidate.getId());
        request.setJobId(job.getId());
        request.setJobTitle(job.getJobTitle());
        request.setJobDescription(job.getJobDescription());
        request.setResumeText(candidate.getRawResumeText());
        String source = "REMOTE";
        ResumeParseResultDTO parsed;
        try {
            parsed = agent.parseResume(request);
        } catch (RuntimeException error) {
            if (!isRetryable(error)) throw error;
            if (!allowFallback || attempt < maxAttempts) throw new RetryableResumeException(error);
            parsed = localParser.parse(request);
            source = "LOCAL_FALLBACK";
        }
        if (parsed == null || !candidate.getId().equals(parsed.getCandidateId()))
            throw new IllegalArgumentException("解析结果与任务候选人不一致");
        if (parsed.getCandidateName() != null && !parsed.getCandidateName().isBlank())
            candidate.setName(parsed.getCandidateName());
        if (parsed.getContact() != null) {
            candidate.setPhone(parsed.getContact().getPhone());
            candidate.setEmail(parsed.getContact().getEmail());
        }
        ResumeProfile profile = new ResumeProfile();
        profile.setCandidateId(candidate.getId());
        profile.setEducationJson(encodedList(parsed.getEducation()));
        profile.setSkillsJson(encodedList(parsed.getSkills()));
        profile.setProjectsJson(encodedList(parsed.getProjects()));
        profile.setInternshipsJson(encodedList(parsed.getInternships()));
        profile.setCertificatesJson(encodedList(parsed.getCertificates()));
        profile.setAwardsJson(encodedList(parsed.getAwards()));
        profile.setJdRelatedEvidenceJson(encodedList(parsed.getJdRelatedEvidence()));
        var score = scoring.calculate(candidate, job, profile);
        var recommendation = recommendations.generateSnapshot(candidate, job, profile, score);
        return new PreparedResume(candidate, profile, score, recommendation, source);
    }

    private String encodedList(Object value) {
        return json.write(value == null ? java.util.List.of() : value);
    }

    public static boolean isRetryable(Throwable error) {
        for (Throwable cause = error; cause != null; cause = cause.getCause()) {
            if (cause instanceof ResourceAccessException
                    || cause instanceof org.springframework.dao.TransientDataAccessException) return true;
            if (cause instanceof RestClientResponseException response) {
                int status = response.getStatusCode().value();
                return status == 429 || status >= 500;
            }
        }
        return error instanceof RetryableResumeException;
    }

    public static class RetryableResumeException extends RuntimeException {
        public RetryableResumeException(Throwable cause) { super("解析服务暂时不可用", cause); }
    }
}
