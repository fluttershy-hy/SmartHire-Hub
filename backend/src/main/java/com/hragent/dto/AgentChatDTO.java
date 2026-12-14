package com.hragent.dto;

import lombok.Data;

import java.util.List;
import java.util.Map;

@Data
public class AgentChatDTO {
    private String conversationId;


    private Long userId;

    private String message;

    /** Current UI role; used by the Agent for a visible permission decision. */
    private String userRole;

    /** Compact conversation history supplied by the UI for multi-turn context. */
    private List<Map<String, String>> history;

    /** Serialized slot state returned by the previous Agent turn. */
    private Map<String, Object> pendingContext;
}
