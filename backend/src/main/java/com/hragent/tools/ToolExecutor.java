package com.hragent.tools;

import com.hragent.dto.AgentChatDTO;
import com.hragent.mapper.SysUserMapper;
import com.hragent.entity.SysUser;
import org.springframework.stereotype.Service;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.dao.TransientDataAccessException;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.*;
import java.util.function.Function;
import java.util.function.Supplier;

/** All tool decisions, saved approvals and retries cross this server-side boundary. */
@Service
public class ToolExecutor {
    private record Handler(ToolDefinition definition, Function<Map<String,Object>, Map<String,Object>> action) {}
    private record Context(Long userId, String role, String conversationId, String traceId, String taskId) {}
    private final Map<String,Handler> handlers = new LinkedHashMap<>();
    private final ThreadLocal<Context> context = new ThreadLocal<>();
    private final ThreadLocal<Map<String,String>> routing = ThreadLocal.withInitial(() -> Map.of(
            "modelVersion", "rules", "promptVersion", "not_applicable", "fallbackReason", ""));
    private final JdbcTemplate jdbc;
    private final ExecutionJson json;
    private final SysUserMapper users;
    private final TransactionTemplate transaction;
    private final ToolAudit audit;

    public ToolExecutor(JdbcTemplate jdbc, ExecutionJson json, SysUserMapper users,
                        PlatformTransactionManager manager, ToolAudit audit) {
        this.audit = audit;
        this.jdbc = jdbc;
        this.json = json;
        this.users = users;
        transaction = new TransactionTemplate(manager);
        transaction.setIsolationLevel(TransactionDefinition.ISOLATION_READ_COMMITTED);
        transaction.setTimeout(30);
    }

    public void register(String name, Set<String> roles, String sideEffect, boolean approval,
                         Function<Map<String,Object>,Map<String,Object>> action) {
        Map<String,Object> schema = name.endsWith("_commit")
                ? Map.of("type", "object", "additionalProperties", false,
                    "required", List.of("candidateId", "jobId", "interviewerId", "roomId", "interviewDate", "startTime", "durationMinutes"),
                    "properties", Map.of(
                        "candidateId", Map.of("type", "integer", "minimum", 1),
                        "jobId", Map.of("type", "integer", "minimum", 1),
                        "interviewerId", Map.of("type", "integer", "minimum", 1),
                        "roomId", Map.of("type", "integer", "minimum", 1),
                        "interviewDate", Map.of("type", "string", "format", "date"),
                        "startTime", Map.of("type", "string", "format", "time"),
                        "durationMinutes", Map.of("type", "integer", "minimum", 1, "maximum", 480),
                        "bufferMinutes", Map.of("type", List.of("integer", "null"), "minimum", 0, "maximum", 120),
                        "idempotencyKey", Map.of("type", List.of("string", "null"), "maxLength", 128)))
                : Map.of("type", "object", "required", List.of("message"), "additionalProperties", false,
                    "properties", Map.of("message", Map.of("type","string","minLength",1,"maxLength",4000)));
        handlers.put(name, new Handler(new ToolDefinition(name, schema, roles, sideEffect, approval,
                20, "READ".equals(sideEffect) ? 2 : 1), action));
    }

    public void routing(Map<String,String> decision) { routing.set(decision); }
    public Long currentUserId() { return context.get().userId(); }
    public String currentUserRole() { return context.get().role(); }

    public Collection<ToolDefinition> definitions() {
        return handlers.values().stream().map(Handler::definition).toList();
    }

    public Map<String,Object> chat(AgentChatDTO request, Supplier<Map<String,Object>> action) {
        if (request == null || request.getUserId() == null) throw new SecurityException("Authentication is required");
        String id = request.getConversationId();
        if (id == null || id.isBlank()) id = UUID.randomUUID().toString();
        UUID.fromString(id);
        final String conversationId = id;
        final long taskStarted = System.nanoTime();
        return transaction.execute(status -> {
            jdbc.update("INSERT IGNORE INTO agent_conversation(id,user_id,context_json) VALUES(?,?,?)",
                    conversationId, request.getUserId(), "{}");
            Map<String,Object> row = jdbc.queryForMap("SELECT * FROM agent_conversation WHERE id=? FOR UPDATE", conversationId);
            if (((Number) row.get("user_id")).longValue() != request.getUserId()) throw new SecurityException("Conversation access denied");
            SysUser user = requireUser(request.getUserId());
            context.set(new Context(user.getId(), user.getRole(), conversationId,
                    UUID.randomUUID().toString(), conversationId));
            try {
                // Client-supplied roles, history and slot maps never become authoritative.
                request.setUserRole(user.getRole());
                request.setPendingContext(json.map((String)row.get("context_json")));
                request.setHistory(List.of());
                Map<String,Object> result = action.get();
                Object slots = result.getOrDefault("pendingContext", Map.of());
                jdbc.update("UPDATE agent_conversation SET context_json=? WHERE id=?", json.write(slots), conversationId);
                result.put("conversationId", conversationId);
                result.put("pendingContext", Map.of("conversationId", conversationId));
                result.put("traceId", context.get().traceId());
                result.put("taskId", context.get().taskId());
                result.put("taskDurationMs", (System.nanoTime() - taskStarted) / 1_000_000);
                return result;
            } finally { context.remove(); routing.remove(); }
        });
    }

    private SysUser requireUser(Long id) {
        SysUser user = users.selectById(id);
        if (user == null) throw new SecurityException("User no longer exists");
        return user;
    }

    private Handler authorize(String name) {
        Handler handler = handlers.get(name);
        if (handler == null) throw new IllegalArgumentException("Unknown tool");
        Context current = Objects.requireNonNull(context.get(), "Tool execution requires authenticated context");
        // Re-check the current DB role for proposals, execution and cached result reads.
        String role = requireUser(current.userId()).getRole();
        if (!handler.definition().requiredPermissions().contains(role)) throw new SecurityException("当前账号无权执行此操作");
        return handler;
    }

    public Map<String,Object> execute(String name, String message) {
        if (message == null || message.isBlank() || message.length() > 4000)
            throw new IllegalArgumentException("Message must contain 1 to 4000 characters");
        return invoke(name, Map.of("message", message), false);
    }

    public Map<String,Object> propose(String name, Map<String,Object> arguments, Map<String,Object> display) {
        validate(name, arguments);
        authorize(name);
        Context current = context.get();
        String id = UUID.randomUUID().toString();
        String version = json.hash(arguments);
        jdbc.update("INSERT INTO agent_approval(id,conversation_id,user_id,tool_name,version,arguments_json,status,expires_at) VALUES(?,?,?,?,?,?,?,?)",
                id, current.conversationId(), current.userId(), name, version, json.write(arguments),
                "PENDING", Timestamp.from(Instant.now().plusSeconds(900)));
        Map<String,Object> result = new LinkedHashMap<>();
        result.put("status", "WAITING_FOR_APPROVAL");
        result.put("reply", "请核对方案，确认后执行。");
        result.put("payload", display);
        result.put("approval", Map.of("approvalId", id, "version", version, "toolName", name));
        result.put("pendingContext", Map.of());
        return result;
    }

    private Map<String,Object> invoke(String name, Map<String,Object> arguments, boolean approved) {
        String callId = UUID.randomUUID().toString();
        Context current = context.get();
        long start = System.nanoTime();
        String outcome = "FAILED";
        String failure = null;
        int retries = 0;
        String resultHash = null;
        try {
            Handler handler = authorize(name);
            validate(name, arguments);
            Map<String,Object> result;
            if (handler.definition().requiresApproval() && !approved) {
                String label = switch (name) {
                    case "candidate_ranking" -> "评估并排序候选人";
                    case "candidate_summary" -> "生成候选人评估";
                    case "interview_question" -> "生成面试问题";
                    case "leave_apply" -> "提交请假申请";
                    default -> name;
                };
                result = propose(name, arguments, Map.of("operation", label, "request", arguments.get("message")));
            } else {
                while (true) {
                    try {
                        result = handler.action().apply(arguments);
                        break;
                    } catch (TransientDataAccessException error) {
                        if (retries + 1 >= handler.definition().maxAttempts()) throw error;
                        retries++;
                    }
                }
            }
            authorize(name);
            if ((System.nanoTime() - start) / 1_000_000 > handler.definition().timeoutSeconds() * 1000L)
                throw new IllegalStateException("Tool deadline exceeded");
            outcome = String.valueOf(result.getOrDefault("status", "SUCCESS"));
            result.put("toolCalls", List.of(Map.of("toolName", name, "toolCallId", callId, "status", outcome)));
            result.put("toolResults", List.of(Map.of("toolName", name, "toolCallId", callId,
                    "toolResult", result.getOrDefault("payload", Map.of()))));
            resultHash = json.hash(result);
            result.put("toolCallId", callId);
            return result;
        } catch (RuntimeException error) {
            failure = error.getClass().getSimpleName();
            throw error;
        } finally {
            String finalOutcome = outcome;
            String finalFailure = failure;
            String finalResultHash = resultHash;
            int retryCount = retries;
            long elapsed = (System.nanoTime() - start) / 1_000_000;
            audit.write(
                "INSERT INTO agent_tool_audit(tool_call_id,trace_id,task_id,user_id,tool_name,argument_hash,status,failure_type,duration_ms,retries,fallback_reason,model_version,prompt_version,result_hash,routing_duration_ms,token_usage) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                callId, current.traceId(), current.taskId(), current.userId(), name, json.hash(arguments),
                finalOutcome, finalFailure, elapsed, retryCount,
                routing.get().get("fallbackReason"), routing.get().get("modelVersion"), routing.get().get("promptVersion"), finalResultHash, Long.parseLong(routing.get().getOrDefault("routingDurationMs", "0")),
                routing.get().containsKey("tokenUsage") ? Long.valueOf(routing.get().get("tokenUsage")) : null);
            if (finalFailure == null && org.springframework.transaction.support.TransactionSynchronizationManager.isSynchronizationActive()) {
                org.springframework.transaction.support.TransactionSynchronizationManager.registerSynchronization(
                    new org.springframework.transaction.support.TransactionSynchronization() {
                        @Override
                        public void afterCompletion(int status) {
                            if (status != STATUS_COMMITTED) {
                                audit.write(
                                    "UPDATE agent_tool_audit SET status='ROLLED_BACK',failure_type='TransactionRollback' WHERE tool_call_id=?", callId);
                            }
                        }
                    });
            }
        }
    }


    private void validate(String name, Map<String,Object> arguments) {
        if (!"schedule_commit".equals(name)) {
            if (!arguments.keySet().equals(Set.of("message")) || !(arguments.get("message") instanceof String message)
                    || message.isBlank() || message.length() > 4000)
                throw new IllegalArgumentException("Invalid message tool arguments");
            return;
        }
        Set<String> allowed = Set.of("candidateId", "jobId", "interviewerId", "roomId", "interviewDate",
                "startTime", "durationMinutes", "bufferMinutes", "idempotencyKey");
        if (!allowed.containsAll(arguments.keySet())) throw new IllegalArgumentException("Unknown schedule argument");
        for (String key : List.of("candidateId", "jobId", "interviewerId", "roomId", "durationMinutes")) {
            if (!(arguments.get(key) instanceof Number number) || number.longValue() <= 0
                    || number.doubleValue() != number.longValue())
                throw new IllegalArgumentException("Invalid schedule field: " + key);
        }
        if (arguments.get("interviewDate") == null || arguments.get("startTime") == null)
            throw new IllegalArgumentException("Schedule date and time are required");
        if (((Number)arguments.get("durationMinutes")).intValue() > 480)
            throw new IllegalArgumentException("Duration exceeds 480 minutes");
        Object buffer = arguments.get("bufferMinutes");
        if (buffer != null && (!(buffer instanceof Number number) || number.intValue() < 0 || number.intValue() > 120))
            throw new IllegalArgumentException("Invalid buffer");
        java.time.LocalDate.parse(arguments.get("interviewDate").toString());
        java.time.LocalTime.parse(arguments.get("startTime").toString());
    }

    private Map<String,Object> replay(String name, Map<String,Object> saved) {
        Context current = context.get();
        String callId = UUID.randomUUID().toString();
        audit.write(
                "INSERT INTO agent_tool_audit(tool_call_id,trace_id,task_id,user_id,tool_name,argument_hash,status,duration_ms,result_hash) VALUES(?,?,?,?,?,?,?,0,?)",
                callId, current.traceId(), current.taskId(), current.userId(), name, json.hash(Map.of()),
                "REPLAYED", json.hash(saved));
        saved.put("toolCallId", callId);
        return saved;
    }

    public Map<String,Object> confirm(Long userId, String id, String version) {
        try {
            return confirmSaved(userId, id, version);
        } catch (RuntimeException error) {
            String callId = UUID.randomUUID().toString();
            audit.write(
                    "INSERT INTO agent_tool_audit(tool_call_id,trace_id,task_id,user_id,tool_name,argument_hash,status,failure_type,duration_ms) VALUES(?,?,?,?,?,?,?,?,0)",
                    callId, UUID.randomUUID().toString(), UUID.nameUUIDFromBytes(id.getBytes(java.nio.charset.StandardCharsets.UTF_8)).toString(), userId, "approval_confirmation",
                    json.hash(Map.of("approvalId", id)), "FAILED", error.getClass().getSimpleName());
            throw error;
        }
    }

    private Map<String,Object> confirmSaved(Long userId, String id, String version) {
        return transaction.execute(status -> {
            Map<String,Object> row = jdbc.queryForMap("SELECT * FROM agent_approval WHERE id=? FOR UPDATE", id);
            if (((Number)row.get("user_id")).longValue() != userId) throw new SecurityException("Approval access denied");
            SysUser user = requireUser(userId);
            context.set(new Context(userId, user.getRole(), (String)row.get("conversation_id"),
                    UUID.randomUUID().toString(), (String)row.get("conversation_id")));
            try {
                authorize((String)row.get("tool_name"));
                if (!Objects.equals(row.get("version"), version)) throw new IllegalArgumentException("方案版本已变更");
                Map<String,Object> result;
                if ("EXECUTED".equals(row.get("status"))) {
                    Map<String,Object> saved = json.map((String)row.get("result_json"));
                    result = replay((String)row.get("tool_name"), saved);
                } else {
                    if (!"PENDING".equals(row.get("status")) || ((Timestamp)row.get("expires_at")).toInstant().isBefore(Instant.now()))
                        throw new IllegalArgumentException("方案已过期，请重新生成");
                    Map<String,Object> arguments = json.map((String)row.get("arguments_json"));
                    if (!Objects.equals(row.get("version"), json.hash(arguments)))
                        throw new IllegalStateException("Saved approval integrity failure");
                    arguments = new LinkedHashMap<>(arguments);
                    // The durable approval ID is also the write idempotency key.
                    if ("schedule_commit".equals(row.get("tool_name"))) arguments.put("idempotencyKey", id);
                    result = invoke((String)row.get("tool_name"), arguments, true);
                    jdbc.update("UPDATE agent_approval SET status='EXECUTED',result_json=? WHERE id=? AND status='PENDING'",
                            json.write(result), id);
                }
                result.put("conversationId", row.get("conversation_id"));
                result.put("traceId", context.get().traceId());
                result.put("taskId", context.get().taskId());
                return result;
            } finally { context.remove(); routing.remove(); }
        });
    }
}
