package com.hragent.dto;

import lombok.Data;

/** Safe interviewer data exposed to the scheduling UI. */
@Data
public class InterviewerSummaryDTO {
    private Long id;
    private String name;
    private String department;
    private String role;
}
