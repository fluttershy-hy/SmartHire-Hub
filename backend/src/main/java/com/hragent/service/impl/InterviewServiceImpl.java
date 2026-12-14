package com.hragent.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.hragent.dto.AutoInterviewScheduleRequest;
import com.hragent.dto.InterviewRoomRequest;
import com.hragent.dto.InterviewerAvailabilityRequest;
import com.hragent.dto.ManualInterviewScheduleRequest;
import com.hragent.entity.Candidate;
import com.hragent.entity.InterviewRoom;
import com.hragent.entity.InterviewSchedule;
import com.hragent.entity.InterviewerAvailability;
import com.hragent.entity.SysUser;
import com.hragent.exception.BusinessException;
import com.hragent.mapper.CandidateMapper;
import com.hragent.mapper.InterviewRoomMapper;
import com.hragent.mapper.InterviewScheduleMapper;
import com.hragent.mapper.InterviewerAvailabilityMapper;
import com.hragent.mapper.SysUserMapper;
import com.hragent.service.InterviewService;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Duration;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.List;

@Service
@RequiredArgsConstructor
public class InterviewServiceImpl implements InterviewService {

    private static final String SCHEDULED = "SCHEDULED";
    private static final String FINISHED = "FINISHED";

    private final com.hragent.service.InterviewScheduleService scheduling;
    private final InterviewRoomMapper roomMapper;
    private final InterviewerAvailabilityMapper availabilityMapper;
    private final InterviewScheduleMapper scheduleMapper;
    private final CandidateMapper candidateMapper;
    private final SysUserMapper sysUserMapper;

    @Override
    public InterviewRoom createRoom(InterviewRoomRequest request) {
        validateRoom(request);
        Long count = roomMapper.selectCount(new LambdaQueryWrapper<InterviewRoom>()
                .eq(InterviewRoom::getRoomName, request.getRoomName().trim()));
        if (count > 0) throw new BusinessException("会议室名称已存在");

        InterviewRoom room = new InterviewRoom();
        room.setRoomName(request.getRoomName().trim());
        roomMapper.insert(room);
        return room;
    }

    @Override
    public InterviewRoom updateRoom(Long id, InterviewRoomRequest request) {
        validateRoom(request);
        InterviewRoom room = requireRoom(id);
        Long count = roomMapper.selectCount(new LambdaQueryWrapper<InterviewRoom>()
                .eq(InterviewRoom::getRoomName, request.getRoomName().trim())
                .ne(InterviewRoom::getId, id));
        if (count > 0) throw new BusinessException("会议室名称已存在");

        room.setRoomName(request.getRoomName().trim());
        roomMapper.updateById(room);
        return room;
    }

    @Override
    public void deleteRoom(Long id) {
        requireRoom(id);
        Long usingCount = scheduleMapper.selectCount(new LambdaQueryWrapper<InterviewSchedule>()
                .eq(InterviewSchedule::getRoomId, id)
                .eq(InterviewSchedule::getStatus, SCHEDULED));
        if (usingCount > 0) throw new BusinessException("会议室存在未完成面试，不能删除");
        roomMapper.deleteById(id);
    }

    @Override
    public List<InterviewRoom> listRooms() {
        return roomMapper.selectList(new LambdaQueryWrapper<InterviewRoom>()
                .orderByAsc(InterviewRoom::getId));
    }

    @Override
    public InterviewerAvailability createAvailability(InterviewerAvailabilityRequest request) {
        validateAvailability(request, null);
        InterviewerAvailability availability = new InterviewerAvailability();
        copyAvailability(request, availability);
        availabilityMapper.insert(availability);
        return availability;
    }

    @Override
    public InterviewerAvailability updateAvailability(Long id, InterviewerAvailabilityRequest request) {
        InterviewerAvailability availability = requireAvailability(id);
        validateAvailability(request, id);
        copyAvailability(request, availability);
        availabilityMapper.updateById(availability);
        return availability;
    }

    @Override
    public void deleteAvailability(Long id) {
        requireAvailability(id);
        availabilityMapper.deleteById(id);
    }

    @Override
    public List<InterviewerAvailability> listAvailabilities() {
        return availabilityMapper.selectList(new LambdaQueryWrapper<InterviewerAvailability>()
                .orderByAsc(InterviewerAvailability::getAvailableDate)
                .orderByAsc(InterviewerAvailability::getStartTime));
    }

    @Override
    public List<InterviewerAvailability> listInterviewerAvailabilities(Long interviewerId) {
        requireInterviewer(interviewerId);
        return availabilityMapper.selectList(new LambdaQueryWrapper<InterviewerAvailability>()
                .eq(InterviewerAvailability::getInterviewerId, interviewerId)
                .orderByAsc(InterviewerAvailability::getAvailableDate)
                .orderByAsc(InterviewerAvailability::getStartTime));
    }

    @Override
    public InterviewSchedule createManualSchedule(ManualInterviewScheduleRequest request) {
        validateManualRequest(request);
        Candidate candidate = requireCandidate(request.getCandidateId());
        com.hragent.dto.InterviewScheduleCreateDTO dto = new com.hragent.dto.InterviewScheduleCreateDTO();
        dto.setCandidateId(candidate.getId());
        dto.setJobId(candidate.getJobId());
        dto.setInterviewerId(request.getInterviewerId());
        dto.setRoomId(request.getRoomId());
        dto.setInterviewDate(request.getInterviewDate());
        dto.setStartTime(request.getStartTime());
        dto.setDurationMinutes((int)Duration.between(request.getStartTime(), request.getEndTime()).toMinutes());
        dto.setIdempotencyKey(request.getIdempotencyKey());
        return scheduling.createSchedule(dto);
    }

    @Override
    public InterviewSchedule createAutoSchedule(AutoInterviewScheduleRequest request) {
        validateAutoRequest(request);
        Candidate candidate = requireCandidate(request.getCandidateId());
        com.hragent.dto.InterviewAutoScheduleDTO dto = new com.hragent.dto.InterviewAutoScheduleDTO();
        dto.setCandidateId(candidate.getId());
        dto.setJobId(candidate.getJobId());
        dto.setInterviewerIds(List.of(request.getInterviewerId()));
        dto.setRoomIds(listRooms().stream().map(InterviewRoom::getId).toList());
        dto.setDurationMinutes(request.getDurationMinutes());
        dto.setEarliestDate(request.getEarliestDate());
        dto.setLatestDate(request.getLatestDate());
        dto.setAvailableStartTime(request.getCandidateAvailableStartTime());
        dto.setAvailableEndTime(request.getCandidateAvailableEndTime());
        dto.setIdempotencyKey(request.getIdempotencyKey());
        return scheduling.autoSchedule(dto);
    }

    @Override
    public List<InterviewSchedule> listSchedules() {
        return scheduleMapper.selectList(new LambdaQueryWrapper<InterviewSchedule>()
                .orderByAsc(InterviewSchedule::getInterviewDate)
                .orderByAsc(InterviewSchedule::getStartTime));
    }

    @Override
    public InterviewSchedule getScheduleDetail(Long id) { return requireSchedule(id); }

    @Override
    public List<InterviewSchedule> listCandidateSchedules(Long candidateId) {
        requireCandidate(candidateId);
        return scheduleMapper.selectList(new LambdaQueryWrapper<InterviewSchedule>()
                .eq(InterviewSchedule::getCandidateId, candidateId)
                .orderByAsc(InterviewSchedule::getInterviewDate)
                .orderByAsc(InterviewSchedule::getStartTime));
    }

    @Override
    public List<InterviewSchedule> listInterviewerSchedules(Long interviewerId) {
        requireInterviewer(interviewerId);
        return scheduleMapper.selectList(new LambdaQueryWrapper<InterviewSchedule>()
                .eq(InterviewSchedule::getInterviewerId, interviewerId)
                .orderByAsc(InterviewSchedule::getInterviewDate)
                .orderByAsc(InterviewSchedule::getStartTime));
    }

    @Override
    public InterviewSchedule cancelSchedule(Long id) {
        return scheduling.cancelSchedule(id);
    }

    @Override
    public InterviewSchedule finishSchedule(Long id) {
        InterviewSchedule schedule = requireSchedule(id);
        if (!SCHEDULED.equals(schedule.getStatus())) throw new BusinessException("只有已安排的面试可以标记完成");
        int updated = scheduleMapper.update(null, new com.baomidou.mybatisplus.core.conditions.update.UpdateWrapper<InterviewSchedule>()
                .eq("id", id).eq("status", SCHEDULED).set("status", FINISHED));
        if (updated != 1) throw new BusinessException("排期状态已变更");
        schedule.setStatus(FINISHED);
        return schedule;
    }

    private void validateRoom(InterviewRoomRequest request) {
        if (request == null || request.getRoomName() == null || request.getRoomName().trim().isEmpty())
            throw new BusinessException("会议室名称不能为空");
    }

    private void validateAvailability(InterviewerAvailabilityRequest request, Long excludeId) {
        if (request == null || request.getInterviewerId() == null || request.getAvailableDate() == null
                || request.getStartTime() == null || request.getEndTime() == null)
            throw new BusinessException("面试官和可用时间不能为空");
        requireInterviewer(request.getInterviewerId());
        if (!request.getStartTime().isBefore(request.getEndTime()))
            throw new BusinessException("开始时间必须早于结束时间");
        if (request.getAvailableDate().isBefore(LocalDate.now()))
            throw new BusinessException("可用日期不能早于今天");

        LambdaQueryWrapper<InterviewerAvailability> wrapper = new LambdaQueryWrapper<InterviewerAvailability>()
                .eq(InterviewerAvailability::getInterviewerId, request.getInterviewerId())
                .eq(InterviewerAvailability::getAvailableDate, request.getAvailableDate())
                .lt(InterviewerAvailability::getStartTime, request.getEndTime())
                .gt(InterviewerAvailability::getEndTime, request.getStartTime());
        if (excludeId != null) wrapper.ne(InterviewerAvailability::getId, excludeId);
        if (availabilityMapper.selectCount(wrapper) > 0)
            throw new BusinessException("该面试官的可用时间与已有记录重叠");
    }

    private void validateManualRequest(ManualInterviewScheduleRequest request) {
        if (request == null || request.getCandidateId() == null || request.getInterviewerId() == null
                || request.getRoomId() == null || request.getInterviewDate() == null
                || request.getStartTime() == null || request.getEndTime() == null)
            throw new BusinessException("面试安排参数不完整");
        if (!request.getStartTime().isBefore(request.getEndTime()))
            throw new BusinessException("面试开始时间必须早于结束时间");
        if (request.getInterviewDate().isBefore(LocalDate.now()))
            throw new BusinessException("面试日期不能早于今天");
    }

    private void validateAutoRequest(AutoInterviewScheduleRequest request) {
        if (request == null || request.getCandidateId() == null || request.getInterviewerId() == null
                || request.getDurationMinutes() == null || request.getEarliestDate() == null
                || request.getLatestDate() == null)
            throw new BusinessException("自动排期参数不完整");
        if (request.getDurationMinutes() <= 0 || request.getDurationMinutes() > 480)
            throw new BusinessException("面试时长必须在1到480分钟之间");
        if (request.getEarliestDate().isBefore(LocalDate.now()))
            throw new BusinessException("最早面试日期不能早于今天");
        if (request.getLatestDate().isBefore(request.getEarliestDate()))
            throw new BusinessException("最晚面试日期不能早于最早面试日期");
        LocalTime start = request.getCandidateAvailableStartTime();
        LocalTime end = request.getCandidateAvailableEndTime();
        if ((start == null) != (end == null))
            throw new BusinessException("候选人可用开始和结束时间必须同时填写");
        if (start != null && !start.isBefore(end))
            throw new BusinessException("候选人可用开始时间必须早于结束时间");
    }

    private void copyAvailability(InterviewerAvailabilityRequest request, InterviewerAvailability availability) {
        availability.setInterviewerId(request.getInterviewerId());
        availability.setAvailableDate(request.getAvailableDate());
        availability.setStartTime(request.getStartTime());
        availability.setEndTime(request.getEndTime());
    }

    private Candidate requireCandidate(Long id) {
        Candidate candidate = candidateMapper.selectById(id);
        if (candidate == null) throw new BusinessException("候选人不存在");
        return candidate;
    }

    private SysUser requireInterviewer(Long id) {
        SysUser user = sysUserMapper.selectById(id);
        if (user == null) throw new BusinessException("面试官不存在");
        String role = user.getRole();
        if (!"hr".equalsIgnoreCase(role) && !"manager".equalsIgnoreCase(role)
                && !"admin".equalsIgnoreCase(role))
            throw new BusinessException("该用户没有面试官权限");
        return user;
    }

    private InterviewRoom requireRoom(Long id) {
        InterviewRoom room = roomMapper.selectById(id);
        if (room == null) throw new BusinessException("会议室不存在");
        return room;
    }

    private InterviewerAvailability requireAvailability(Long id) {
        InterviewerAvailability availability = availabilityMapper.selectById(id);
        if (availability == null) throw new BusinessException("面试官可用时间记录不存在");
        return availability;
    }

    private InterviewSchedule requireSchedule(Long id) {
        InterviewSchedule schedule = scheduleMapper.selectById(id);
        if (schedule == null) throw new BusinessException("面试安排不存在");
        return schedule;
    }

}
