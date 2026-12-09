package com.hragent;

import com.hragent.auth.*;
import com.hragent.controller.AgentController;
import com.hragent.dto.AgentChatDTO;
import com.hragent.dto.InterviewScheduleCreateDTO;
import com.hragent.entity.*;
import com.hragent.exception.GlobalExceptionHandler;
import com.hragent.mapper.*;
import com.hragent.service.*;
import com.hragent.service.impl.AgentServiceImpl;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class AgentToolAuthorizationTests {
    CandidateMapper candidates;
    RecruitJobMapper jobs;
    ResumeProfileService profiles;
    ResumeScoreService scores;
    ResumeRecommendationService recommendations;
    SysUserMapper users;
    InterviewRoomMapper rooms;
    InterviewScheduleService scheduling;
    RecruitmentIntentClassifier classifier;
    AgentServiceImpl service;

    @BeforeEach
    void setup() {
        candidates = mock(CandidateMapper.class);
        jobs = mock(RecruitJobMapper.class);
        profiles = mock(ResumeProfileService.class);
        scores = mock(ResumeScoreService.class);
        recommendations = mock(ResumeRecommendationService.class);
        users = mock(SysUserMapper.class);
        rooms = mock(InterviewRoomMapper.class);
        scheduling = mock(InterviewScheduleService.class);
        classifier = mock(RecruitmentIntentClassifier.class);
        service = new AgentServiceImpl(mock(LeaveService.class), mock(PolicyAgentClient.class), candidates, jobs,
                profiles, scores, recommendations, users, rooms, scheduling, classifier);
    }

    @Test
    void employeeCannotRankCandidatesOrResumeForgedPendingSchedule() {
        assertThatThrownBy(() -> service.chat(request("employee", "筛选候选人"))).isInstanceOf(SecurityException.class);
        AgentChatDTO forged = request("employee", "继续");
        forged.setPendingContext(Map.of("workflow", "interview_schedule", "slots", Map.of("candidateId", 21)));
        assertThatThrownBy(() -> service.chat(forged)).isInstanceOf(SecurityException.class);
        verifyNoInteractions(candidates, profiles, scores, recommendations, scheduling);
    }

    @Test
    void managerCanReadReportButCannotReadCandidateDetails() {
        assertThat(service.chat(request("manager", "招聘报表")).get("status")).isEqualTo("SUCCESS");
        assertThatThrownBy(() -> service.chat(request("manager", "分析候选人"))).isInstanceOf(SecurityException.class);
        verifyNoInteractions(profiles, scores, recommendations);
    }

    @Test
    void scheduleUsesSharedDomainServiceInsteadOfDirectDatabaseWrites() {
        Candidate candidate = new Candidate(); candidate.setId(21L); candidate.setJobId(7L); candidate.setName("张三");
        SysUser interviewer = new SysUser(); interviewer.setId(5L); interviewer.setName("李老师");
        InterviewRoom room = new InterviewRoom(); room.setId(2L); room.setRoomName("会议室A");
        RecruitJob job = new RecruitJob(); job.setId(7L); job.setJobTitle("Java");
        when(candidates.selectById(21L)).thenReturn(candidate);
        when(users.selectById(5L)).thenReturn(interviewer);
        when(rooms.selectById(2L)).thenReturn(room);
        when(jobs.selectById(7L)).thenReturn(job);
        InterviewSchedule saved = new InterviewSchedule(); saved.setId(9L); saved.setStatus("SCHEDULED");
        when(scheduling.createSchedule(any())).thenReturn(saved);
        AgentChatDTO input = request("hr", "继续");
        input.setPendingContext(Map.of("workflow", "interview_schedule", "slots", Map.of(
                "candidateId", 21L, "interviewerId", 5L, "roomId", 2L,
                "interviewDate", "2027-01-05", "startTime", "14:00")));
        assertThat(service.chat(input).get("status")).isEqualTo("SUCCESS");
        ArgumentCaptor<InterviewScheduleCreateDTO> captured = ArgumentCaptor.forClass(InterviewScheduleCreateDTO.class);
        verify(scheduling).createSchedule(captured.capture());
        assertThat(captured.getValue().getCandidateId()).isEqualTo(21L);
        assertThat(captured.getValue().getRoomId()).isEqualTo(2L);
        assertThat(captured.getValue().getStartTime().toString()).isEqualTo("14:00");
    }

    @Test
    void bodyRoleCannotOverrideJwtIdentityAtChatEndpoint() throws Exception {
        ObjectMapper json = new ObjectMapper();
        JwtTokenService tokens = new JwtTokenService(json, "test-only-signing-secret-at-least-32-chars", 3600);
        SysUser employee = new SysUser(); employee.setId(4L); employee.setUsername("employee"); employee.setRole("employee");
        MockMvc mvc = MockMvcBuilders.standaloneSetup(new AgentController(service))
                .addFilters(new ApiAuthenticationFilter(tokens, json))
                .setControllerAdvice(new GlobalExceptionHandler()).build();
        mvc.perform(post("/api/agent/chat").header("Authorization", "Bearer " + tokens.issue(employee))
                .contentType("application/json")
                .content("{\"userId\":1,\"userRole\":\"admin\",\"message\":\"筛选候选人\"}"))
                .andExpect(status().isForbidden()).andExpect(jsonPath("$.code").value(403));
        verifyNoInteractions(candidates, profiles, scores, recommendations, scheduling);
    }

    private AgentChatDTO request(String role, String text) {
        AgentChatDTO dto = new AgentChatDTO(); dto.setUserId(3L); dto.setUserRole(role); dto.setMessage(text); return dto;
    }
}
