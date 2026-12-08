package com.hragent.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

/**
 * 候选人基础信息实体类
 * 对应数据库中的 candidate 表
 */
@Data
@TableName("candidate")
public class Candidate {

    /**
     * 候选人ID
     */
    @TableId(type = IdType.AUTO)
    private Long id;

    /**
     * 候选人姓名
     */
    private String name;

    /**
     * 手机号
     */
    private String phone;

    /**
     * 邮箱
     */
    private String email;

    /**
     * 应聘岗位ID
     */
    private Long jobId;

    /**
     * 简历文件保存地址
     */
    private String resumeFileUrl;

    /**
     * 简历原始文本
     */
    private String rawResumeText;

    /**
     * 创建时间
     */
    private LocalDateTime createdTime;

    /**
     * 更新时间
     */
    private LocalDateTime updatedTime;
}