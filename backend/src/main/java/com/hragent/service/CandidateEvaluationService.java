package com.hragent.service;

import com.hragent.dto.CandidateEvaluationDetailDTO;
import com.hragent.dto.CandidateEvaluationListDTO;

import java.util.List;

public interface CandidateEvaluationService {
    List<CandidateEvaluationListDTO> listByJobId(Long jobId);

    CandidateEvaluationDetailDTO getDetail(Long candidateId);
}