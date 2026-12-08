package com.hragent.controller;

import com.hragent.common.Result;
import com.hragent.dto.CandidateCreateDTO;
import com.hragent.entity.Candidate;
import com.hragent.service.CandidateService;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/candidate")
public class CandidateController {

    private final CandidateService candidateService;

    public CandidateController(CandidateService candidateService) {
        this.candidateService = candidateService;
    }

    @PostMapping("/create")
    public Result<Candidate> createCandidate(
            @RequestBody CandidateCreateDTO dto) {
        return Result.success(candidateService.createCandidate(dto));
    }

    @GetMapping("/{id}")
    public Result<Candidate> getCandidateById(@PathVariable Long id) {
        return Result.success(candidateService.getCandidateById(id));
    }

    @GetMapping("/job/{jobId}")
    public Result<List<Candidate>> listByJobId(
            @PathVariable Long jobId) {
        return Result.success(candidateService.listByJobId(jobId));
    }
}