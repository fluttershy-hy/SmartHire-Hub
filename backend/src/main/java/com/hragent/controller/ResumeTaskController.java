package com.hragent.controller;

import com.hragent.auth.CurrentUser;
import com.hragent.common.Result;
import com.hragent.task.ResumeTaskService;
import com.hragent.task.ResumeTaskView;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

@RestController
@RequestMapping("/api/resume/tasks")
@ConditionalOnProperty(prefix = "resume.tasks", name = "enabled", havingValue = "true")
public class ResumeTaskController {
    private final ResumeTaskService tasks;
    public ResumeTaskController(ResumeTaskService tasks) { this.tasks = tasks; }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public ResponseEntity<Result<ResumeTaskView>> submit(@RequestPart("file") MultipartFile file,
            @RequestParam Long jobId, @RequestHeader("Idempotency-Key") String key,
            @RequestParam(defaultValue = "") String sourceChannel,
            @RequestParam(defaultValue = "") String receiver, HttpServletRequest request) throws Exception {
        return ResponseEntity.status(HttpStatus.ACCEPTED).body(Result.success(
                tasks.submit(CurrentUser.require(request), key, file, jobId, sourceChannel, receiver)));
    }

    @GetMapping("/{taskId}")
    public Result<ResumeTaskView> get(@PathVariable String taskId, HttpServletRequest request) {
        return Result.success(tasks.get(taskId, CurrentUser.require(request)));
    }

    @PostMapping("/{taskId}/cancel")
    public Result<ResumeTaskView> cancel(@PathVariable String taskId, HttpServletRequest request) {
        return Result.success(tasks.cancel(taskId, CurrentUser.require(request)));
    }

    @PostMapping("/{taskId}/retry")
    public Result<ResumeTaskView> retry(@PathVariable String taskId, HttpServletRequest request) {
        return Result.success(tasks.retry(taskId, CurrentUser.require(request)));
    }
}
