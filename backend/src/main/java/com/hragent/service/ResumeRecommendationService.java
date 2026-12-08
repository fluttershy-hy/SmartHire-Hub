package com.hragent.service;

import com.hragent.entity.ResumeRecommendation;

import java.util.List;

public interface ResumeRecommendationService {
    ResumeRecommendation generateAndSave(Long candidateId);

    ResumeRecommendation getByCandidateId(Long candidateId);

    List<ResumeRecommendation> listByJobId(Long jobId);
}