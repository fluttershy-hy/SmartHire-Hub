package com.hragent.dto;

import lombok.Data;

import java.time.LocalDate;
import java.time.LocalTime;

@Data
public class InterviewerAvailabilityCreateDTO {
    private Long interviewerId;       // 面试官ID
    private LocalDate availableDate;  // 可用日期
    private LocalTime startTime;      // 开始时间
    private LocalTime endTime;        // 结束时间
}