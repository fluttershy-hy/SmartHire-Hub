package com.hragent.controller;

import com.hragent.common.Result;
import com.hragent.auth.AuthenticatedUser;
import com.hragent.auth.CurrentUser;
import com.hragent.dto.LeaveCreateDTO;
import com.hragent.entity.LeaveRequest;
import com.hragent.service.LeaveService;
import org.springframework.web.bind.annotation.*;
import jakarta.servlet.http.HttpServletRequest;

import java.util.List;

@RestController
@RequestMapping("/api/leave")
public class LeaveController {

    private final LeaveService leaveService;

    public LeaveController(LeaveService leaveService) {
        this.leaveService = leaveService;
    }

    @PostMapping("/create")
    public Result<LeaveRequest> createLeave(@RequestBody LeaveCreateDTO leaveCreateDTO, HttpServletRequest request) {
        leaveCreateDTO.setUserId(CurrentUser.require(request).id());
        LeaveRequest leaveRequest = leaveService.createLeave(leaveCreateDTO);
        return Result.success(leaveRequest);
    }

    @GetMapping("/list/{userId}")
    public Result<List<LeaveRequest>> listByUserId(@PathVariable Long userId, HttpServletRequest request) {
        CurrentUser.requireSelfOrPrivileged(request, userId);
        List<LeaveRequest> list = leaveService.listByUserId(userId);
        return Result.success(list);
    }

    @GetMapping("/detail/{id}")
    public Result<LeaveRequest> getDetail(@PathVariable Long id) {
        LeaveRequest leaveRequest = leaveService.getDetail(id);
        return Result.success(leaveRequest);
    }
}
