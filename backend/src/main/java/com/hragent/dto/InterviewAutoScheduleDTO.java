package com.hragent.dto;

import lombok.Data;

import java.time.LocalDate;
import java.time.LocalTime;
import java.util.List;

@Data
public class InterviewAutoScheduleDTO {
    private String idempotencyKey;
    private LocalTime availableStartTime;
    private LocalTime availableEndTime;

    private Long candidateId;          // 候选人ID
    private Long jobId;                // 岗位ID
    private Integer durationMinutes;   // 面试时长
    private LocalDate earliestDate;    // 最早日期
    private LocalDate latestDate;      // 最晚日期
    private List<Long> interviewerIds; // 可选面试官
    private List<Long> roomIds;        // 可选会议室
    /** Minutes reserved before and after an interview. Defaults to 10 when omitted. */
    private Integer bufferMinutes;
    /** Candidate-preferred time window; used as an optimisation, not a hard constraint. */
    private LocalTime preferredStartTime;
    private LocalTime preferredEndTime;
    /** Maximum scheduled interviews per interviewer per day. Defaults to 5 when omitted. */
    private Integer maxInterviewsPerInterviewerPerDay;
    /** Slot search interval in minutes. Defaults to 30 when omitted. */
    private Integer slotIntervalMinutes;
}
