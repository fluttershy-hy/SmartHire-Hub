package com.hragent.service;

import com.hragent.dto.PolicyQueryRequestDTO;
import com.hragent.dto.PolicyQueryResultDTO;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestTemplate;

@Service
public class PolicyAgentClient {
    private final RestTemplate restTemplate;

    @Value("${policy-agent.query-url:http://localhost:8000/agent/policy/query}")
    private String queryUrl;

    public PolicyAgentClient(RestTemplate restTemplate) {
        this.restTemplate = restTemplate;
    }

    public PolicyQueryResultDTO query(String question) {
        try {
            return restTemplate.postForObject(queryUrl, new PolicyQueryRequestDTO(question), PolicyQueryResultDTO.class);
        } catch (Exception exception) {
            throw new RuntimeException("企业制度知识服务调用失败", exception);
        }
    }
}
