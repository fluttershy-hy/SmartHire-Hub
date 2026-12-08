package com.hragent.dto;

import lombok.Data;

@Data
public class CandidateEvaluationListDTO {
    private Long candidateId;        // 候选人ID
    private String candidateName;    // 候选人姓名
    private String phone;            // 手机号
    private String email;            // 邮箱
    private Long jobId;              // 岗位ID
    private String jobTitle;         // 岗位名称
    private Double finalScore;       // 最终得分
    private String screeningStatus;  // 初筛状态
    private Double skillScore;       // 技能分
    private Double projectScore;     // 项目分
    private Double experienceScore;  // 实践经历分
    private Double educationScore;   // 教育分
    private String recommendationSummary; // 推荐理由摘要
}