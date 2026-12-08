package com.hragent.controller;

import com.hragent.common.Result;
import com.hragent.dto.InterviewAutoScheduleDTO;
import com.hragent.dto.InterviewScheduleCreateDTO;
import com.hragent.dto.InterviewRoomCreateDTO;
import com.hragent.dto.InterviewerSummaryDTO;
import com.hragent.dto.InterviewerAvailabilityCreateDTO;
import com.hragent.dto.InterviewAvailableSlotDTO;
import com.hragent.entity.InterviewRoom;
import com.hragent.entity.InterviewSchedule;
import com.hragent.entity.InterviewerAvailability;
import com.hragent.service.InterviewScheduleService;
import org.springframework.web.bind.annotation.*;

import java.time.LocalDate;
import java.util.List;

@RestController
@RequestMapping("/api/interview")
public class InterviewScheduleController {

    private final InterviewScheduleService interviewScheduleService;

    public InterviewScheduleController(InterviewScheduleService interviewScheduleService) {
        this.interviewScheduleService = interviewScheduleService;
    }

    @PostMapping("/availability/create")
    public Result<InterviewerAvailability> createAvailability(@RequestBody InterviewerAvailabilityCreateDTO dto) {
        return Result.success(interviewScheduleService.createAvailability(dto));
    }

    @PostMapping("/room/create")
    public Result<InterviewRoom> createRoom(@RequestBody InterviewRoomCreateDTO dto) {
        return Result.success(interviewScheduleService.createRoom(dto));
    }

    @GetMapping("/rooms")
    public Result<List<InterviewRoom>> listRooms() {
        return Result.success(interviewScheduleService.listRooms());
    }

    @GetMapping("/interviewers")
    public Result<List<InterviewerSummaryDTO>> listInterviewers() {
        return Result.success(interviewScheduleService.listInterviewers());
    }

    @GetMapping("/availability")
    public Result<List<InterviewerAvailability>> listAvailability(
            @RequestParam Long interviewerId,
            @RequestParam LocalDate availableDate
    ) {
        return Result.success(interviewScheduleService.listAvailability(interviewerId, availableDate));
    }

    @GetMapping("/available-slots")
    public Result<List<InterviewAvailableSlotDTO>> listAvailableSlots(
            @RequestParam Long interviewerId,
            @RequestParam Long roomId,
            @RequestParam LocalDate interviewDate,
            @RequestParam Integer durationMinutes
    ) {
        return Result.success(interviewScheduleService.listAvailableSlots(
                interviewerId, roomId, interviewDate, durationMinutes));
    }

    @PostMapping("/schedule/create")
    public Result<InterviewSchedule> createSchedule(@RequestBody InterviewScheduleCreateDTO dto) {
        return Result.success(interviewScheduleService.createSchedule(dto));
    }

    @PostMapping("/schedule/auto")
    public Result<InterviewSchedule> autoSchedule(@RequestBody InterviewAutoScheduleDTO dto) {
        return Result.success(interviewScheduleService.autoSchedule(dto));
    }

    @GetMapping("/schedule/candidate/{candidateId}")
    public Result<List<InterviewSchedule>> listByCandidateId(@PathVariable Long candidateId) {
        return Result.success(interviewScheduleService.listByCandidateId(candidateId));
    }

    @GetMapping("/schedule/interviewer/{interviewerId}")
    public Result<List<InterviewSchedule>> listByInterviewerId(@PathVariable Long interviewerId) {
        return Result.success(interviewScheduleService.listByInterviewerId(interviewerId));
    }

    @GetMapping("/schedule/job/{jobId}")
    public Result<List<InterviewSchedule>> listByJobId(@PathVariable Long jobId) {
        return Result.success(interviewScheduleService.listByJobId(jobId));
    }

    @GetMapping("/schedule/date/{interviewDate}")
    public Result<List<InterviewSchedule>> listByDate(@PathVariable LocalDate interviewDate) {
        return Result.success(interviewScheduleService.listByDate(interviewDate));
    }

    @PostMapping("/schedule/{scheduleId}/cancel")
    public Result<InterviewSchedule> cancelSchedule(@PathVariable Long scheduleId) {
        return Result.success(interviewScheduleService.cancelSchedule(scheduleId));
    }
}
