package com.hragent.dto;

import lombok.Data;

@Data
public class RecruitCreateDTO {

    /**
     * 岗位名称
     */
    private String jobTitle;

    /**
     * 岗位详细描述
     */
    private String jobDescription;

    /**
     * 必需技能，前端暂时传 JSON 字符串
     */
    private String requiredSkills;

    /**
     * 加分技能，前端暂时传 JSON 字符串
     */
    private String preferredSkills;
}