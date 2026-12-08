package com.hragent.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

/**
 * 招聘岗位实体类
 * 对应数据库中的 recruit_job 表
 */
@Data
@TableName("recruit_job")
public class RecruitJob {

    /**
     * 岗位ID，数据库自动递增
     */
    @TableId(type = IdType.AUTO)
    private Long id;

    /**
     * 岗位名称
     */
    private String jobTitle;

    /**
     * 岗位JD描述
     */
    private String jobDescription;

    /**
     * 必需技能，暂时使用JSON字符串保存
     */
    private String requiredSkills;

    /**
     * 加分技能，暂时使用JSON字符串保存
     */
    private String preferredSkills;

    /**
     * 创建时间
     */
    private LocalDateTime createdTime;

    /**
     * 更新时间
     */
    private LocalDateTime updatedTime;
}