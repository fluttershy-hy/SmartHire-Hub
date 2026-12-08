package com.hragent.dto;

import lombok.Data;

@Data
public class ResumeExplainRequestDTO {
    private Long candidateId;
    private String candidateName;
    private String jobTitle;
    private StructuredResume structuredResume;
    private ScoreResult scoreResult;

    @Data
    public static class StructuredResume {
        private Object education;
        private Object skills;
        private Object projects;
        private Object internships;
        private Object certificates;
        private Object awards;
    }

    @Data
    public static class ScoreResult {
        private Double skillScore;
        private Double projectScore;
        private Double experienceScore;
        private Double educationScore;
        private Double bonusScore;
        private Double deductionScore;
        private Double finalScore;
        private String screeningStatus;
    }
}
