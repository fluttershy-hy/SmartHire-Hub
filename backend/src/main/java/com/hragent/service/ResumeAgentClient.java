package com.hragent.service;

import com.hragent.dto.ResumeExplainRequestDTO;
import com.hragent.dto.ResumeExplainResultDTO;
import com.hragent.dto.ResumeParseRequestDTO;
import com.hragent.dto.ResumeParseResultDTO;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestTemplate;

@Service
public class ResumeAgentClient {

    private final RestTemplate restTemplate;

    @Value("${resume-agent.parse-url:http://localhost:8000/agent/resume/parse}")
    private String parseUrl;

    @Value("${resume-agent.explain-url:http://localhost:8000/agent/resume/explain}")
    private String explainUrl;

    public ResumeAgentClient(RestTemplate restTemplate) {
        this.restTemplate = restTemplate;
    }

    public ResumeParseResultDTO parseResume(ResumeParseRequestDTO requestDTO) {
        try {
            return restTemplate.postForObject(parseUrl, requestDTO, ResumeParseResultDTO.class);
        } catch (Exception e) {
            // Sprint2 Review FIX-03: do not expose a transport timeout as a raw backend detail.
            throw new IllegalStateException("Agent 服务暂不可用，请稍后重试", e);
        }
    }

    public ResumeExplainResultDTO explainResume(ResumeExplainRequestDTO requestDTO) {
        try {
            return restTemplate.postForObject(explainUrl, requestDTO, ResumeExplainResultDTO.class);
        } catch (Exception e) {
            throw new RuntimeException("推荐理由 Agent 调用失败：" + e.getMessage());
        }
    }
}
