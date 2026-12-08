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
import java.util.Comparator;
import java.util.List;

@Service
@RequiredArgsConstructor
public class InterviewServiceImpl implements InterviewService {

    private static final String SCHEDULED = "SCHEDULED";
    private static final String CANCELED = "CANCELED";
    private static final String FINISHED = "FINISHED";
    private static final int SLOT_STEP_MINUTES = 30;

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
    @Transactional
    public InterviewSchedule createManualSchedule(ManualInterviewScheduleRequest request) {
        validateManualRequest(request);
        Candidate candidate = requireCandidate(request.getCandidateId());
        requireInterviewer(request.getInterviewerId());
        requireRoom(request.getRoomId());
        ensureNoConflict(request.getCandidateId(), request.getInterviewerId(), request.getRoomId(),
                request.getInterviewDate(), request.getStartTime(), request.getEndTime());

        InterviewSchedule schedule = new InterviewSchedule();
        schedule.setCandidateId(candidate.getId());
        schedule.setJobId(candidate.getJobId());
        schedule.setInterviewerId(request.getInterviewerId());
        schedule.setRoomId(request.getRoomId());
        schedule.setInterviewDate(request.getInterviewDate());
        schedule.setStartTime(request.getStartTime());
        schedule.setEndTime(request.getEndTime());
        schedule.setDurationMinutes((int) Duration.between(request.getStartTime(), request.getEndTime()).toMinutes());
        schedule.setStatus(SCHEDULED);
        scheduleMapper.insert(schedule);
        return schedule;
    }

    @Override
    @Transactional
    public InterviewSchedule createAutoSchedule(AutoInterviewScheduleRequest request) {
        validateAutoRequest(request);
        Candidate candidate = requireCandidate(request.getCandidateId());
        requireInterviewer(request.getInterviewerId());

        LocalTime candidateStart = request.getCandidateAvailableStartTime() == null
                ? LocalTime.of(9, 0) : request.getCandidateAvailableStartTime();
        LocalTime candidateEnd = request.getCandidateAvailableEndTime() == null
                ? LocalTime.of(18, 0) : request.getCandidateAvailableEndTime();

        List<InterviewerAvailability> availabilities = availabilityMapper.selectList(
                new LambdaQueryWrapper<InterviewerAvailability>()
                        .eq(InterviewerAvailability::getInterviewerId, request.getInterviewerId())
                        .ge(InterviewerAvailability::getAvailableDate, request.getEarliestDate())
                        .le(InterviewerAvailability::getAvailableDate, request.getLatestDate()));
        availabilities.sort(Comparator.comparing(InterviewerAvailability::getAvailableDate)
                .thenComparing(InterviewerAvailability::getStartTime));

        List<InterviewRoom> rooms = listRooms();
        if (rooms.isEmpty()) throw new BusinessException("没有可用会议室");

        /*
         * 学校禁飞区：面试排期约束满足算法。
         * 必须本人逐行理解：求时间交集、枚举候选时间、检查三类冲突、选择最早可行解。
         */
        for (InterviewerAvailability availability : availabilities) {
            LocalTime intersectionStart = maxTime(availability.getStartTime(), candidateStart);
            LocalTime intersectionEnd = minTime(availability.getEndTime(), candidateEnd);
            LocalTime slotStart = intersectionStart;
            LocalTime slotEnd = slotStart.plusMinutes(request.getDurationMinutes());

            while (!slotEnd.isAfter(intersectionEnd)) {
                boolean peopleFree = !hasCandidateConflict(candidate.getId(), availability.getAvailableDate(), slotStart, slotEnd)
                        && !hasInterviewerConflict(request.getInterviewerId(), availability.getAvailableDate(), slotStart, slotEnd);
                if (peopleFree) {
                    for (InterviewRoom room : rooms) {
                        if (!hasRoomConflict(room.getId(), availability.getAvailableDate(), slotStart, slotEnd)) {
                            InterviewSchedule schedule = new InterviewSchedule();
                            schedule.setCandidateId(candidate.getId());
                            schedule.setJobId(candidate.getJobId());
                            schedule.setInterviewerId(request.getInterviewerId());
                            schedule.setRoomId(room.getId());
                            schedule.setInterviewDate(availability.getAvailableDate());
                            schedule.setStartTime(slotStart);
                            schedule.setEndTime(slotEnd);
                            schedule.setDurationMinutes(request.getDurationMinutes());
                            schedule.setStatus(SCHEDULED);
                            scheduleMapper.insert(schedule);
                            return schedule;
                        }
                    }
                }
                slotStart = slotStart.plusMinutes(SLOT_STEP_MINUTES);
                slotEnd = slotStart.plusMinutes(request.getDurationMinutes());
            }
        }
        throw new BusinessException("指定日期范围内没有满足约束的面试时间");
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
        InterviewSchedule schedule = requireSchedule(id);
        if (!SCHEDULED.equals(schedule.getStatus())) throw new BusinessException("只有已安排的面试可以取消");
        schedule.setStatus(CANCELED);
        scheduleMapper.updateById(schedule);
        return schedule;
    }

    @Override
    public InterviewSchedule finishSchedule(Long id) {
        InterviewSchedule schedule = requireSchedule(id);
        if (!SCHEDULED.equals(schedule.getStatus())) throw new BusinessException("只有已安排的面试可以标记完成");
        schedule.setStatus(FINISHED);
        scheduleMapper.updateById(schedule);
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

    private void ensureNoConflict(Long candidateId, Long interviewerId, Long roomId,
                                  LocalDate date, LocalTime start, LocalTime end) {
        if (hasCandidateConflict(candidateId, date, start, end))
            throw new BusinessException("候选人在该时间段已有面试安排");
        if (hasInterviewerConflict(interviewerId, date, start, end))
            throw new BusinessException("面试官在该时间段已有面试安排");
        if (hasRoomConflict(roomId, date, start, end))
            throw new BusinessException("会议室在该时间段已被占用");
    }

    private boolean hasCandidateConflict(Long id, LocalDate date, LocalTime start, LocalTime end) {
        return scheduleMapper.selectCount(baseConflict(date, start, end)
                .eq(InterviewSchedule::getCandidateId, id)) > 0;
    }

    private boolean hasInterviewerConflict(Long id, LocalDate date, LocalTime start, LocalTime end) {
        return scheduleMapper.selectCount(baseConflict(date, start, end)
                .eq(InterviewSchedule::getInterviewerId, id)) > 0;
    }

    private boolean hasRoomConflict(Long id, LocalDate date, LocalTime start, LocalTime end) {
        return scheduleMapper.selectCount(baseConflict(date, start, end)
                .eq(InterviewSchedule::getRoomId, id)) > 0;
    }

    private LambdaQueryWrapper<InterviewSchedule> baseConflict(LocalDate date, LocalTime start, LocalTime end) {
        return new LambdaQueryWrapper<InterviewSchedule>()
                .eq(InterviewSchedule::getInterviewDate, date)
                .eq(InterviewSchedule::getStatus, SCHEDULED)
                .lt(InterviewSchedule::getStartTime, end)
                .gt(InterviewSchedule::getEndTime, start);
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

    private LocalTime maxTime(LocalTime a, LocalTime b) { return a.isAfter(b) ? a : b; }
    private LocalTime minTime(LocalTime a, LocalTime b) { return a.isBefore(b) ? a : b; }
}
