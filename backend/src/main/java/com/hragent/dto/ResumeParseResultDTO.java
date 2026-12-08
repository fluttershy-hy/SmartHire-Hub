package com.hragent.dto;

import lombok.Data;

import java.util.List;

/**
 * 简历解析 Agent 返回的结构化结果
 *
 * 注意：
 * Agent 不允许返回 finalScore、rank、passed 等最终判断字段。
 */
@Data
public class ResumeParseResultDTO {

    /**
     * 候选人ID
     * Agent 必须原样返回，不能自行修改
     */
    private Long candidateId;

    /**
     * Agent 从简历中识别出的候选人姓名
     */
    private String candidateName;

    /**
     * 联系方式
     */
    private Contact contact;

    /**
     * 教育经历
     */
    private List<EducationItem> education;

    /**
     * 技能列表
     */
    private List<SkillItem> skills;

    /**
     * 项目经历
     */
    private List<ProjectItem> projects;

    /**
     * 实习经历
     */
    private List<InternshipItem> internships;

    /**
     * 证书
     */
    private List<String> certificates;

    /**
     * 奖项
     */
    private List<String> awards;

    /**
     * 与岗位JD相关的证据
     */
    private List<String> jdRelatedEvidence;

    /**
     * 联系方式结构
     */
    @Data
    public static class Contact {

        private String phone;

        private String email;
    }

    /**
     * 教育经历结构
     */
    @Data
    public static class EducationItem {

        private String school;

        private String major;

        private String degree;

        /**
         * 暂时用字符串，例如 2023-09
         */
        private String startDate;

        /**
         * 暂时用字符串，例如 2027-06
         */
        private String endDate;
    }

    /**
     * 技能结构
     */
    @Data
    public static class SkillItem {

        /**
         * 技能名称，例如 Java
         */
        private String name;

        /**
         * 技能类型，例如 backend、database
         */
        private String type;

        /**
         * Agent 从简历中找到的证据
         */
        private String evidence;
    }

    /**
     * 项目经历结构
     */
    @Data
    public static class ProjectItem {

        private String name;

        private String description;

        /**
         * 项目使用的技术，例如 Spring Boot、Vue、MySQL
         */
        private List<String> technologies;

        /**
         * 候选人在项目中承担的工作
         */
        private List<String> responsibilities;

        /**
         * 简历原文证据
         */
        private String evidence;
    }

    /**
     * 实习经历结构
     */
    @Data
    public static class InternshipItem {

        private String company;

        private String position;

        private String description;
    }
}