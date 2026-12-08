package com.hragent.service;

import com.hragent.entity.SalaryRecord;

import java.util.List;

public interface SalaryService {

    List<SalaryRecord> querySalary(Long operatorId, Long targetUserId);

    boolean hasSalaryPermission(Long operatorId, Long targetUserId);
}