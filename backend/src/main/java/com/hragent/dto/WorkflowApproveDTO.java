package com.hragent.dto;

import lombok.Data;

@Data
public class WorkflowApproveDTO {

    private Long workflowId;

    private Long approverId;

    private String result;

    private String comment;
}