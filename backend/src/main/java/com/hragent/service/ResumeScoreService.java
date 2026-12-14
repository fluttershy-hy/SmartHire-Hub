package com.hragent.service;

import com.hragent.entity.ResumeScore;

import java.util.List;

public interface ResumeScoreService {
    ResumeScore calculateAndSave(Long candidateId);

    ResumeScore calculate(com.hragent.entity.Candidate candidate, com.hragent.entity.RecruitJob job,
                          com.hragent.entity.ResumeProfile profile);

    ResumeScore getByCandidateId(Long candidateId);

    List<ResumeScore> listByJobId(Long jobId);
}