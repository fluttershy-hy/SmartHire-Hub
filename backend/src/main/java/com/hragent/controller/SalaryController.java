package com.hragent.controller;

import com.hragent.common.Result;
import com.hragent.auth.CurrentUser;
import com.hragent.entity.SalaryRecord;
import com.hragent.service.SalaryService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import jakarta.servlet.http.HttpServletRequest;

import java.util.List;

@RestController
@RequestMapping("/api/salary")
public class SalaryController {

    private final SalaryService salaryService;

    public SalaryController(SalaryService salaryService) {
        this.salaryService = salaryService;
    }

    @GetMapping("/query")
    public Result<List<SalaryRecord>> querySalary(@RequestParam Long targetUserId,
                                                  HttpServletRequest request) {
        List<SalaryRecord> records = salaryService.querySalary(CurrentUser.require(request).id(), targetUserId);
        return Result.success(records);
    }
}
