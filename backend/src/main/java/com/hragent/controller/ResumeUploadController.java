package com.hragent.controller;

import com.hragent.common.Result;
import com.hragent.service.ResumeIngestionService;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

import java.util.Map;

@RestController
@RequestMapping("/api/resume")
public class ResumeUploadController {
    private final ResumeIngestionService ingestionService;

    public ResumeUploadController(ResumeIngestionService ingestionService) {
        this.ingestionService = ingestionService;
    }

    @PostMapping(value = "/upload", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public Result<Map<String, Object>> upload(@RequestPart("file") MultipartFile file,
                                              @RequestParam String targetPosition,
                                              @RequestParam(required = false) Long jobId,
                                              @RequestParam(required = false, defaultValue = "") String sourceChannel,
                                              @RequestParam(required = false, defaultValue = "") String receiver) throws Exception {
        return Result.success(ingestionService.ingest(file, targetPosition, jobId, sourceChannel, receiver));
    }

    @PostMapping("/reprocess/{candidateId}")
    public Result<Map<String, Object>> reprocess(@PathVariable Long candidateId) {
        return Result.success(ingestionService.reprocess(candidateId));
    }
}
