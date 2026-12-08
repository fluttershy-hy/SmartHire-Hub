package com.hragent.service;

import com.hragent.dto.WorkflowApproveDTO;
import com.hragent.entity.WorkflowInstance;
import com.hragent.entity.WorkflowRecord;

import java.util.List;
import java.util.Map;

public interface WorkflowService {

    WorkflowInstance getStatus(Long id);

    WorkflowInstance getByBusiness(String businessType, Long businessId);

    WorkflowInstance approve(WorkflowApproveDTO workflowApproveDTO);

    List<WorkflowRecord> getHistory(Long workflowId);

    List<Map<String, Object>> listPending(Long approverId);
}