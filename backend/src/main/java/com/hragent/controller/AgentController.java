package com.hragent.controller;

import com.hragent.common.Result;
import com.hragent.auth.AuthenticatedUser;
import com.hragent.auth.CurrentUser;
import com.hragent.dto.AgentChatDTO;
import jakarta.servlet.http.HttpServletRequest;
import com.hragent.service.AgentService;
import org.springframework.web.bind.annotation.*;

import java.util.Map;

@RestController
@RequestMapping("/api/agent")
public class AgentController {

    private final AgentService agentService;

    public AgentController(AgentService agentService) {
        this.agentService = agentService;
    }

    @PostMapping("/chat")
    public Result<Map<String, Object>> chat(@RequestBody AgentChatDTO agentChatDTO, HttpServletRequest request) {
        AuthenticatedUser user = CurrentUser.require(request);
        agentChatDTO.setUserId(user.id());
        agentChatDTO.setUserRole(user.role());
        Map<String, Object> result = agentService.chat(agentChatDTO);
        return Result.success(result);
    }
}
