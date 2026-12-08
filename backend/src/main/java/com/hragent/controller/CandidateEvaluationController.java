package com.hragent.controller;

import com.hragent.common.Result;
import com.hragent.dto.CandidateEvaluationDetailDTO;
import com.hragent.dto.CandidateEvaluationListDTO;
import com.hragent.service.CandidateEvaluationService;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/candidate/evaluation")
public class CandidateEvaluationController {

    private final CandidateEvaluationService candidateEvaluationService;

    public CandidateEvaluationController(CandidateEvaluationService candidateEvaluationService) {
        this.candidateEvaluationService = candidateEvaluationService;
    }

    @GetMapping("/job/{jobId}")
    public Result<List<CandidateEvaluationListDTO>> listByJobId(@PathVariable Long jobId) {
        return Result.success(candidateEvaluationService.listByJobId(jobId));
    }

    @GetMapping("/detail/{candidateId}")
    public Result<CandidateEvaluationDetailDTO> getDetail(@PathVariable Long candidateId) {
        return Result.success(candidateEvaluationService.getDetail(candidateId));
    }
}