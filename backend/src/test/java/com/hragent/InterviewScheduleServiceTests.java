package com.hragent;

import com.hragent.dto.InterviewScheduleCreateDTO;
import com.hragent.dto.InterviewAutoScheduleDTO;
import com.hragent.dto.InterviewAvailableSlotDTO;
import com.hragent.dto.InterviewerSummaryDTO;
import com.hragent.entity.Candidate;
import com.hragent.entity.InterviewerAvailability;
import com.hragent.entity.InterviewRoom;
import com.hragent.entity.InterviewSchedule;
import com.hragent.entity.RecruitJob;
import com.hragent.entity.SysUser;
import com.hragent.mapper.CandidateMapper;
import com.hragent.mapper.InterviewerAvailabilityMapper;
import com.hragent.mapper.InterviewRoomMapper;
import com.hragent.mapper.InterviewScheduleMapper;
import com.hragent.mapper.RecruitJobMapper;
import com.hragent.mapper.SysUserMapper;
import com.hragent.service.impl.InterviewScheduleServiceImpl;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.junit.jupiter.MockitoExtension;

import java.time.LocalDate;
import java.time.LocalTime;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class InterviewScheduleServiceTests {
    private com.hragent.tools.ReservationStore reservationStore() {
        var store = mock(com.hragent.tools.ReservationStore.class);
        org.mockito.Mockito.lenient().when(store.previous(any())).thenReturn(null);
        return store;
    }

    private Candidate candidate(Long jobId) {
        Candidate value = new Candidate();
        value.setJobId(jobId);
        return value;
    }


    @Test
    void createsConfirmedScheduleInsideInterviewerAvailability() {
        InterviewerAvailabilityMapper availabilityMapper = mock(InterviewerAvailabilityMapper.class);
        InterviewRoomMapper roomMapper = mock(InterviewRoomMapper.class);
        InterviewScheduleMapper scheduleMapper = mock(InterviewScheduleMapper.class);
        CandidateMapper candidateMapper = mock(CandidateMapper.class);
        RecruitJobMapper jobMapper = mock(RecruitJobMapper.class);
        SysUserMapper userMapper = mock(SysUserMapper.class);
        InterviewScheduleServiceImpl service = new InterviewScheduleServiceImpl(
                availabilityMapper, roomMapper, scheduleMapper, candidateMapper, jobMapper, userMapper, reservationStore(), mock(com.hragent.cache.RecruitmentReadCache.class)
        );

        LocalDate date = LocalDate.now().plusDays(2);
        InterviewerAvailability availability = new InterviewerAvailability();
        availability.setStartTime(LocalTime.of(9, 0));
        availability.setEndTime(LocalTime.of(12, 0));
        when(candidateMapper.selectById(1L)).thenReturn(candidate(2L));
        when(jobMapper.selectById(2L)).thenReturn(new RecruitJob());
        when(userMapper.selectById(3L)).thenReturn(new SysUser());
        when(roomMapper.selectById(4L)).thenReturn(new InterviewRoom());
        when(availabilityMapper.selectList(any())).thenReturn(List.of(availability));
        when(scheduleMapper.selectList(any())).thenReturn(List.of());
        doAnswer(invocation -> {
            invocation.<InterviewSchedule>getArgument(0).setId(12L);
            return 1;
        }).when(scheduleMapper).insert(any(InterviewSchedule.class));

        InterviewScheduleCreateDTO dto = new InterviewScheduleCreateDTO();
        dto.setCandidateId(1L);
        dto.setJobId(2L);
        dto.setInterviewerId(3L);
        dto.setRoomId(4L);
        dto.setInterviewDate(date);
        dto.setStartTime(LocalTime.of(10, 30));
        dto.setDurationMinutes(60);

        InterviewSchedule result = service.createSchedule(dto);

        assertEquals(12L, result.getId());
        assertEquals(LocalTime.of(11, 30), result.getEndTime());
        assertEquals("SCHEDULED", result.getStatus());
        ArgumentCaptor<InterviewSchedule> captor = ArgumentCaptor.forClass(InterviewSchedule.class);
        verify(scheduleMapper).insert(captor.capture());
        assertEquals(3L, captor.getValue().getInterviewerId());
        assertEquals(4L, captor.getValue().getRoomId());
    }

    @Test
    void exposesSafeInterviewerFieldsOnly() {
        InterviewerAvailabilityMapper availabilityMapper = mock(InterviewerAvailabilityMapper.class);
        InterviewRoomMapper roomMapper = mock(InterviewRoomMapper.class);
        InterviewScheduleMapper scheduleMapper = mock(InterviewScheduleMapper.class);
        CandidateMapper candidateMapper = mock(CandidateMapper.class);
        RecruitJobMapper jobMapper = mock(RecruitJobMapper.class);
        SysUserMapper userMapper = mock(SysUserMapper.class);
        InterviewScheduleServiceImpl service = new InterviewScheduleServiceImpl(
                availabilityMapper, roomMapper, scheduleMapper, candidateMapper, jobMapper, userMapper, reservationStore(), mock(com.hragent.cache.RecruitmentReadCache.class)
        );
        SysUser interviewer = new SysUser();
        interviewer.setId(3L);
        interviewer.setName("李HR");
        interviewer.setDepartment("人事部");
        interviewer.setRole("hr");
        interviewer.setPassword("must-not-leak");
        when(userMapper.selectList(any())).thenReturn(List.of(interviewer));

        List<InterviewerSummaryDTO> result = service.listInterviewers();

        assertEquals(1, result.size());
        assertEquals(3L, result.get(0).getId());
        assertEquals("李HR", result.get(0).getName());
        assertTrue(result.get(0).getRole().equals("hr"));
    }

    @Test
    void listsOnlySlotsFreeForBothInterviewerAndRoom() {
        InterviewerAvailabilityMapper availabilityMapper = mock(InterviewerAvailabilityMapper.class);
        InterviewRoomMapper roomMapper = mock(InterviewRoomMapper.class);
        InterviewScheduleMapper scheduleMapper = mock(InterviewScheduleMapper.class);
        CandidateMapper candidateMapper = mock(CandidateMapper.class);
        RecruitJobMapper jobMapper = mock(RecruitJobMapper.class);
        SysUserMapper userMapper = mock(SysUserMapper.class);
        InterviewScheduleServiceImpl service = new InterviewScheduleServiceImpl(
                availabilityMapper, roomMapper, scheduleMapper, candidateMapper, jobMapper, userMapper, reservationStore(), mock(com.hragent.cache.RecruitmentReadCache.class)
        );
        LocalDate date = LocalDate.now().plusDays(2);
        InterviewerAvailability availability = new InterviewerAvailability();
        availability.setStartTime(LocalTime.of(9, 0));
        availability.setEndTime(LocalTime.of(13, 0));
        InterviewSchedule occupiedRoom = new InterviewSchedule();
        occupiedRoom.setStartTime(LocalTime.of(9, 30));
        occupiedRoom.setEndTime(LocalTime.of(10, 30));
        occupiedRoom.setStatus("SCHEDULED");
        when(userMapper.selectById(3L)).thenReturn(new SysUser());
        when(roomMapper.selectById(4L)).thenReturn(new InterviewRoom());
        when(availabilityMapper.selectList(any())).thenReturn(List.of(availability));
        when(scheduleMapper.selectList(any())).thenReturn(List.of(occupiedRoom));

        List<InterviewAvailableSlotDTO> result = service.listAvailableSlots(3L, 4L, date, 60);

        assertFalse(result.isEmpty());
        assertEquals(LocalTime.of(11, 0), result.get(0).getStartTime());
        assertEquals(LocalTime.of(12, 0), result.get(0).getEndTime());
    }

    @Test
    void cancelsScheduleSoItNoLongerOccupiesResources() {
        InterviewerAvailabilityMapper availabilityMapper = mock(InterviewerAvailabilityMapper.class);
        InterviewRoomMapper roomMapper = mock(InterviewRoomMapper.class);
        InterviewScheduleMapper scheduleMapper = mock(InterviewScheduleMapper.class);
        CandidateMapper candidateMapper = mock(CandidateMapper.class);
        RecruitJobMapper jobMapper = mock(RecruitJobMapper.class);
        SysUserMapper userMapper = mock(SysUserMapper.class);
        InterviewScheduleServiceImpl service = new InterviewScheduleServiceImpl(
                availabilityMapper, roomMapper, scheduleMapper, candidateMapper, jobMapper, userMapper, reservationStore(), mock(com.hragent.cache.RecruitmentReadCache.class)
        );
        InterviewSchedule schedule = new InterviewSchedule();
        schedule.setId(12L);
        schedule.setStatus("SCHEDULED");
        when(scheduleMapper.selectById(12L)).thenReturn(schedule);
        when(scheduleMapper.update(any(), any(com.baomidou.mybatisplus.core.conditions.Wrapper.class))).thenReturn(1);

        InterviewSchedule result = service.cancelSchedule(12L);

        assertEquals("CANCELLED", result.getStatus());
        verify(scheduleMapper).update(any(), any(com.baomidou.mybatisplus.core.conditions.Wrapper.class));
    }

    @Test
    void autoScheduleHonorsBufferAfterAnOccupiedInterviewerSlot() {
        InterviewerAvailabilityMapper availabilityMapper = mock(InterviewerAvailabilityMapper.class);
        InterviewRoomMapper roomMapper = mock(InterviewRoomMapper.class);
        InterviewScheduleMapper scheduleMapper = mock(InterviewScheduleMapper.class);
        CandidateMapper candidateMapper = mock(CandidateMapper.class);
        RecruitJobMapper jobMapper = mock(RecruitJobMapper.class);
        SysUserMapper userMapper = mock(SysUserMapper.class);
        InterviewScheduleServiceImpl service = new InterviewScheduleServiceImpl(
                availabilityMapper, roomMapper, scheduleMapper, candidateMapper, jobMapper, userMapper, reservationStore(), mock(com.hragent.cache.RecruitmentReadCache.class)
        );
        LocalDate date = LocalDate.now().plusDays(2);
        InterviewerAvailability availability = new InterviewerAvailability();
        availability.setStartTime(LocalTime.of(9, 0));
        availability.setEndTime(LocalTime.of(13, 0));
        InterviewSchedule occupied = new InterviewSchedule();
        occupied.setCandidateId(99L);
        occupied.setInterviewerId(3L);
        occupied.setRoomId(9L);
        occupied.setStartTime(LocalTime.of(9, 0));
        occupied.setEndTime(LocalTime.of(10, 0));
        occupied.setDurationMinutes(60);
        occupied.setStatus("SCHEDULED");
        when(candidateMapper.selectById(1L)).thenReturn(candidate(2L));
        when(jobMapper.selectById(2L)).thenReturn(new RecruitJob());
        when(userMapper.selectById(3L)).thenReturn(new SysUser());
        when(roomMapper.selectById(4L)).thenReturn(new InterviewRoom());
        when(availabilityMapper.selectList(any())).thenReturn(List.of(availability));
        when(scheduleMapper.selectList(any())).thenReturn(List.of(occupied));

        InterviewAutoScheduleDTO dto = autoScheduleRequest(date, List.of(3L), List.of(4L));
        InterviewSchedule result = service.autoSchedule(dto);

        assertEquals(LocalTime.of(10, 30), result.getStartTime());
        assertEquals(LocalTime.of(11, 30), result.getEndTime());
    }

    @Test
    void autoScheduleUsesCandidatePreferredTimeWhenItIsFeasible() {
        InterviewerAvailabilityMapper availabilityMapper = mock(InterviewerAvailabilityMapper.class);
        InterviewRoomMapper roomMapper = mock(InterviewRoomMapper.class);
        InterviewScheduleMapper scheduleMapper = mock(InterviewScheduleMapper.class);
        CandidateMapper candidateMapper = mock(CandidateMapper.class);
        RecruitJobMapper jobMapper = mock(RecruitJobMapper.class);
        SysUserMapper userMapper = mock(SysUserMapper.class);
        InterviewScheduleServiceImpl service = new InterviewScheduleServiceImpl(
                availabilityMapper, roomMapper, scheduleMapper, candidateMapper, jobMapper, userMapper, reservationStore(), mock(com.hragent.cache.RecruitmentReadCache.class)
        );
        LocalDate date = LocalDate.now().plusDays(2);
        InterviewerAvailability availability = new InterviewerAvailability();
        availability.setStartTime(LocalTime.of(9, 0));
        availability.setEndTime(LocalTime.of(15, 0));
        when(candidateMapper.selectById(1L)).thenReturn(candidate(2L));
        when(jobMapper.selectById(2L)).thenReturn(new RecruitJob());
        when(userMapper.selectById(3L)).thenReturn(new SysUser());
        when(roomMapper.selectById(4L)).thenReturn(new InterviewRoom());
        when(availabilityMapper.selectList(any())).thenReturn(List.of(availability));
        when(scheduleMapper.selectList(any())).thenReturn(List.of());

        InterviewAutoScheduleDTO dto = autoScheduleRequest(date, List.of(3L), List.of(4L));
        dto.setPreferredStartTime(LocalTime.of(11, 0));
        dto.setPreferredEndTime(LocalTime.of(11, 0));
        InterviewSchedule result = service.autoSchedule(dto);

        assertEquals(LocalTime.of(11, 0), result.getStartTime());
    }

    @Test
    void autoScheduleSkipsInterviewerAtDailyLimit() {
        InterviewerAvailabilityMapper availabilityMapper = mock(InterviewerAvailabilityMapper.class);
        InterviewRoomMapper roomMapper = mock(InterviewRoomMapper.class);
        InterviewScheduleMapper scheduleMapper = mock(InterviewScheduleMapper.class);
        CandidateMapper candidateMapper = mock(CandidateMapper.class);
        RecruitJobMapper jobMapper = mock(RecruitJobMapper.class);
        SysUserMapper userMapper = mock(SysUserMapper.class);
        InterviewScheduleServiceImpl service = new InterviewScheduleServiceImpl(
                availabilityMapper, roomMapper, scheduleMapper, candidateMapper, jobMapper, userMapper, reservationStore(), mock(com.hragent.cache.RecruitmentReadCache.class)
        );
        LocalDate date = LocalDate.now().plusDays(2);
        InterviewerAvailability availability = new InterviewerAvailability();
        availability.setStartTime(LocalTime.of(9, 0));
        availability.setEndTime(LocalTime.of(15, 0));
        List<InterviewSchedule> fullyBooked = new java.util.ArrayList<>();
        for (int index = 0; index < 5; index++) {
            InterviewSchedule scheduled = new InterviewSchedule();
            scheduled.setCandidateId(100L + index);
            scheduled.setInterviewerId(3L);
            scheduled.setRoomId(100L + index);
            scheduled.setStartTime(LocalTime.of(9 + index, 0));
            scheduled.setEndTime(LocalTime.of(9 + index, 30));
            scheduled.setDurationMinutes(30);
            scheduled.setStatus("SCHEDULED");
            fullyBooked.add(scheduled);
        }
        when(candidateMapper.selectById(1L)).thenReturn(candidate(2L));
        when(jobMapper.selectById(2L)).thenReturn(new RecruitJob());
        when(userMapper.selectById(3L)).thenReturn(new SysUser());
        when(userMapper.selectById(4L)).thenReturn(new SysUser());
        when(roomMapper.selectById(5L)).thenReturn(new InterviewRoom());
        when(availabilityMapper.selectList(any())).thenReturn(List.of(availability));
        when(scheduleMapper.selectList(any())).thenReturn(fullyBooked);

        InterviewAutoScheduleDTO dto = autoScheduleRequest(date, List.of(3L, 4L), List.of(5L));
        dto.setMaxInterviewsPerInterviewerPerDay(5);
        InterviewSchedule result = service.autoSchedule(dto);

        assertEquals(4L, result.getInterviewerId());
    }

    private InterviewAutoScheduleDTO autoScheduleRequest(LocalDate date, List<Long> interviewerIds, List<Long> roomIds) {
        InterviewAutoScheduleDTO dto = new InterviewAutoScheduleDTO();
        dto.setCandidateId(1L);
        dto.setJobId(2L);
        dto.setDurationMinutes(60);
        dto.setEarliestDate(date);
        dto.setLatestDate(date);
        dto.setInterviewerIds(interviewerIds);
        dto.setRoomIds(roomIds);
        return dto;
    }
}
