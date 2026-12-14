package com.hragent;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.hragent.dto.ResumeParseResultDTO;
import com.hragent.entity.*;
import com.hragent.resume.tasks.ResumeComputation;
import com.hragent.service.*;
import com.hragent.tools.ExecutionJson;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import org.springframework.web.client.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

class ResumeComputationTests {
    ResumeAgentClient agent;
    ResumeScoreService scoring;
    ResumeRecommendationService recommendations;
    Candidate candidate;
    RecruitJob job;

    @BeforeEach void setup() {
        agent=mock(ResumeAgentClient.class); scoring=mock(ResumeScoreService.class);
        recommendations=mock(ResumeRecommendationService.class);
        when(scoring.calculate(any(),any(),any())).thenReturn(new ResumeScore());
        when(recommendations.generateSnapshot(any(),any(),any(),any())).thenReturn(new ResumeRecommendation());
        candidate=new Candidate(); candidate.setId(42L); candidate.setJobId(2L);
        candidate.setRawResumeText("姓名：测试甲\n技能：Java、MySQL");
        job=new RecruitJob(); job.setId(2L); job.setJobTitle("Java"); job.setJobDescription("Java MySQL");
    }
    ResumeComputation computation(boolean fallback) {
        return new ResumeComputation(agent,new LocalResumeParser(),scoring,recommendations,new ExecutionJson(new ObjectMapper()),fallback);
    }

    @Test void remoteComputationUsesSnapshotsWithoutOpeningTransaction() {
        when(agent.parseResume(any())).thenAnswer(call -> {
            assertFalse(TransactionSynchronizationManager.isActualTransactionActive());
            return new LocalResumeParser().parse(call.getArgument(0));
        });
        assertEquals("REMOTE",computation(true).compute(candidate,job,1,3).parseSource());
        verify(scoring).calculate(any(),any(),any()); verify(scoring,never()).calculateAndSave(any());
        verify(recommendations,never()).generateAndSave(any());
    }

    @Test void transportErrorsRetryBeforeExplicitFinalAttemptFallback() {
        when(agent.parseResume(any())).thenThrow(new IllegalStateException("transport",new ResourceAccessException("timeout")));
        var service=computation(true);
        assertThrows(ResumeComputation.RetryableResumeException.class,()->service.compute(candidate,job,1,3));
        var prepared=service.compute(candidate,job,3,3);
        assertEquals("LOCAL_FALLBACK",prepared.parseSource());
        assertTrue(prepared.profile().getSkillsJson().contains("Java"));
    }

    @Test void disabledFallbackLeavesFinalTransportFailureRetryable() {
        when(agent.parseResume(any())).thenThrow(new ResourceAccessException("timeout"));
        assertThrows(ResumeComputation.RetryableResumeException.class,()->computation(false).compute(candidate,job,3,3));
    }

    @Test void clientErrorsAndMismatchedCandidateAreNotSilentlyReplaced() {
        when(agent.parseResume(any())).thenThrow(new IllegalStateException("bad request",new HttpClientErrorException(HttpStatus.BAD_REQUEST)));
        assertThrows(IllegalStateException.class,()->computation(true).compute(candidate,job,3,3));
        var invalid=new ResumeParseResultDTO(); invalid.setCandidateId(43L);
        reset(agent); when(agent.parseResume(any())).thenReturn(invalid);
        assertThrows(IllegalArgumentException.class,()->computation(true).compute(candidate,job,1,3));
        verifyNoInteractions(scoring,recommendations);
    }

    @Test void retryClassificationDistinguishes429And5xxFrom4xxAndValidation() {
        assertTrue(ResumeComputation.isRetryable(new HttpClientErrorException(HttpStatus.TOO_MANY_REQUESTS)));
        assertTrue(ResumeComputation.isRetryable(new HttpServerErrorException(HttpStatus.SERVICE_UNAVAILABLE)));
        assertFalse(ResumeComputation.isRetryable(new HttpClientErrorException(HttpStatus.FORBIDDEN)));
        assertFalse(ResumeComputation.isRetryable(new IllegalArgumentException("invalid candidate")));
    }
}
