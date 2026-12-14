package com.hragent.dto;
import lombok.Data;
import java.time.LocalDate;
import java.time.LocalTime;
@Data
public class ManualInterviewScheduleRequest {
    private String idempotencyKey;

    private Long candidateId;
    private Long interviewerId;
    private Long roomId;
    private LocalDate interviewDate;
    private LocalTime startTime;
    private LocalTime endTime;
}
