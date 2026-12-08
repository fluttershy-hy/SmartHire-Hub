package com.hragent.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

/**
 * 简历评分结果实体类
 * 分数必须由后端评分模块生成
 */
@Data
@TableName("resume_score")
public class ResumeScore {

    /**
     * 评分记录ID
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
     * 技能匹配分
     */
    private Double skillScore;

    /**
     * 项目相关度得分
     */
    private Double projectScore;

    /**
     * 实习和实践经历得分
     */
    private Double experienceScore;

    /**
     * 教育背景得分
     */
    private Double educationScore;

    /**
     * 加分项得分
     */
    private Double bonusScore;

    /**
     * 扣分项得分
     */
    private Double deductionScore;

    /**
     * 最终总分
     */
    private Double finalScore;

    /**
     * 初筛状态
     *
     * RECOMMENDED：推荐进入面试
     * PENDING_REVIEW：建议人工复核
     * NOT_RECOMMENDED：暂不推荐
     */
    private String screeningStatus;

    /**
     * 创建时间
     */
    private LocalDateTime createdTime;

    /**
     * 更新时间
     */
    private LocalDateTime updatedTime;
}