package com.hragent.dto;

import lombok.Data;

import java.time.LocalDate;
import java.time.LocalTime;

/** Request for scheduling an interview at a specific confirmed time. */
@Data
public class InterviewScheduleCreateDTO {
    private String idempotencyKey;

    private Long candidateId;
    private Long jobId;
    private Long interviewerId;
    private Long roomId;
    private LocalDate interviewDate;
    private LocalTime startTime;
    private Integer durationMinutes;
    /** Minutes reserved before and after the confirmed interview. Defaults to 10 when omitted. */
    private Integer bufferMinutes;
}
