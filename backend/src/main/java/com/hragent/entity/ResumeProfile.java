package com.hragent.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

/**
 * 简历结构化信息实体类
 * 保存 Agent 对简历的解析结果
 */
@Data
@TableName("resume_profile")
public class ResumeProfile {

    /**
     * 结构化简历记录ID
     */
    @TableId(type = IdType.AUTO)
    private Long id;

    /**
     * 对应的候选人ID
     */
    private Long candidateId;

    /**
     * 教育经历JSON字符串
     */
    private String educationJson;

    /**
     * 技能信息JSON字符串
     */
    private String skillsJson;

    /**
     * 项目经历JSON字符串
     */
    private String projectsJson;

    /**
     * 实习经历JSON字符串
     */
    private String internshipsJson;

    /**
     * 证书信息JSON字符串
     */
    private String certificatesJson;

    /**
     * 奖项信息JSON字符串
     */
    private String awardsJson;

    /**
     * 与岗位JD相关的证据JSON字符串
     */
    private String jdRelatedEvidenceJson;

    /**
     * 创建时间
     */
    private LocalDateTime createdTime;

    /**
     * 更新时间
     */
    private LocalDateTime updatedTime;
}