package com.hragent.controller;

import com.hragent.common.Result;
import com.hragent.entity.ResumeRecommendation;
import com.hragent.service.ResumeRecommendationService;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/resume/recommendation")
public class ResumeRecommendationController {

    private final ResumeRecommendationService resumeRecommendationService;

    public ResumeRecommendationController(ResumeRecommendationService resumeRecommendationService) {
        this.resumeRecommendationService = resumeRecommendationService;
    }

    @PostMapping("/generate/{candidateId}")
    public Result<ResumeRecommendation> generateAndSave(@PathVariable Long candidateId) {
        return Result.success(resumeRecommendationService.generateAndSave(candidateId));
    }

    @GetMapping("/candidate/{candidateId}")
    public Result<ResumeRecommendation> getByCandidateId(@PathVariable Long candidateId) {
        return Result.success(resumeRecommendationService.getByCandidateId(candidateId));
    }

    @GetMapping("/job/{jobId}")
    public Result<List<ResumeRecommendation>> listByJobId(@PathVariable Long jobId) {
        return Result.success(resumeRecommendationService.listByJobId(jobId));
    }
}