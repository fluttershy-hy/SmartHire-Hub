package com.hragent.service.impl;

import com.hragent.cache.RecruitmentReadCache;
import com.hragent.cache.RecruitmentReadCache.Region;
import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.hragent.dto.InterviewAutoScheduleDTO;
import com.hragent.dto.InterviewScheduleCreateDTO;
import com.hragent.dto.InterviewRoomCreateDTO;
import com.hragent.dto.InterviewerSummaryDTO;
import com.hragent.dto.InterviewerAvailabilityCreateDTO;
import com.hragent.dto.InterviewAvailableSlotDTO;
import com.hragent.entity.*;
import com.hragent.mapper.*;
import com.hragent.service.InterviewScheduleService;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.LocalTime;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import com.hragent.tools.ReservationStore;
import com.baomidou.mybatisplus.core.conditions.update.UpdateWrapper;

@Service
public class InterviewScheduleServiceImpl implements InterviewScheduleService {

    private static final int DEFAULT_BUFFER_MINUTES = 10;
    private static final int DEFAULT_SLOT_INTERVAL_MINUTES = 30;
    private static final int DEFAULT_MAX_INTERVIEWS_PER_DAY = 5;
    private static final LocalTime LUNCH_START = LocalTime.of(12, 0);
    private static final LocalTime LUNCH_END = LocalTime.of(14, 0);

    private final InterviewerAvailabilityMapper availabilityMapper;
    private final InterviewRoomMapper roomMapper;
    private final InterviewScheduleMapper scheduleMapper;
    private final CandidateMapper candidateMapper;
    private final RecruitJobMapper recruitJobMapper;
    private final SysUserMapper userMapper;
    private final ReservationStore reservations;
    private final RecruitmentReadCache cache;

    public InterviewScheduleServiceImpl(InterviewerAvailabilityMapper availabilityMapper,
                                        InterviewRoomMapper roomMapper,
                                        InterviewScheduleMapper scheduleMapper,
                                        CandidateMapper candidateMapper,
                                        RecruitJobMapper recruitJobMapper,
                                        SysUserMapper userMapper, ReservationStore reservations, RecruitmentReadCache cache) {
        this.cache=cache;
        this.reservations = reservations;
        this.availabilityMapper = availabilityMapper;
        this.roomMapper = roomMapper;
        this.scheduleMapper = scheduleMapper;
        this.candidateMapper = candidateMapper;
        this.recruitJobMapper = recruitJobMapper;
        this.userMapper = userMapper;
    }

    @Override
    public InterviewerAvailability createAvailability(InterviewerAvailabilityCreateDTO dto) {
        if (dto == null) throw new RuntimeException("可用时间不能为空");
        if (dto.getInterviewerId() == null) throw new RuntimeException("面试官ID不能为空");
        if (dto.getAvailableDate() == null) throw new RuntimeException("可用日期不能为空");
        if (dto.getStartTime() == null || dto.getEndTime() == null) throw new RuntimeException("开始和结束时间不能为空");
        if (!dto.getStartTime().isBefore(dto.getEndTime())) throw new RuntimeException("开始时间必须早于结束时间");
        if (userMapper.selectById(dto.getInterviewerId()) == null) throw new RuntimeException("面试官不存在");
        if (hasAvailabilityOverlap(dto.getInterviewerId(), dto.getAvailableDate(), dto.getStartTime(), dto.getEndTime())) {
            throw new RuntimeException("该面试官的可用时间与已有时间段重叠");
        }

        InterviewerAvailability availability = new InterviewerAvailability();
        availability.setInterviewerId(dto.getInterviewerId());
        availability.setAvailableDate(dto.getAvailableDate());
        availability.setStartTime(dto.getStartTime());
        availability.setEndTime(dto.getEndTime());

        availabilityMapper.insert(availability);
        return availability;
    }

    @Override
    public InterviewRoom createRoom(InterviewRoomCreateDTO dto) {
        if (dto == null || dto.getRoomName() == null || dto.getRoomName().trim().isEmpty()) {
            throw new RuntimeException("会议室名称不能为空");
        }

        String roomName = dto.getRoomName().trim();
        if (roomMapper.selectCount(new QueryWrapper<InterviewRoom>().eq("room_name", roomName)) > 0) {
            throw new RuntimeException("会议室名称已存在");
        }

        InterviewRoom room = new InterviewRoom();
        room.setRoomName(roomName);
        roomMapper.insert(room);
        return room;
    }

    @Override
    public List<InterviewRoom> listRooms() {
        return roomMapper.selectList(new QueryWrapper<InterviewRoom>().orderByAsc("room_name"));
    }

    @Override
    public List<InterviewerSummaryDTO> listInterviewers() {
        List<InterviewerSummaryDTO> result = new ArrayList<>();
        for (SysUser user : userMapper.selectList(new QueryWrapper<SysUser>()
                .in("role", List.of("hr", "manager", "admin"))
                .orderByAsc("name"))) {
            InterviewerSummaryDTO item = new InterviewerSummaryDTO();
            item.setId(user.getId());
            item.setName(user.getName());
            item.setDepartment(user.getDepartment());
            item.setRole(user.getRole());
            result.add(item);
        }
        return result;
    }

    @Override
    public List<InterviewerAvailability> listAvailability(Long interviewerId, LocalDate availableDate) {
        if (interviewerId == null) throw new RuntimeException("面试官ID不能为空");
        if (availableDate == null) throw new RuntimeException("可用日期不能为空");
        return findAvailability(interviewerId, availableDate);
    }

    @Override
    public List<InterviewAvailableSlotDTO> listAvailableSlots(Long interviewerId, Long roomId,
                                                               LocalDate interviewDate, Integer durationMinutes) {
        if (interviewerId == null || roomId == null) throw new RuntimeException("面试官和会议室不能为空");
        if (interviewDate == null || durationMinutes == null || durationMinutes <= 0) {
            throw new RuntimeException("面试日期和有效时长不能为空");
        }
        if (userMapper.selectById(interviewerId) == null) throw new RuntimeException("面试官不存在");
        if (roomMapper.selectById(roomId) == null) throw new RuntimeException("会议室不存在");

        int bufferMinutes = DEFAULT_BUFFER_MINUTES;
        List<InterviewAvailableSlotDTO> result = new ArrayList<>();
        for (InterviewerAvailability availability : findAvailability(interviewerId, interviewDate)) {
            LocalTime slotStart = availability.getStartTime();
            while (slotStart.isBefore(slotStart.plusMinutes(durationMinutes)) && !slotStart.plusMinutes(durationMinutes).isAfter(availability.getEndTime())) {
                LocalTime slotEnd = slotStart.plusMinutes(durationMinutes);
                if (fitsAvailability(availability, slotStart, slotEnd, bufferMinutes)
                        && !hasInterviewerConflict(interviewerId, interviewDate, slotStart, slotEnd, bufferMinutes)
                        && !hasRoomConflict(roomId, interviewDate, slotStart, slotEnd, bufferMinutes)) {
                    InterviewAvailableSlotDTO slot = new InterviewAvailableSlotDTO();
                    slot.setInterviewerId(interviewerId);
                    slot.setRoomId(roomId);
                    slot.setInterviewDate(interviewDate);
                    slot.setStartTime(slotStart);
                    slot.setEndTime(slotEnd);
                    slot.setDurationMinutes(durationMinutes);
                    result.add(slot);
                }
                slotStart = slotStart.plusMinutes(30);
            }
        }
        return result;
    }

    @Override
    @Transactional(isolation = org.springframework.transaction.annotation.Isolation.READ_COMMITTED)
    public InterviewSchedule createSchedule(InterviewScheduleCreateDTO dto) {
        if (dto == null) throw new RuntimeException("面试排期参数不能为空");
        if (dto.getCandidateId() == null || dto.getJobId() == null || dto.getInterviewerId() == null || dto.getRoomId() == null) {
            throw new RuntimeException("候选人、岗位、面试官和会议室不能为空");
        }
        if (dto.getInterviewDate() == null || dto.getStartTime() == null || dto.getDurationMinutes() == null || dto.getDurationMinutes() <= 0) {
            throw new RuntimeException("面试日期、开始时间和有效时长不能为空");
        }
        if (dto.getBufferMinutes() != null && (dto.getBufferMinutes() < 0 || dto.getBufferMinutes() > 120)) {
            throw new RuntimeException("缓冲时间必须在 0 到 120 分钟之间");
        }
        if (dto.getDurationMinutes() > 480 || dto.getInterviewDate().isBefore(LocalDate.now())
                || !dto.getStartTime().isBefore(dto.getStartTime().plusMinutes(dto.getDurationMinutes())))
            throw new IllegalArgumentException("面试日期或时长不合法");
        String requestKey = reservations.begin(dto.getIdempotencyKey(), dto);
        Long previous = reservations.previous(requestKey);
        if (previous != null) return scheduleMapper.selectById(previous);
        reservations.lock(dto.getCandidateId(), List.of(dto.getInterviewerId()), List.of(dto.getRoomId()),
                dto.getInterviewDate(), dto.getInterviewDate());
        Candidate candidate = candidateMapper.selectById(dto.getCandidateId());
        if (candidate == null || !dto.getJobId().equals(candidate.getJobId()))
            throw new IllegalArgumentException("候选人与岗位不匹配");
        if (recruitJobMapper.selectById(dto.getJobId()) == null) throw new RuntimeException("招聘岗位不存在");
        if (userMapper.selectById(dto.getInterviewerId()) == null) throw new RuntimeException("面试官不存在");
        if (roomMapper.selectById(dto.getRoomId()) == null) throw new RuntimeException("会议室不存在");

        int bufferMinutes = resolveBufferMinutes(dto.getBufferMinutes());
        LocalTime endTime = dto.getStartTime().plusMinutes(dto.getDurationMinutes());
        if (dto.getStartTime().minusMinutes(bufferMinutes).isAfter(dto.getStartTime())
                || endTime.plusMinutes(bufferMinutes).isBefore(endTime))
            throw new IllegalArgumentException("面试及缓冲时间必须在同一天内");
        boolean inAvailableWindow = findAvailability(dto.getInterviewerId(), dto.getInterviewDate()).stream()
                .anyMatch(item -> fitsAvailability(item, dto.getStartTime(), endTime, bufferMinutes));
        if (!inAvailableWindow) throw new RuntimeException("该时间不在面试官的可用时间内");
        if (hasCandidateConflict(dto.getCandidateId(), dto.getInterviewDate(), dto.getStartTime(), endTime, bufferMinutes)
                || hasInterviewerConflict(dto.getInterviewerId(), dto.getInterviewDate(), dto.getStartTime(), endTime, bufferMinutes)
                || hasRoomConflict(dto.getRoomId(), dto.getInterviewDate(), dto.getStartTime(), endTime, bufferMinutes)) {
            throw new RuntimeException("候选人、面试官或会议室在该时间段已有面试安排");
        }

        InterviewSchedule schedule = new InterviewSchedule();
        schedule.setCandidateId(dto.getCandidateId());
        schedule.setJobId(dto.getJobId());
        schedule.setInterviewerId(dto.getInterviewerId());
        schedule.setRoomId(dto.getRoomId());
        schedule.setInterviewDate(dto.getInterviewDate());
        schedule.setStartTime(dto.getStartTime());
        schedule.setEndTime(endTime);
        schedule.setDurationMinutes(dto.getDurationMinutes());
        schedule.setStatus("SCHEDULED");
        scheduleMapper.insert(schedule);
        cache.invalidateAfterCommit(Region.DASHBOARD);
        reservations.complete(requestKey, schedule.getId());
        return schedule;
    }

    @Override
    @Transactional(isolation = org.springframework.transaction.annotation.Isolation.READ_COMMITTED)
    public InterviewSchedule autoSchedule(InterviewAutoScheduleDTO dto) {
        checkAutoScheduleParam(dto);
        if (dto.getDurationMinutes() > 480 || dto.getEarliestDate().isBefore(LocalDate.now()))
            throw new IllegalArgumentException("面试日期或时长不合法");
        String requestKey = reservations.begin(dto.getIdempotencyKey(), dto);
        Long previous = reservations.previous(requestKey);
        if (previous != null) return scheduleMapper.selectById(previous);
        reservations.lock(dto.getCandidateId(), dto.getInterviewerIds(), dto.getRoomIds(),
                dto.getEarliestDate(), dto.getLatestDate());

        Candidate candidate = candidateMapper.selectById(dto.getCandidateId());
        if (candidate == null || !dto.getJobId().equals(candidate.getJobId())) throw new RuntimeException("候选人与岗位不匹配");

        RecruitJob job = recruitJobMapper.selectById(dto.getJobId());
        if (job == null) throw new RuntimeException("招聘岗位不存在");
        validateSchedulingResources(dto);

        InterviewSchedule schedule = selectBestSchedule(dto);

        if (schedule == null) {
            throw new RuntimeException("未找到满足约束的面试时间，请增加面试官、会议室或扩大时间范围");
        }

        scheduleMapper.insert(schedule);
        cache.invalidateAfterCommit(Region.DASHBOARD);
        reservations.complete(requestKey, schedule.getId());
        return schedule;
    }

    @Override
    public List<InterviewSchedule> listByCandidateId(Long candidateId) {
        if (candidateId == null) throw new RuntimeException("候选人ID不能为空");

        QueryWrapper<InterviewSchedule> wrapper = new QueryWrapper<>();
        wrapper.eq("candidate_id", candidateId);
        wrapper.orderByDesc("interview_date").orderByDesc("start_time");

        return scheduleMapper.selectList(wrapper);
    }

    @Override
    public List<InterviewSchedule> listByInterviewerId(Long interviewerId) {
        if (interviewerId == null) throw new RuntimeException("面试官ID不能为空");

        QueryWrapper<InterviewSchedule> wrapper = new QueryWrapper<>();
        wrapper.eq("interviewer_id", interviewerId);
        wrapper.orderByDesc("interview_date").orderByDesc("start_time");

        return scheduleMapper.selectList(wrapper);
    }

    @Override
    public List<InterviewSchedule> listByJobId(Long jobId) {
        if (jobId == null) throw new RuntimeException("岗位ID不能为空");

        QueryWrapper<InterviewSchedule> wrapper = new QueryWrapper<>();
        wrapper.eq("job_id", jobId);
        wrapper.orderByDesc("interview_date").orderByDesc("start_time");

        return scheduleMapper.selectList(wrapper);
    }

    @Override
    public List<InterviewSchedule> listByDate(LocalDate interviewDate) {
        if (interviewDate == null) throw new RuntimeException("面试日期不能为空");
        QueryWrapper<InterviewSchedule> wrapper = new QueryWrapper<>();
        wrapper.eq("interview_date", interviewDate);
        wrapper.orderByAsc("start_time").orderByAsc("room_id");
        return scheduleMapper.selectList(wrapper);
    }

    @Override
    @Transactional(isolation = org.springframework.transaction.annotation.Isolation.READ_COMMITTED)
    public InterviewSchedule cancelSchedule(Long scheduleId) {
        if (scheduleId == null) throw new RuntimeException("排期ID不能为空");
        InterviewSchedule schedule = scheduleMapper.selectById(scheduleId);
        if (schedule == null) throw new RuntimeException("面试排期不存在");
        if ("CANCELLED".equals(schedule.getStatus())) return schedule;
        if (scheduleMapper.update(null, new UpdateWrapper<InterviewSchedule>()
                .eq("id", scheduleId).eq("status", "SCHEDULED").set("status", "CANCELLED")) != 1)
            throw new IllegalStateException("排期状态已变更");
        schedule.setStatus("CANCELLED");
        return schedule;
    }

    private void checkAutoScheduleParam(InterviewAutoScheduleDTO dto) {
        if (dto == null) throw new RuntimeException("排期参数不能为空");
        if (dto.getCandidateId() == null) throw new RuntimeException("候选人ID不能为空");
        if (dto.getJobId() == null) throw new RuntimeException("岗位ID不能为空");
        if (dto.getDurationMinutes() == null || dto.getDurationMinutes() <= 0) throw new RuntimeException("面试时长不合法");
        if (dto.getEarliestDate() == null || dto.getLatestDate() == null) throw new RuntimeException("日期范围不能为空");
        if (dto.getEarliestDate().isAfter(dto.getLatestDate())) throw new RuntimeException("最早日期不能晚于最晚日期");
        if (dto.getInterviewerIds() == null || dto.getInterviewerIds().isEmpty()) throw new RuntimeException("面试官列表不能为空");
        if (dto.getRoomIds() == null || dto.getRoomIds().isEmpty()) throw new RuntimeException("会议室列表不能为空");
        if (dto.getBufferMinutes() != null && (dto.getBufferMinutes() < 0 || dto.getBufferMinutes() > 120)) {
            throw new RuntimeException("缓冲时间必须在 0 到 120 分钟之间");
        }
        if (dto.getSlotIntervalMinutes() != null && (dto.getSlotIntervalMinutes() <= 0 || dto.getSlotIntervalMinutes() > 120)) {
            throw new RuntimeException("排期步长必须在 1 到 120 分钟之间");
        }
        if (dto.getMaxInterviewsPerInterviewerPerDay() != null && dto.getMaxInterviewsPerInterviewerPerDay() <= 0) {
            throw new RuntimeException("面试官每日面试上限必须大于 0");
        }
        if ((dto.getAvailableStartTime() == null) != (dto.getAvailableEndTime() == null)
                || (dto.getAvailableStartTime() != null && !dto.getAvailableStartTime().isBefore(dto.getAvailableEndTime())))
            throw new IllegalArgumentException("候选人可用时间范围无效");
        if ((dto.getPreferredStartTime() == null) != (dto.getPreferredEndTime() == null)
                || (dto.getPreferredStartTime() != null && dto.getPreferredStartTime().isAfter(dto.getPreferredEndTime()))) {
            throw new RuntimeException("候选人偏好时间范围无效");
        }
    }

    /**
     * ⚠️ 学校禁飞区②：面试排期约束满足算法。
     * 这里不能直接复制可提交算法，你需要按下面伪代码自己补。
     */
    
    private InterviewSchedule selectBestSchedule(InterviewAutoScheduleDTO dto) {
        int bufferMinutes = resolveBufferMinutes(dto.getBufferMinutes());
        int slotIntervalMinutes = resolveSlotIntervalMinutes(dto.getSlotIntervalMinutes());
        int maxInterviewsPerDay = resolveMaxInterviewsPerDay(dto.getMaxInterviewsPerInterviewerPerDay());
        List<ScheduleOption> options = new ArrayList<>();
        LocalDate date = dto.getEarliestDate();

        while (!date.isAfter(dto.getLatestDate())) {
            List<InterviewSchedule> daySchedules = findScheduledByDate(date);
            long dateOffset = date.toEpochDay() - dto.getEarliestDate().toEpochDay();

            for (Long interviewerId : dto.getInterviewerIds()) {
                List<InterviewSchedule> interviewerSchedules = daySchedules.stream()
                        .filter(item -> interviewerId.equals(item.getInterviewerId()))
                        .toList();
                if (interviewerSchedules.size() >= maxInterviewsPerDay) {
                    continue;
                }

                for (InterviewerAvailability availability : findAvailability(interviewerId, date)) {
                    LocalTime slotStart = availability.getStartTime();
                    while (slotStart.isBefore(slotStart.plusMinutes(dto.getDurationMinutes())) && !slotStart.plusMinutes(dto.getDurationMinutes()).isAfter(availability.getEndTime())) {
                        LocalTime slotEnd = slotStart.plusMinutes(dto.getDurationMinutes());
                        if ((dto.getAvailableStartTime() == null || !slotStart.isBefore(dto.getAvailableStartTime()))
                                && (dto.getAvailableEndTime() == null || !slotEnd.isAfter(dto.getAvailableEndTime()))
                                && fitsAvailability(availability, slotStart, slotEnd, bufferMinutes)
                                && !hasConflict(daySchedules, dto.getCandidateId(), interviewerId, null,
                                slotStart, slotEnd, bufferMinutes)) {
                            for (Long roomId : dto.getRoomIds()) {
                                if (!hasConflict(daySchedules, dto.getCandidateId(), interviewerId, roomId,
                                        slotStart, slotEnd, bufferMinutes)) {
                                    options.add(new ScheduleOption(
                                            buildSchedule(dto, interviewerId, roomId, date, slotStart, slotEnd),
                                            scoreOption(dateOffset, slotStart, slotEnd, interviewerSchedules, dto, bufferMinutes)
                                    ));
                                }
                            }
                        }
                        slotStart = slotStart.plusMinutes(slotIntervalMinutes);
                    }
                }
            }
            date = date.plusDays(1);
        }

        return options.stream()
                .min(Comparator.comparingLong(ScheduleOption::score)
                        .thenComparing(option -> option.schedule().getInterviewDate())
                        .thenComparing(option -> option.schedule().getStartTime())
                        .thenComparing(option -> option.schedule().getInterviewerId())
                        .thenComparing(option -> option.schedule().getRoomId()))
                .map(ScheduleOption::schedule)
                .orElse(null);
    }
private boolean isTimeOverlap(LocalTime newStart, LocalTime newEnd,
                              LocalTime oldStart, LocalTime oldEnd) {
    return newStart.isBefore(oldEnd) && newEnd.isAfter(oldStart);
}
private boolean hasInterviewerConflict(Long interviewerId, LocalDate date,
                                       LocalTime startTime, LocalTime endTime, int bufferMinutes) {
    QueryWrapper<InterviewSchedule> wrapper = scheduledQuery("interviewer_id", interviewerId, date);
    return hasBufferedOverlap(scheduleMapper.selectList(wrapper), startTime, endTime, bufferMinutes);
}

private boolean hasRoomConflict(Long roomId, LocalDate date,
                                LocalTime startTime, LocalTime endTime, int bufferMinutes) {
    QueryWrapper<InterviewSchedule> wrapper = scheduledQuery("room_id", roomId, date);
    return hasBufferedOverlap(scheduleMapper.selectList(wrapper), startTime, endTime, bufferMinutes);
}

private boolean hasCandidateConflict(Long candidateId, LocalDate date,
                                     LocalTime startTime, LocalTime endTime, int bufferMinutes) {
    QueryWrapper<InterviewSchedule> wrapper = scheduledQuery("candidate_id", candidateId, date);
    return hasBufferedOverlap(scheduleMapper.selectList(wrapper), startTime, endTime, bufferMinutes);
}

private QueryWrapper<InterviewSchedule> scheduledQuery(String resourceColumn, Long resourceId, LocalDate date) {
    QueryWrapper<InterviewSchedule> wrapper = new QueryWrapper<>();
    wrapper.eq(resourceColumn, resourceId);
    wrapper.eq("interview_date", date);
    wrapper.eq("status", "SCHEDULED");
    return wrapper;
}

private boolean hasBufferedOverlap(List<InterviewSchedule> schedules,
                                   LocalTime startTime, LocalTime endTime, int bufferMinutes) {
    LocalTime protectedStart = startTime.minusMinutes(bufferMinutes);
    LocalTime protectedEnd = endTime.plusMinutes(bufferMinutes);
    return schedules.stream().anyMatch(schedule -> isTimeOverlap(
            protectedStart, protectedEnd,
            schedule.getStartTime().minusMinutes(bufferMinutes),
            schedule.getEndTime().plusMinutes(bufferMinutes)
    ));
}

private boolean fitsAvailability(InterviewerAvailability availability,
                                 LocalTime startTime, LocalTime endTime, int bufferMinutes) {
    return !startTime.minusMinutes(bufferMinutes).isBefore(availability.getStartTime())
            && !endTime.plusMinutes(bufferMinutes).isAfter(availability.getEndTime());
}

private List<InterviewSchedule> findScheduledByDate(LocalDate date) {
    QueryWrapper<InterviewSchedule> wrapper = new QueryWrapper<>();
    wrapper.eq("interview_date", date);
    wrapper.eq("status", "SCHEDULED");
    return scheduleMapper.selectList(wrapper);
}

private boolean hasConflict(List<InterviewSchedule> schedules, Long candidateId, Long interviewerId, Long roomId,
                            LocalTime startTime, LocalTime endTime, int bufferMinutes) {
    LocalTime protectedStart = startTime.minusMinutes(bufferMinutes);
    LocalTime protectedEnd = endTime.plusMinutes(bufferMinutes);
    return schedules.stream().anyMatch(schedule -> {
        boolean sameResource = candidateId.equals(schedule.getCandidateId())
                || interviewerId.equals(schedule.getInterviewerId())
                || (roomId != null && roomId.equals(schedule.getRoomId()));
        return sameResource && isTimeOverlap(protectedStart, protectedEnd,
                schedule.getStartTime().minusMinutes(bufferMinutes),
                schedule.getEndTime().plusMinutes(bufferMinutes));
    });
}

private InterviewSchedule buildSchedule(InterviewAutoScheduleDTO dto, Long interviewerId, Long roomId,
                                        LocalDate date, LocalTime startTime, LocalTime endTime) {
    InterviewSchedule schedule = new InterviewSchedule();
    schedule.setCandidateId(dto.getCandidateId());
    schedule.setJobId(dto.getJobId());
    schedule.setInterviewerId(interviewerId);
    schedule.setRoomId(roomId);
    schedule.setInterviewDate(date);
    schedule.setStartTime(startTime);
    schedule.setEndTime(endTime);
    schedule.setDurationMinutes(dto.getDurationMinutes());
    schedule.setStatus("SCHEDULED");
    return schedule;
}

private long scoreOption(long dateOffset, LocalTime startTime, LocalTime endTime,
                         List<InterviewSchedule> interviewerSchedules,
                         InterviewAutoScheduleDTO dto, int bufferMinutes) {
    long score = dateOffset * 100_000L;
    score += interviewerSchedules.size() * 2_000L;
    score += interviewerSchedules.stream().mapToLong(InterviewSchedule::getDurationMinutes).sum() * 10L;
    score += preferencePenalty(startTime, dto.getPreferredStartTime(), dto.getPreferredEndTime()) * 10L;
    score += fragmentationPenalty(startTime, endTime, interviewerSchedules, bufferMinutes);
    if (isTimeOverlap(startTime, endTime, LUNCH_START, LUNCH_END)) {
        score += 5_000L;
    }
    return score;
}

private long preferencePenalty(LocalTime startTime, LocalTime preferredStart, LocalTime preferredEnd) {
    if (preferredStart == null || preferredEnd == null) return 0;
    if (!startTime.isBefore(preferredStart) && !startTime.isAfter(preferredEnd)) return 0;
    if (startTime.isBefore(preferredStart)) return startTime.until(preferredStart, java.time.temporal.ChronoUnit.MINUTES);
    return preferredEnd.until(startTime, java.time.temporal.ChronoUnit.MINUTES);
}

private long fragmentationPenalty(LocalTime startTime, LocalTime endTime,
                                  List<InterviewSchedule> interviewerSchedules, int bufferMinutes) {
    if (interviewerSchedules.isEmpty()) return 0;
    long nearestGap = interviewerSchedules.stream().mapToLong(schedule -> {
        if (!endTime.isAfter(schedule.getStartTime())) {
            return endTime.until(schedule.getStartTime(), java.time.temporal.ChronoUnit.MINUTES);
        }
        return schedule.getEndTime().until(startTime, java.time.temporal.ChronoUnit.MINUTES);
    }).filter(gap -> gap >= bufferMinutes * 2L).min().orElse(300L);
    return Math.min(nearestGap, 300L) * 5L;
}

private int resolveBufferMinutes(Integer bufferMinutes) {
    return bufferMinutes == null ? DEFAULT_BUFFER_MINUTES : bufferMinutes;
}

private int resolveSlotIntervalMinutes(Integer slotIntervalMinutes) {
    return slotIntervalMinutes == null ? DEFAULT_SLOT_INTERVAL_MINUTES : slotIntervalMinutes;
}

private int resolveMaxInterviewsPerDay(Integer maxInterviewsPerDay) {
    return maxInterviewsPerDay == null ? DEFAULT_MAX_INTERVIEWS_PER_DAY : maxInterviewsPerDay;
}

private void validateSchedulingResources(InterviewAutoScheduleDTO dto) {
    for (Long interviewerId : dto.getInterviewerIds()) {
        if (interviewerId == null || userMapper.selectById(interviewerId) == null) {
            throw new RuntimeException("候选面试官不存在");
        }
    }
    for (Long roomId : dto.getRoomIds()) {
        if (roomId == null || roomMapper.selectById(roomId) == null) {
            throw new RuntimeException("候选会议室不存在");
        }
    }
}

private record ScheduleOption(InterviewSchedule schedule, long score) {
}

private List<InterviewerAvailability> findAvailability(Long interviewerId,
                                                       LocalDate date) {
    QueryWrapper<InterviewerAvailability> wrapper = new QueryWrapper<>();
    wrapper.eq("interviewer_id", interviewerId);
    wrapper.eq("available_date", date);
    wrapper.orderByAsc("start_time");

    return availabilityMapper.selectList(wrapper);
}

private boolean hasAvailabilityOverlap(Long interviewerId, LocalDate date,
                                       LocalTime startTime, LocalTime endTime) {
    for (InterviewerAvailability availability : findAvailability(interviewerId, date)) {
        if (isTimeOverlap(startTime, endTime, availability.getStartTime(), availability.getEndTime())) {
            return true;
        }
    }
    return false;
}
}
