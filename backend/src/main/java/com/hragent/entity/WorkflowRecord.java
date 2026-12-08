package com.hragent.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

@Data
@TableName("workflow_record")
public class WorkflowRecord {

    @TableId(type = IdType.AUTO)
    private Long id;

    private Long workflowId;

    private Long approverId;

    private String result;

    private String comment;

    private LocalDateTime createTime;
}