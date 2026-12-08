package com.hragent.controller;

import com.hragent.common.Result;
import com.hragent.auth.CurrentUser;
import com.hragent.dto.WorkflowApproveDTO;
import com.hragent.entity.WorkflowInstance;
import com.hragent.entity.WorkflowRecord;
import com.hragent.service.WorkflowService;
import org.springframework.web.bind.annotation.*;
import jakarta.servlet.http.HttpServletRequest;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/workflow")
public class WorkflowController {

    private final WorkflowService workflowService;

    public WorkflowController(WorkflowService workflowService) {
        this.workflowService = workflowService;
    }

    @GetMapping("/status/{id}")
    public Result<WorkflowInstance> getStatus(@PathVariable Long id) {
        WorkflowInstance workflowInstance = workflowService.getStatus(id);
        return Result.success(workflowInstance);
    }

    @GetMapping("/business/{businessType}/{businessId}")
    public Result<WorkflowInstance> getByBusiness(@PathVariable String businessType,
                                                  @PathVariable Long businessId) {
        WorkflowInstance workflowInstance = workflowService.getByBusiness(businessType, businessId);
        return Result.success(workflowInstance);
    }

    @GetMapping("/pending/{approverId}")
    public Result<List<Map<String, Object>>> listPending(@PathVariable Long approverId, HttpServletRequest request) {
        CurrentUser.requireSelfOrPrivileged(request, approverId);
        List<Map<String, Object>> list = workflowService.listPending(approverId);
        return Result.success(list);
    }

    @PostMapping("/approve")
    public Result<WorkflowInstance> approve(@RequestBody WorkflowApproveDTO workflowApproveDTO, HttpServletRequest request) {
        workflowApproveDTO.setApproverId(CurrentUser.require(request).id());
        WorkflowInstance workflowInstance = workflowService.approve(workflowApproveDTO);
        return Result.success(workflowInstance);
    }

    @GetMapping("/history/{id}")
    public Result<List<WorkflowRecord>> getHistory(@PathVariable Long id) {
        List<WorkflowRecord> records = workflowService.getHistory(id);
        return Result.success(records);
    }
}
