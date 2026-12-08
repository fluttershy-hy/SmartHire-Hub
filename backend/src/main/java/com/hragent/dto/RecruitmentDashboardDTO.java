package com.hragent.dto;

import lombok.Data;
import java.util.Map;

@Data
public class RecruitmentDashboardDTO {
    private Long jobCount;
    private Long candidateCount;
    private Long recommendedCount;
    private Long pendingReviewCount;
    private Long notRecommendedCount;
    private Long interviewCount;
    private Double averageScore;
    private Map<String, Long> scoreDistribution;
}