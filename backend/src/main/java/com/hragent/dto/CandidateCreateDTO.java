package com.hragent.dto;

import lombok.Data;

/**
 * 前端创建候选人时提交的数据
 */
@Data
public class CandidateCreateDTO {

    /**
     * 应聘岗位ID
     */
    private Long jobId;

    /**
     * 候选人姓名
     */
    private String name;

    /**
     * 手机号，可以为空
     */
    private String phone;

    /**
     * 邮箱，可以为空
     */
    private String email;

    /**
     * 简历文件地址，暂未做文件上传时可以为空
     */
    private String resumeFileUrl;

    /**
     * 简历原始文本
     */
    private String rawResumeText;
}