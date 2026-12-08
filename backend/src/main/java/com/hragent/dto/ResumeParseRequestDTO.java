package com.hragent.dto;

import lombok.Data;

/**
 * 后端调用简历解析 Agent 时发送的请求
 */
@Data
public class ResumeParseRequestDTO {

    /**
     * 岗位ID
     */
    private Long jobId;

    /**
     * 候选人ID
     */
    private Long candidateId;

    /**
     * 岗位名称
     */
    private String jobTitle;

    /**
     * 岗位JD文本
     */
    private String jobDescription;

    /**
     * 简历原始文本
     */
    private String resumeText;
}