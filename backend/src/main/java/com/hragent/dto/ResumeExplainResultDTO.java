package com.hragent.dto;

import lombok.Data;

import java.util.List;

@Data
public class ResumeExplainResultDTO {
    private Long candidateId;
    private String recommendationReason;
    private List<String> riskNotes;
    private List<String> interviewSuggestions;
}