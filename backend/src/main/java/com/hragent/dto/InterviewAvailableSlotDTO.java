package com.hragent.dto;

import lombok.Data;

import java.time.LocalDate;
import java.time.LocalTime;

/** A selectable interview slot that is free for both the interviewer and room. */
@Data
public class InterviewAvailableSlotDTO {
    private Long interviewerId;
    private Long roomId;
    private LocalDate interviewDate;
    private LocalTime startTime;
    private LocalTime endTime;
    private Integer durationMinutes;
}
