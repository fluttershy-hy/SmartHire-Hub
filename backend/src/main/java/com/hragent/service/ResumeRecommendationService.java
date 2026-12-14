package com.hragent.service;

import com.hragent.entity.ResumeRecommendation;

import java.util.List;

public interface ResumeRecommendationService {
    ResumeRecommendation generateAndSave(Long candidateId);

    ResumeRecommendation generateSnapshot(com.hragent.entity.Candidate candidate, com.hragent.entity.RecruitJob job,
                                         com.hragent.entity.ResumeProfile profile, com.hragent.entity.ResumeScore score);

    ResumeRecommendation getByCandidateId(Long candidateId);

    List<ResumeRecommendation> listByJobId(Long jobId);
}