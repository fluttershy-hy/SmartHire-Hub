package com.hragent.service;

import com.hragent.dto.AgentChatDTO;

import java.util.Map;

public interface AgentService {

    Map<String, Object> chat(AgentChatDTO agentChatDTO);
}