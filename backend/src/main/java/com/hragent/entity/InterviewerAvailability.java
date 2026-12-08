package com.hragent.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;

@Data
@TableName("interviewer_availability")
public class InterviewerAvailability {
    @TableId(type = IdType.AUTO)
    private Long id;
    private Long interviewerId;
    private LocalDate availableDate;
    private LocalTime startTime;
    private LocalTime endTime;
    private LocalDateTime createdTime;
    private LocalDateTime updatedTime;
}