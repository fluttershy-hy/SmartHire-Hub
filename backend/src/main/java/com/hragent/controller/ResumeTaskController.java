package com.hragent.controller;

import com.hragent.auth.CurrentUser;
import com.hragent.common.Result;
import com.hragent.mapper.CandidateMapper;
import com.hragent.resume.tasks.ResumeTaskStore;
import com.hragent.service.ResumeDocumentTextExtractor;
import com.hragent.tools.ExecutionJson;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/resume/tasks")
public class ResumeTaskController {
    private final ResumeTaskStore store;
    private final ResumeDocumentTextExtractor extractor;
    private final ExecutionJson json;
    private final CandidateMapper candidates;

    public ResumeTaskController(ResumeTaskStore store, ResumeDocumentTextExtractor extractor,
                                ExecutionJson json, CandidateMapper candidates) {
        this.store = store; this.extractor = extractor; this.json = json;
        this.candidates = candidates;
    }

    @PostMapping(consumes="multipart/form-data")
    public ResponseEntity<Result<Map<String,Object>>> submit(
            @RequestPart("file") MultipartFile file, @RequestParam Long jobId,
            @RequestParam(required=false) Long candidateId,
            @RequestParam(defaultValue="") String sourceChannel,
            @RequestParam(defaultValue="") String receiver,
            @RequestParam(required=false) String idempotencyKey, HttpServletRequest request) throws Exception {
        Long userId = CurrentUser.require(request).id();
        store.authorize(userId);
        if (file.isEmpty() || file.getSize() > 25L * 1024 * 1024)
            throw new IllegalArgumentException("简历文件必须在 0 到 25MB 之间");
        byte[] content = file.getBytes();
        String original = file.getOriginalFilename();
        Path basename = Path.of(original == null ? "resume.txt" : original.replace('\\','/')).getFileName();
        if (basename == null || basename.toString().isBlank())
            throw new IllegalArgumentException("简历文件名不能为空");
        String fileName = basename.toString();
        String text = extractor.extract(fileName, content);
        return ResponseEntity.accepted().body(Result.success(store.submit(userId, candidateId, jobId, text,
                fileName, sourceChannel, receiver, idempotencyKey, json.hash(content))));
    }

    @GetMapping
    public Result<List<Map<String,Object>>> list(HttpServletRequest request) {
        return Result.success(store.list(CurrentUser.require(request).id()));
    }

    @GetMapping("/{taskId}")
    public Result<Map<String,Object>> get(@PathVariable String taskId, HttpServletRequest request) {
        return Result.success(store.view(CurrentUser.require(request).id(), taskId));
    }

    @PostMapping("/{taskId}/retry")
    public Result<Map<String,Object>> retry(@PathVariable String taskId, HttpServletRequest request) {
        return Result.success(store.retry(CurrentUser.require(request).id(), taskId));
    }

    public record ReprocessRequest(String idempotencyKey) {}

    @PostMapping("/reprocess/{candidateId}")
    public ResponseEntity<Result<Map<String,Object>>> reprocess(@PathVariable Long candidateId,
            @RequestBody ReprocessRequest body, HttpServletRequest request) {
        Long userId = CurrentUser.require(request).id();
        store.authorize(userId);
        var candidate = candidates.selectById(candidateId);
        if (candidate == null || candidate.getRawResumeText() == null)
            throw new IllegalArgumentException("候选人简历不存在");
        // Reprocessing an unpublished replacement must use the newest immutable input.
        return ResponseEntity.accepted().body(Result.success(store.reprocess(userId, candidateId, body.idempotencyKey())));
    }
}
