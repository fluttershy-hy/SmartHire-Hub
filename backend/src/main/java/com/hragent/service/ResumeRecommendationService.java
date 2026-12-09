package com.hragent.service;

import com.hragent.entity.ResumeRecommendation;
import com.hragent.dto.ResumeExplainResultDTO;

import java.util.List;

public interface ResumeRecommendationService {
    ResumeRecommendation generateAndSave(Long candidateId);

    ResumeExplainResultDTO prepareExplanation(Long candidateId);

    ResumeRecommendation saveExplanation(Long candidateId, ResumeExplainResultDTO explanation);

    ResumeRecommendation getByCandidateId(Long candidateId);

    List<ResumeRecommendation> listByJobId(Long jobId);
}
