package com.hragent.dto;
import lombok.Data;
import java.time.LocalDate;
import java.time.LocalTime;
@Data
public class InterviewerAvailabilityRequest {
    private Long interviewerId;
    private LocalDate availableDate;
    private LocalTime startTime;
    private LocalTime endTime;
}
