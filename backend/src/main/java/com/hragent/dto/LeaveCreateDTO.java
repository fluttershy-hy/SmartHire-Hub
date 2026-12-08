package com.hragent.dto;

import lombok.Data;

import java.time.LocalDate;

@Data
public class LeaveCreateDTO {

    private Long userId;

    private LocalDate startTime;

    private LocalDate endTime;

    private String reason;
}