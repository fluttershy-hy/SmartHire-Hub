package com.hragent.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;

@Data
@TableName("interview_schedule")
public class InterviewSchedule {
    @TableId(type = IdType.AUTO)
    private Long id;
    private Long candidateId;
    private Long jobId;
    private Long interviewerId;
    private Long roomId;
    private LocalDate interviewDate;
    private LocalTime startTime;
    private LocalTime endTime;
    private Integer durationMinutes;
    private String status;
    private LocalDateTime createdTime;
    private LocalDateTime updatedTime;
}