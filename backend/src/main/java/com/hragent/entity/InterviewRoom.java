package com.hragent.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

@Data
@TableName("interview_room")
public class InterviewRoom {
    @TableId(type = IdType.AUTO)
    private Long id;
    private String roomName;
    private LocalDateTime createdTime;
    private LocalDateTime updatedTime;
}