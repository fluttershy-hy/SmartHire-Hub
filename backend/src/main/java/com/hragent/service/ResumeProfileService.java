package com.hragent.service;

import com.hragent.entity.ResumeProfile;

public interface ResumeProfileService {

    ResumeProfile parseAndSave(Long candidateId);

    ResumeProfile getByCandidateId(Long candidateId);
}