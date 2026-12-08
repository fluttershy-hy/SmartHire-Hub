package com.hragent.dto;
import lombok.Data;
import java.time.LocalDate;
import java.time.LocalTime;
@Data
public class AutoInterviewScheduleRequest {
    private Long candidateId;
    private Long interviewerId;
    private Integer durationMinutes;
    private LocalDate earliestDate;
    private LocalDate latestDate;
    private LocalTime candidateAvailableStartTime;
    private LocalTime candidateAvailableEndTime;
}
