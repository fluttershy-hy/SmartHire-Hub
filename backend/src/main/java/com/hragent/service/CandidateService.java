package com.hragent.service;

import com.hragent.dto.CandidateCreateDTO;
import com.hragent.entity.Candidate;

import java.util.List;

public interface CandidateService {

    Candidate createCandidate(CandidateCreateDTO dto);

    Candidate getCandidateById(Long id);

    List<Candidate> listByJobId(Long jobId);
}