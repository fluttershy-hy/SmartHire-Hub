package com.hragent.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

/**
 * 简历推荐理由实体类
 * 保存 Agent 根据后端评分生成的解释
 */
@Data
@TableName("resume_recommendation")
public class ResumeRecommendation {

    /**
     * 推荐理由记录ID
     */
    @TableId(type = IdType.AUTO)
    private Long id;

    /**
     * 候选人ID
     */
    private Long candidateId;

    /**
     * 岗位ID
     */
    private Long jobId;

    /**
     * 推荐理由
     */
    private String recommendationReason;

    /**
     * 风险提示JSON字符串
     */
    private String riskNotesJson;

    /**
     * 面试建议JSON字符串
     */
    private String interviewSuggestionsJson;

    /**
     * 创建时间
     */
    private LocalDateTime createdTime;

    /**
     * 更新时间
     */
    private LocalDateTime updatedTime;
}