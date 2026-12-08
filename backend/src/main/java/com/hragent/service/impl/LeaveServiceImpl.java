package com.hragent.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.hragent.dto.LeaveCreateDTO;
import com.hragent.entity.LeaveRequest;
import com.hragent.entity.SysUser;
import com.hragent.mapper.LeaveRequestMapper;
import com.hragent.mapper.SysUserMapper;
import com.hragent.service.LeaveService;
import org.springframework.stereotype.Service;
import com.hragent.entity.WorkflowInstance;
import com.hragent.mapper.WorkflowInstanceMapper;
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.List;


@Service
public class LeaveServiceImpl implements LeaveService {

    private final LeaveRequestMapper leaveRequestMapper;
private final SysUserMapper sysUserMapper;
private final WorkflowInstanceMapper workflowInstanceMapper;

   public LeaveServiceImpl(LeaveRequestMapper leaveRequestMapper,
                        SysUserMapper sysUserMapper,
                        WorkflowInstanceMapper workflowInstanceMapper) {
    this.leaveRequestMapper = leaveRequestMapper;
    this.sysUserMapper = sysUserMapper;
    this.workflowInstanceMapper = workflowInstanceMapper;
}

    @Override
    public LeaveRequest createLeave(LeaveCreateDTO leaveCreateDTO) {
        if (leaveCreateDTO.getUserId() == null) {
            throw new RuntimeException("用户ID不能为空");
        }

        if (leaveCreateDTO.getStartTime() == null) {
            throw new RuntimeException("请假开始时间不能为空");
        }

        if (leaveCreateDTO.getEndTime() == null) {
            throw new RuntimeException("请假结束时间不能为空");
        }

        if (leaveCreateDTO.getReason() == null || leaveCreateDTO.getReason().trim().isEmpty()) {
            throw new RuntimeException("请假原因不能为空");
        }

        SysUser user = sysUserMapper.selectById(leaveCreateDTO.getUserId());
        if (user == null) {
            throw new RuntimeException("申请人不存在");
        }

        LocalDate startTime = leaveCreateDTO.getStartTime();
        LocalDate endTime = leaveCreateDTO.getEndTime();

        if (endTime.isBefore(startTime)) {
            throw new RuntimeException("结束时间不能早于开始时间");
        }

        long days = ChronoUnit.DAYS.between(startTime, endTime) + 1;

        if (days <= 0) {
            throw new RuntimeException("请假天数不合法");
        }

        LeaveRequest leaveRequest = new LeaveRequest();
        leaveRequest.setUserId(leaveCreateDTO.getUserId());
        leaveRequest.setStartTime(startTime);
        leaveRequest.setEndTime(endTime);
        leaveRequest.setDays((int) days);
        leaveRequest.setReason(leaveCreateDTO.getReason());
        leaveRequest.setStatus("PENDING");

       leaveRequestMapper.insert(leaveRequest);

WorkflowInstance workflowInstance = new WorkflowInstance();
workflowInstance.setBusinessType("LEAVE");
workflowInstance.setBusinessId(leaveRequest.getId());
workflowInstance.setState("APPROVING");
workflowInstance.setCurrentApproverId(user.getManagerId());

workflowInstanceMapper.insert(workflowInstance);

return leaveRequest;
    }

    @Override
    public List<LeaveRequest> listByUserId(Long userId) {
        if (userId == null) {
            throw new RuntimeException("用户ID不能为空");
        }

        SysUser user = sysUserMapper.selectById(userId);
        if (user == null) {
            throw new RuntimeException("用户不存在");
        }

        QueryWrapper<LeaveRequest> queryWrapper = new QueryWrapper<>();
        queryWrapper.eq("user_id", userId);
        queryWrapper.orderByDesc("create_time");

        return leaveRequestMapper.selectList(queryWrapper);
    }

    @Override
    public LeaveRequest getDetail(Long id) {
        if (id == null) {
            throw new RuntimeException("请假记录ID不能为空");
        }

        LeaveRequest leaveRequest = leaveRequestMapper.selectById(id);

        if (leaveRequest == null) {
            throw new RuntimeException("请假记录不存在");
        }

        return leaveRequest;
    }
}