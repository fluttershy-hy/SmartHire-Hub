package com.hragent.service;

import com.hragent.dto.*;
import com.hragent.entity.*;
import java.util.List;

public interface InterviewService {
    InterviewRoom createRoom(InterviewRoomRequest request);
    InterviewRoom updateRoom(Long id, InterviewRoomRequest request);
    void deleteRoom(Long id);
    List<InterviewRoom> listRooms();
    InterviewerAvailability createAvailability(InterviewerAvailabilityRequest request);
    InterviewerAvailability updateAvailability(Long id, InterviewerAvailabilityRequest request);
    void deleteAvailability(Long id);
    List<InterviewerAvailability> listAvailabilities();
    List<InterviewerAvailability> listInterviewerAvailabilities(Long interviewerId);
    InterviewSchedule createManualSchedule(ManualInterviewScheduleRequest request);
    InterviewSchedule createAutoSchedule(AutoInterviewScheduleRequest request);
    List<InterviewSchedule> listSchedules();
    InterviewSchedule getScheduleDetail(Long id);
    List<InterviewSchedule> listCandidateSchedules(Long candidateId);
    List<InterviewSchedule> listInterviewerSchedules(Long interviewerId);
    InterviewSchedule cancelSchedule(Long id);
    InterviewSchedule finishSchedule(Long id);
}
