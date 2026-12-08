package com.hragent.controller;

import com.hragent.common.Result;
import com.hragent.dto.AutoInterviewScheduleRequest;
import com.hragent.dto.InterviewRoomRequest;
import com.hragent.dto.InterviewerAvailabilityRequest;
import com.hragent.dto.ManualInterviewScheduleRequest;
import com.hragent.entity.InterviewRoom;
import com.hragent.entity.InterviewSchedule;
import com.hragent.entity.InterviewerAvailability;
import com.hragent.service.InterviewService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;
import java.util.List;

@RestController
// The established InterviewScheduleController owns the /api/interview
// contract consumed by the Streamlit client. Keep this newer CRUD API under a
// versioned prefix so both scheduling implementations can coexist safely.
@RequestMapping("/api/interview/v2")
@RequiredArgsConstructor
public class InterviewController {

    private final InterviewService interviewService;

    @PostMapping("/room")
    public Result<InterviewRoom> createRoom(@RequestBody InterviewRoomRequest request) {
        return Result.success(interviewService.createRoom(request));
    }

    @PutMapping("/room/{id}")
    public Result<InterviewRoom> updateRoom(@PathVariable Long id, @RequestBody InterviewRoomRequest request) {
        return Result.success(interviewService.updateRoom(id, request));
    }

    @DeleteMapping("/room/{id}")
    public Result<Void> deleteRoom(@PathVariable Long id) {
        interviewService.deleteRoom(id);
        return Result.success(null);
    }

    @GetMapping("/room/list")
    public Result<List<InterviewRoom>> listRooms() {
        return Result.success(interviewService.listRooms());
    }

    @PostMapping("/availability")
    public Result<InterviewerAvailability> createAvailability(@RequestBody InterviewerAvailabilityRequest request) {
        return Result.success(interviewService.createAvailability(request));
    }

    @PutMapping("/availability/{id}")
    public Result<InterviewerAvailability> updateAvailability(@PathVariable Long id,
                                                               @RequestBody InterviewerAvailabilityRequest request) {
        return Result.success(interviewService.updateAvailability(id, request));
    }

    @DeleteMapping("/availability/{id}")
    public Result<Void> deleteAvailability(@PathVariable Long id) {
        interviewService.deleteAvailability(id);
        return Result.success(null);
    }

    @GetMapping("/availability/list")
    public Result<List<InterviewerAvailability>> listAvailabilities() {
        return Result.success(interviewService.listAvailabilities());
    }

    @GetMapping("/availability/interviewer/{interviewerId}")
    public Result<List<InterviewerAvailability>> listInterviewerAvailabilities(@PathVariable Long interviewerId) {
        return Result.success(interviewService.listInterviewerAvailabilities(interviewerId));
    }

    @PostMapping("/schedule/manual")
    public Result<InterviewSchedule> createManualSchedule(@RequestBody ManualInterviewScheduleRequest request) {
        return Result.success(interviewService.createManualSchedule(request));
    }

    @PostMapping("/schedule/auto")
    public Result<InterviewSchedule> createAutoSchedule(@RequestBody AutoInterviewScheduleRequest request) {
        return Result.success(interviewService.createAutoSchedule(request));
    }

    @GetMapping("/schedule/list")
    public Result<List<InterviewSchedule>> listSchedules() {
        return Result.success(interviewService.listSchedules());
    }

    @GetMapping("/schedule/{id}")
    public Result<InterviewSchedule> getScheduleDetail(@PathVariable Long id) {
        return Result.success(interviewService.getScheduleDetail(id));
    }

    @GetMapping("/schedule/candidate/{candidateId}")
    public Result<List<InterviewSchedule>> listCandidateSchedules(@PathVariable Long candidateId) {
        return Result.success(interviewService.listCandidateSchedules(candidateId));
    }

    @GetMapping("/schedule/interviewer/{interviewerId}")
    public Result<List<InterviewSchedule>> listInterviewerSchedules(@PathVariable Long interviewerId) {
        return Result.success(interviewService.listInterviewerSchedules(interviewerId));
    }

    @PostMapping("/schedule/{id}/cancel")
    public Result<InterviewSchedule> cancelSchedule(@PathVariable Long id) {
        return Result.success(interviewService.cancelSchedule(id));
    }

    @PostMapping("/schedule/{id}/finish")
    public Result<InterviewSchedule> finishSchedule(@PathVariable Long id) {
        return Result.success(interviewService.finishSchedule(id));
    }
}
