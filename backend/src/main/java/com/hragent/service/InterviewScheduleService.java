package com.hragent.service;

import com.hragent.dto.InterviewAutoScheduleDTO;
import com.hragent.dto.InterviewScheduleCreateDTO;
import com.hragent.dto.InterviewRoomCreateDTO;
import com.hragent.dto.InterviewerSummaryDTO;
import com.hragent.dto.InterviewerAvailabilityCreateDTO;
import com.hragent.dto.InterviewAvailableSlotDTO;
import com.hragent.entity.InterviewRoom;
import com.hragent.entity.InterviewSchedule;
import com.hragent.entity.InterviewerAvailability;

import java.time.LocalDate;
import java.util.List;

public interface InterviewScheduleService {
    InterviewerAvailability createAvailability(InterviewerAvailabilityCreateDTO dto);

    InterviewRoom createRoom(InterviewRoomCreateDTO dto);

    List<InterviewRoom> listRooms();

    List<InterviewerSummaryDTO> listInterviewers();

    List<InterviewerAvailability> listAvailability(Long interviewerId, LocalDate availableDate);

    List<InterviewAvailableSlotDTO> listAvailableSlots(Long interviewerId, Long roomId,
                                                        LocalDate interviewDate, Integer durationMinutes);

    InterviewSchedule createSchedule(InterviewScheduleCreateDTO dto);

    InterviewSchedule autoSchedule(InterviewAutoScheduleDTO dto);

    List<InterviewSchedule> listByCandidateId(Long candidateId);

    List<InterviewSchedule> listByInterviewerId(Long interviewerId);

    List<InterviewSchedule> listByJobId(Long jobId);

    List<InterviewSchedule> listByDate(LocalDate interviewDate);

    InterviewSchedule cancelSchedule(Long scheduleId);
}
