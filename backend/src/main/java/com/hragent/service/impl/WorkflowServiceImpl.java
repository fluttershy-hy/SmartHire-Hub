package com.hragent.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.hragent.dto.WorkflowApproveDTO;
import com.hragent.entity.LeaveRequest;
import com.hragent.entity.WorkflowInstance;
import com.hragent.entity.WorkflowRecord;
import com.hragent.mapper.LeaveRequestMapper;
import com.hragent.mapper.WorkflowInstanceMapper;
import com.hragent.mapper.WorkflowRecordMapper;
import com.hragent.service.WorkflowService;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

@Service
public class WorkflowServiceImpl implements WorkflowService {

    private final WorkflowInstanceMapper workflowInstanceMapper;
    private final WorkflowRecordMapper workflowRecordMapper;
    private final LeaveRequestMapper leaveRequestMapper;

    public WorkflowServiceImpl(WorkflowInstanceMapper workflowInstanceMapper,
                               WorkflowRecordMapper workflowRecordMapper,
                               LeaveRequestMapper leaveRequestMapper) {
        this.workflowInstanceMapper = workflowInstanceMapper;
        this.workflowRecordMapper = workflowRecordMapper;
        this.leaveRequestMapper = leaveRequestMapper;
    }

    @Override
    public WorkflowInstance getStatus(Long id) {
        if (id == null) {
            throw new RuntimeException("流程ID不能为空");
        }

        WorkflowInstance workflowInstance = workflowInstanceMapper.selectById(id);

        if (workflowInstance == null) {
            throw new RuntimeException("流程不存在");
        }

        return workflowInstance;
    }

    @Override
    public WorkflowInstance getByBusiness(String businessType, Long businessId) {
        if (businessType == null || businessType.trim().isEmpty()) {
            throw new RuntimeException("业务类型不能为空");
        }

        if (businessId == null) {
            throw new RuntimeException("业务ID不能为空");
        }

        QueryWrapper<WorkflowInstance> queryWrapper = new QueryWrapper<>();
        queryWrapper.eq("business_type", businessType.toUpperCase());
        queryWrapper.eq("business_id", businessId);

        WorkflowInstance workflowInstance = workflowInstanceMapper.selectOne(queryWrapper);

        if (workflowInstance == null) {
            throw new RuntimeException("该业务单据没有对应流程");
        }

        return workflowInstance;
    }

    @Override
    @Transactional
    public WorkflowInstance approve(WorkflowApproveDTO workflowApproveDTO) {
        if (workflowApproveDTO.getWorkflowId() == null) {
            throw new RuntimeException("流程ID不能为空");
        }

        if (workflowApproveDTO.getApproverId() == null) {
            throw new RuntimeException("审批人ID不能为空");
        }

        if (workflowApproveDTO.getResult() == null || workflowApproveDTO.getResult().trim().isEmpty()) {
            throw new RuntimeException("审批结果不能为空");
        }

        String result = workflowApproveDTO.getResult();

        if (!"PASS".equals(result) && !"REJECT".equals(result)) {
            throw new RuntimeException("审批结果只能是 PASS 或 REJECT");
        }

        WorkflowInstance workflowInstance = workflowInstanceMapper.selectById(workflowApproveDTO.getWorkflowId());

        if (workflowInstance == null) {
            throw new RuntimeException("流程不存在");
        }

        if (!"APPROVING".equals(workflowInstance.getState())) {
            throw new RuntimeException("当前流程已经结束，不能重复审批");
        }

        if (workflowInstance.getCurrentApproverId() != null
                && !workflowInstance.getCurrentApproverId().equals(workflowApproveDTO.getApproverId())) {
            throw new RuntimeException("当前用户不是该流程审批人，不能审批");
        }

        WorkflowRecord record = new WorkflowRecord();
        record.setWorkflowId(workflowApproveDTO.getWorkflowId());
        record.setApproverId(workflowApproveDTO.getApproverId());
        record.setResult(result);
        record.setComment(workflowApproveDTO.getComment());

        workflowRecordMapper.insert(record);

        if ("PASS".equals(result)) {
            workflowInstance.setState("FINISHED");
        } else {
            workflowInstance.setState("REJECTED");
        }

        workflowInstanceMapper.updateById(workflowInstance);

        if ("LEAVE".equals(workflowInstance.getBusinessType())) {
            LeaveRequest leaveRequest = leaveRequestMapper.selectById(workflowInstance.getBusinessId());

            if (leaveRequest == null) {
                throw new RuntimeException("关联的请假申请不存在");
            }

            if ("PASS".equals(result)) {
                leaveRequest.setStatus("APPROVED");
            } else {
                leaveRequest.setStatus("REJECTED");
            }

            leaveRequestMapper.updateById(leaveRequest);
        }

        return workflowInstance;
    }

    @Override
    public List<WorkflowRecord> getHistory(Long workflowId) {
        if (workflowId == null) {
            throw new RuntimeException("流程ID不能为空");
        }

        QueryWrapper<WorkflowRecord> queryWrapper = new QueryWrapper<>();
        queryWrapper.eq("workflow_id", workflowId);
        queryWrapper.orderByAsc("create_time");

        return workflowRecordMapper.selectList(queryWrapper);
    }

    @Override
    public List<Map<String, Object>> listPending(Long approverId) {
        if (approverId == null) {
            throw new RuntimeException("审批人ID不能为空");
        }

        QueryWrapper<WorkflowInstance> queryWrapper = new QueryWrapper<>();
        queryWrapper.eq("current_approver_id", approverId);
        queryWrapper.eq("state", "APPROVING");
        queryWrapper.orderByDesc("create_time");

        List<WorkflowInstance> workflowList = workflowInstanceMapper.selectList(queryWrapper);

        List<Map<String, Object>> resultList = new ArrayList<>();

        for (WorkflowInstance workflow : workflowList) {
            Map<String, Object> map = new HashMap<>();

            map.put("workflowId", workflow.getId());
            map.put("businessType", workflow.getBusinessType());
            map.put("businessId", workflow.getBusinessId());
            map.put("state", workflow.getState());
            map.put("currentApproverId", workflow.getCurrentApproverId());
            map.put("createTime", workflow.getCreateTime());

            if ("LEAVE".equals(workflow.getBusinessType())) {
                LeaveRequest leaveRequest = leaveRequestMapper.selectById(workflow.getBusinessId());

                if (leaveRequest != null) {
                    map.put("leaveId", leaveRequest.getId());
                    map.put("applicantUserId", leaveRequest.getUserId());
                    map.put("startTime", leaveRequest.getStartTime());
                    map.put("endTime", leaveRequest.getEndTime());
                    map.put("days", leaveRequest.getDays());
                    map.put("reason", leaveRequest.getReason());
                    map.put("leaveStatus", leaveRequest.getStatus());
                }
            }

            resultList.add(map);
        }

        return resultList;
    }
}