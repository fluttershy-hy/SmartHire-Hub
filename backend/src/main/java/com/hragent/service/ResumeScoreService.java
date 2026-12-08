package com.hragent.service;

import com.hragent.entity.ResumeScore;

import java.util.List;

public interface ResumeScoreService {
    ResumeScore calculateAndSave(Long candidateId);

    ResumeScore getByCandidateId(Long candidateId);

    List<ResumeScore> listByJobId(Long jobId);
}