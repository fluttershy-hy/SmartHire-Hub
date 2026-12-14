package com.hragent;

import com.hragent.dto.AgentChatDTO;
import com.hragent.dto.PolicyQueryResultDTO;
import com.hragent.mapper.CandidateMapper;
import com.hragent.mapper.InterviewRoomMapper;
import com.hragent.mapper.InterviewScheduleMapper;
import com.hragent.mapper.RecruitJobMapper;
import com.hragent.mapper.SysUserMapper;
import com.hragent.service.LeaveService;
import com.hragent.service.PolicyAgentClient;
import com.hragent.service.ResumeProfileService;
import com.hragent.service.ResumeRecommendationService;
import com.hragent.service.ResumeScoreService;
import com.hragent.service.RecruitmentIntentClassifier;
import com.hragent.service.impl.AgentServiceImpl;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class AgentKnowledgeRoutingTests {

    @Test
    void routesGeneralDocumentQuestionsToPolicyAgentWithoutChangingChatContract() {
        PolicyAgentClient policyClient = mock(PolicyAgentClient.class);
        PolicyQueryResultDTO knowledge = new PolicyQueryResultDTO();
        knowledge.setAnswer("公司请假类型包括年假、病假和事假。");
        knowledge.setSource("attendance_process");
        knowledge.setSources(List.of(Map.of("fileName", "attendance_process", "sectionTitle", "请假类型")));
        knowledge.setRetrievalMode("rag");
        when(policyClient.query("公司请假有哪些类型？")).thenReturn(knowledge);

        AgentServiceImpl service = service(policyClient);
        AgentChatDTO request = request("公司请假有哪些类型？");

        Map<String, Object> result = service.chat(request);

        assertEquals("policy_query", result.get("intent"));
        assertEquals("PolicyAgent", result.get("agent"));
        assertEquals("公司请假类型包括年假、病假和事假。", result.get("reply"));
        assertFalse(((List<?>) result.get("toolCalls")).isEmpty());
        verify(policyClient).query("公司请假有哪些类型？");
    }

    @Test
    void keepsExplicitLeaveApplicationOutOfKnowledgeQuestionRoute() {
        PolicyAgentClient policyClient = mock(PolicyAgentClient.class);
        Map<String, Object> result = service(policyClient).chat(request("我想请三天年假"));

        assertEquals("leave_apply", result.get("intent"));
        assertEquals("WAITING_FOR_INFO", result.get("status"));
        verifyNoInteractions(policyClient);
    }

    @Test
    void routesDocumentScoringStandardBeforeBroadCandidateKeyword() {
        PolicyAgentClient policyClient = mock(PolicyAgentClient.class);
        PolicyQueryResultDTO knowledge = new PolicyQueryResultDTO();
        knowledge.setAnswer("面试评分包括专业能力和沟通能力等维度。");
        knowledge.setSources(List.of(Map.of("fileName", "resume_interview_score")));
        when(policyClient.query("候选人面试评分标准是什么？")).thenReturn(knowledge);

        Map<String, Object> result = service(policyClient).chat(request("候选人面试评分标准是什么？"));

        assertEquals("policy_query", result.get("intent"));
        verify(policyClient).query("候选人面试评分标准是什么？");
    }

    @Test
    void returnsChineseForGeneralRecruitmentQuestions() {
        Map<String, Object> result = service(mock(PolicyAgentClient.class)).chat(request("你好"));

        assertEquals("recruitment_assistant", result.get("intent"));
        assertEquals("我可以协助进行候选人筛选、候选人分析、面试题生成、面试排期和招聘报表生成。", result.get("reply"));
    }

    private AgentServiceImpl service(PolicyAgentClient policyClient) {
        AgentServiceImpl service = new AgentServiceImpl(
                mock(LeaveService.class),
                policyClient,
                mock(CandidateMapper.class),
                mock(RecruitJobMapper.class),
                mock(ResumeProfileService.class),
                mock(ResumeScoreService.class),
                mock(ResumeRecommendationService.class),
                mock(SysUserMapper.class),
                mock(InterviewRoomMapper.class),
                mock(RecruitmentIntentClassifier.class)
        );
        com.hragent.tools.ToolExecutor tools = mock(com.hragent.tools.ToolExecutor.class);
        java.util.Map<String, java.util.function.Function<java.util.Map<String,Object>,java.util.Map<String,Object>>> handlers = new java.util.HashMap<>();
        org.mockito.Mockito.doAnswer(call -> {
            handlers.put(call.getArgument(0), call.getArgument(4));
            return null;
        }).when(tools).register(org.mockito.ArgumentMatchers.anyString(), org.mockito.ArgumentMatchers.anySet(),
                org.mockito.ArgumentMatchers.anyString(), org.mockito.ArgumentMatchers.anyBoolean(), org.mockito.ArgumentMatchers.any());
        service.configureTools(tools, mock(com.hragent.service.InterviewScheduleService.class), null);
        org.mockito.Mockito.when(tools.chat(org.mockito.ArgumentMatchers.any(), org.mockito.ArgumentMatchers.any()))
                .thenAnswer(call -> ((java.util.function.Supplier<?>)call.getArgument(1)).get());
        org.mockito.Mockito.when(tools.execute(org.mockito.ArgumentMatchers.anyString(), org.mockito.ArgumentMatchers.anyString()))
                .thenAnswer(call -> handlers.get((String)call.getArgument(0)).apply(java.util.Map.of("message", call.getArgument(1))));
        return service;
    }

    private AgentChatDTO request(String message) {
        AgentChatDTO request = new AgentChatDTO();
        request.setUserId(3L);
        request.setUserRole("hr");
        request.setMessage(message);
        request.setPendingContext(Map.of());
        return request;
    }
}
