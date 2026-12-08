package com.hragent.service;

import com.hragent.dto.LeaveCreateDTO;
import com.hragent.entity.LeaveRequest;

import java.util.List;

public interface LeaveService {

    LeaveRequest createLeave(LeaveCreateDTO leaveCreateDTO);

    List<LeaveRequest> listByUserId(Long userId);

    LeaveRequest getDetail(Long id);
}