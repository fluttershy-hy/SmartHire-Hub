package com.hragent.dto;

import com.hragent.entity.*;
import lombok.Data;

@Data
public class CandidateEvaluationDetailDTO {
    private Candidate candidate;                    // 候选人基础信息
    private RecruitJob job;                         // 应聘岗位
    private ResumeProfile resumeProfile;            // Agent结构化简历
    private ResumeScore resumeScore;                // 后端评分结果
    private ResumeRecommendation recommendation;    // Agent推荐理由
}