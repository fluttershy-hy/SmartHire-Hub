package com.hragent.controller;

import com.hragent.common.Result;
import com.hragent.entity.ResumeProfile;
import com.hragent.service.ResumeProfileService;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/resume/profile")
public class ResumeProfileController {

    private final ResumeProfileService resumeProfileService;

    public ResumeProfileController(ResumeProfileService resumeProfileService) {
        this.resumeProfileService = resumeProfileService;
    }

    @PostMapping("/parse/{candidateId}")
    public Result<ResumeProfile> parseAndSave(@PathVariable Long candidateId) {
        return Result.success(resumeProfileService.parseAndSave(candidateId));
    }

    @GetMapping("/candidate/{candidateId}")
    public Result<ResumeProfile> getByCandidateId(@PathVariable Long candidateId) {
        return Result.success(resumeProfileService.getByCandidateId(candidateId));
    }
}