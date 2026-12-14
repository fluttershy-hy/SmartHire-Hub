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
    private final com.hragent.tools.ToolExecutor tools;

    public AgentController(AgentService agentService, com.hragent.tools.ToolExecutor tools) {
        this.tools = tools;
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

    public record Confirmation(String version) {}

    @PostMapping("/approvals/{id}/confirm")
    public Result<Map<String,Object>> confirm(@PathVariable String id, @RequestBody Confirmation confirmation,
                                              HttpServletRequest request) {
        return Result.success(tools.confirm(CurrentUser.require(request).id(), id, confirmation.version()));
    }

    @GetMapping("/tools")
    public Result<java.util.Collection<com.hragent.tools.ToolDefinition>> tools(HttpServletRequest request) {
        CurrentUser.require(request);
        return Result.success(tools.definitions());
    }
}
