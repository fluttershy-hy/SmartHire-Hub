package com.hragent.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

@Data
@TableName("resume_info")
public class ResumeInfo {

    @TableId(type = IdType.AUTO)
    private Long id;

    private Long jobId;

    private String candidateName;

    private String resumeText;

    private Double score;

    private String skills;

    private String recommendation;

    private LocalDateTime createTime;
}
