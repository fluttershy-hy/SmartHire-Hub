package com.hragent.controller;

import com.hragent.common.Result;
import com.hragent.dto.RecruitCreateDTO;
import com.hragent.entity.RecruitJob;
import com.hragent.service.RecruitService;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

import java.util.List;

@RestController
@RequestMapping("/api/recruit")
public class RecruitController {

    private final RecruitService recruitService;

    public RecruitController(RecruitService recruitService) {
        this.recruitService = recruitService;
    }

    @PostMapping("/create")
    public Result<RecruitJob> createRecruitJob(@RequestBody RecruitCreateDTO dto) {
        return Result.success(recruitService.createRecruitJob(dto));
    }

    @PutMapping("/{jobId}")
    public Result<RecruitJob> updateRecruitJob(@PathVariable Long jobId, @RequestBody RecruitCreateDTO dto) {
        return Result.success(recruitService.updateRecruitJob(jobId, dto));
    }

    @PostMapping(value = "/import", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public Result<RecruitJob> importRecruitJob(@RequestPart("file") MultipartFile file) {
        return Result.success(recruitService.importRecruitJob(file));
    }

    @GetMapping("/list")
    public Result<List<RecruitJob>> listRecruitJobs() {
        return Result.success(recruitService.listRecruitJobs());
    }
}
