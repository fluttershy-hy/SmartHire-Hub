package com.hragent.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.hragent.dto.AgentChatDTO;
import com.hragent.dto.LeaveCreateDTO;
import com.hragent.dto.PolicyQueryResultDTO;
import com.hragent.entity.Candidate;
import com.hragent.entity.InterviewRoom;
import com.hragent.entity.InterviewSchedule;
import com.hragent.entity.LeaveRequest;
import com.hragent.entity.RecruitJob;
import com.hragent.entity.ResumeRecommendation;
import com.hragent.entity.ResumeScore;
import com.hragent.entity.SysUser;
import com.hragent.mapper.CandidateMapper;
import com.hragent.mapper.InterviewRoomMapper;
import com.hragent.mapper.RecruitJobMapper;
import com.hragent.mapper.SysUserMapper;
import com.hragent.service.AgentService;
import com.hragent.service.LeaveService;
import com.hragent.service.PolicyAgentClient;
import com.hragent.service.ResumeProfileService;
import com.hragent.service.ResumeRecommendationService;
import com.hragent.service.ResumeScoreService;
import com.hragent.service.RecruitmentIntentClassifier;
import org.springframework.stereotype.Service;

import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Recruitment Agent orchestrator. It selects and calls backend business tools, not the UI. */
@Service
public class AgentServiceImpl implements AgentService {
    private com.hragent.tools.ToolExecutor tools;
    private com.hragent.service.InterviewScheduleService scheduling;
    private com.hragent.tools.ExecutionJson executionJson;

    @org.springframework.beans.factory.annotation.Autowired
    public void configureTools(com.hragent.tools.ToolExecutor tools,
            com.hragent.service.InterviewScheduleService scheduling, com.hragent.tools.ExecutionJson json) {
        this.tools = tools;
        this.scheduling = scheduling;
        this.executionJson = json;
        java.util.Set<String> recruiters = java.util.Set.of("hr", "admin");
        java.util.Set<String> everyone = java.util.Set.of("hr", "admin", "manager", "employee");
        for (String name : List.of("candidate_ranking", "candidate_summary", "interview_question")) {
            tools.register(name, recruiters, "WRITE", true, args -> dispatchTool(name, args));
        }
        for (String name : List.of("interview_schedule", "jd_lookup")) {
            tools.register(name, recruiters, "READ", false, args -> dispatchTool(name, args));
        }
        tools.register("recruitment_report", java.util.Set.of("hr", "admin", "manager"), "READ", false,
                args -> dispatchTool("recruitment_report", args));
        tools.register("policy_query", everyone, "READ", false, args -> dispatchTool("policy_query", args));
        tools.register("leave_apply", everyone, "WRITE", true, args -> dispatchTool("leave_apply", args));
        tools.register("schedule_commit", recruiters, "WRITE", true, args -> {
            com.hragent.dto.InterviewScheduleCreateDTO dto = json.read(json.write(args), com.hragent.dto.InterviewScheduleCreateDTO.class);
            InterviewSchedule saved = scheduling.createSchedule(dto);
            return new LinkedHashMap<>(Map.of("status", "SUCCESS", "reply", "面试排期已创建成功。",
                    "payload", Map.of("scheduleId", saved.getId())));
        });
    }

    private final ThreadLocal<AgentChatDTO> activeRequest = new ThreadLocal<>();

    private Map<String,Object> dispatchTool(String name, Map<String,Object> args) {
        AgentChatDTO request = activeRequest.get();
        if (request == null) {
            request = new AgentChatDTO();
            request.setUserId(tools.currentUserId());
            request.setUserRole(tools.currentUserRole());
            request.setPendingContext(Map.of());
        }
        String message = String.valueOf(args.get("message"));
        Map<String,Object> result = baseResult(request, message);
        return switch (name) {
            case "candidate_ranking" -> rankCandidates(message, result);
            case "candidate_summary" -> candidateSummary(message, result);
            case "interview_question" -> interviewQuestions(message, result);
            case "interview_schedule" -> collectScheduleSlots(request, message, result);
            case "jd_lookup" -> jobLookup(message, result);
            case "recruitment_report" -> recruitmentReport(result);
            case "policy_query" -> queryKnowledge(message, result);
            case "leave_apply" -> applyLeave(request, message, result);
            default -> throw new IllegalArgumentException("Unknown tool");
        };
    }

    private final LeaveService leaveService;
    private final PolicyAgentClient policyAgentClient;
    private final CandidateMapper candidateMapper;
    private final RecruitJobMapper jobMapper;
    private final ResumeProfileService profileService;
    private final ResumeScoreService scoreService;
    private final ResumeRecommendationService recommendationService;
    private final SysUserMapper userMapper;
    private final InterviewRoomMapper roomMapper;
    private final RecruitmentIntentClassifier intentClassifier;

    public AgentServiceImpl(LeaveService leaveService, PolicyAgentClient policyAgentClient, CandidateMapper candidateMapper,
                            RecruitJobMapper jobMapper, ResumeProfileService profileService,
                            ResumeScoreService scoreService, ResumeRecommendationService recommendationService,
                            SysUserMapper userMapper, InterviewRoomMapper roomMapper,
                            RecruitmentIntentClassifier intentClassifier) {
        this.leaveService = leaveService;
        this.policyAgentClient = policyAgentClient;
        this.candidateMapper = candidateMapper;
        this.jobMapper = jobMapper;
        this.profileService = profileService;
        this.scoreService = scoreService;
        this.recommendationService = recommendationService;
        this.userMapper = userMapper;
        this.roomMapper = roomMapper;
        this.intentClassifier = intentClassifier;
    }

    @Override
    public Map<String, Object> chat(AgentChatDTO request) {
        return tools.chat(request, () -> {
            activeRequest.set(request);
            try { return route(request); }
            finally { activeRequest.remove(); }
        });
    }

    private Map<String,Object> route(AgentChatDTO request) {
        if (request == null || request.getUserId() == null) throw new IllegalArgumentException("userId is required");
        String message = request.getMessage() == null ? "" : request.getMessage().trim();
        if (message.isEmpty()) throw new IllegalArgumentException("message is required");

        Map<String, Object> result = baseResult(request, message);
        if ("interview_schedule".equals(String.valueOf((request.getPendingContext() == null ? Map.of() : request.getPendingContext()).get("workflow")))) {
            return tools.execute("interview_schedule", message);
        }
        if (isExplicitLeaveApplication(message)) return tools.execute("leave_apply", message);
        if (isDocumentKnowledgeQuestion(message)) return tools.execute("policy_query", message);
        String intent = intentClassifier.classify(message);
        tools.routing(intentClassifier.diagnostics());
        if (intent == null) intent = fallbackIntent(message);
        if ("leave_apply".equals(intent)) return tools.execute("leave_apply", message);
        if ("recruitment_report".equals(intent)) return tools.execute("recruitment_report", message);
        if ("interview_question".equals(intent)) return tools.execute("interview_question", message);
        if ("interview_schedule".equals(intent)) return tools.execute("interview_schedule", message);
        if ("candidate_summary".equals(intent)) return tools.execute("candidate_summary", message);
        if ("candidate_ranking".equals(intent)) return tools.execute("candidate_ranking", message);
        if ("jd_lookup".equals(intent)) return tools.execute("jd_lookup", message);
        if (isKnowledgeQuestion(message)) return tools.execute("policy_query", message);

        result.put("intent", "recruitment_assistant");
        result.put("status", "SUCCESS");
        result.put("reply", "我可以协助进行候选人筛选、候选人分析、面试题生成、面试排期和招聘报表生成。");
        result.put("summary", "招聘助手已识别通用招聘咨询，可根据你的问题调用相应的业务工具。");
        result.put("steps", List.of("已识别通用招聘咨询", "当前无需调用会修改数据的工具"));
        result.put("payload", Map.of());
        result.put("toolCalls", List.of());
        result.put("toolResults", List.of());
        return result;
    }

    private String fallbackIntent(String message) {
        if (containsAny(message, "\u8bf7\u5047", "\u4f11\u5047", "leave")) return "leave_apply";
        if (containsAny(message, "\u62a5\u8868", "\u6f0f\u6597", "report", "dashboard")) return "recruitment_report";
        if (containsAny(message, "\u9762\u8bd5\u9898", "\u63d0\u95ee", "question")) return "interview_question";
        if ((containsAny(message, "\u5b89\u6392", "\u7ea6", "schedule") && containsAny(message, "\u9762\u8bd5", "interview"))
                || (message.contains("\u7ea6") && findCandidate(message) != null)) return "interview_schedule";
        if (containsAny(message, "\u603b\u7ed3", "\u4f18\u52bf", "\u98ce\u9669", "\u5206\u6790", "\u8bc4\u4ef7")) return "candidate_summary";
        if (containsAny(message, "\u7b5b\u9009", "\u5339\u914d", "\u5019\u9009\u4eba", "\u7b80\u5386", "candidate", "resume")) return "candidate_ranking";
        if (containsAny(message, "JD", "\u5c97\u4f4d", "job")) return "jd_lookup";
        return "recruitment_assistant";
    }

    private Map<String, Object> queryKnowledge(String message, Map<String, Object> result) {
        result.put("intent", "policy_query");
        result.put("agent", "PolicyAgent");
        try {
            PolicyQueryResultDTO knowledge = policyAgentClient.query(message);
            if (knowledge == null || knowledge.getAnswer() == null || knowledge.getAnswer().isBlank()) {
                throw new IllegalStateException("empty policy answer");
            }
            Map<String, Object> payload = new LinkedHashMap<>();
            payload.put("source", knowledge.getSource() == null ? "RAG知识库" : knowledge.getSource());
            payload.put("sources", knowledge.getSources() == null ? List.of() : knowledge.getSources());
            payload.put("retrievalMode", knowledge.getRetrievalMode() == null ? "rag" : knowledge.getRetrievalMode());
            result.put("status", "SUCCESS");
            result.put("reply", knowledge.getAnswer());
            result.put("summary", "已从企业制度知识库检索相关规定。");
            result.put("steps", List.of("识别为企业文档咨询", "检索相关制度章节", "根据文档内容生成回答"));
            attachTools(result, List.of("query_policy_tool"), payload);
            result.put("agentState", Map.of("routeReason", "PolicyAgent RAG", "authMessage", "企业制度知识库检索完成"));
            return result;
        } catch (RuntimeException exception) {
            result.put("status", "SERVICE_UNAVAILABLE");
            result.put("reply", "企业制度知识服务暂时不可用，请稍后再试。");
            result.put("summary", "企业制度知识库暂时无法连接。");
            result.put("steps", List.of("识别为企业文档咨询", "知识库服务暂时不可用"));
            result.put("payload", Map.of());
            result.put("toolCalls", List.of(Map.of("toolName", "query_policy_tool", "status", "FAILED")));
            result.put("toolResults", List.of());
            return result;
        }
    }

    private Map<String, Object> rankCandidates(String message, Map<String, Object> result) {
        RecruitJob job = findJob(message);
        List<Candidate> candidates = job == null
                ? candidateMapper.selectList(new QueryWrapper<Candidate>().orderByDesc("created_time"))
                : candidateMapper.selectList(new QueryWrapper<Candidate>().eq("job_id", job.getId()).orderByDesc("created_time"));
        List<Map<String, Object>> rows = new ArrayList<>();
        for (Candidate candidate : candidates) {
            ResumeScore score = ensureScore(candidate);
            ResumeRecommendation recommendation = recommendationService.generateAndSave(candidate.getId());
            Map<String, Object> row = new LinkedHashMap<>();
            row.put("candidateId", candidate.getId());
            row.put("candidateName", candidate.getName());
            row.put("targetPosition", jobTitle(candidate.getJobId()));
            row.put("matchScore", score.getFinalScore());
            row.put("recommendation", recommendation.getRecommendationReason());
            rows.add(row);
        }
        rows.sort(Comparator.comparing(row -> (Double) row.get("matchScore"), Comparator.nullsLast(Comparator.reverseOrder())));
        result.put("intent", "resume_match");
        result.put("status", "SUCCESS");
        result.put("reply", "候选人筛选已完成，共评估 " + rows.size() + " 份候选人记录。");
        result.put("summary", "招聘助手已调用候选人档案解析、评分和推荐工具，生成候选人排序结果。");
        result.put("steps", List.of("已识别简历匹配意图", "已选择候选人筛选工具", "已返回按评分排序的结果"));
        attachTools(result, List.of("parse_resume_tool", "score_resume_tool", "generate_recommendation_tool"), Map.of("candidates", rows));
        return result;
    }

    private Map<String, Object> candidateSummary(String message, Map<String, Object> result) {
        Candidate candidate = findCandidate(message);
        if (candidate == null) return requestCandidate(result, "resume_summary");
        ResumeScore score = ensureScore(candidate);
        ResumeRecommendation recommendation = recommendationService.generateAndSave(candidate.getId());
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("candidateId", candidate.getId());
        payload.put("candidateName", candidate.getName());
        payload.put("targetPosition", jobTitle(candidate.getJobId()));
        payload.put("matchScore", score.getFinalScore());
        payload.put("screeningStatus", score.getScreeningStatus());
        payload.put("recommendation", recommendation.getRecommendationReason());
        payload.put("riskNotes", recommendation.getRiskNotesJson());
        payload.put("interviewSuggestions", recommendation.getInterviewSuggestionsJson());
        result.put("intent", "resume_summary");
        result.put("status", "SUCCESS");
        result.put("reply", "候选人“" + candidate.getName() + "”的简历分析已完成。");
        result.put("summary", "招聘助手已解析已保存的简历，计算岗位匹配分数并生成有依据的推荐建议。");
        result.put("steps", List.of("已找到候选人记录", "已调用简历解析工具", "已调用评分和推荐工具"));
        attachTools(result, List.of("parse_resume_tool", "score_resume_tool", "generate_recommendation_tool"), payload);
        return result;
    }

    private Map<String, Object> interviewQuestions(String message, Map<String, Object> result) {
        Candidate candidate = findCandidate(message);
        if (candidate == null) return requestCandidate(result, "interview_question");
        ResumeScore score = ensureScore(candidate);
        String jobTitle = jobTitle(candidate.getJobId());
        List<String> questions = new ArrayList<>();
        questions.add("请介绍一个与“" + jobTitle + "”最相关的项目，以及你在其中承担的具体职责。");
        questions.add("该项目中最具挑战的技术决策是什么？你如何验证该决策的有效性？");
        questions.add("如果面试发现某项技能存在不足，你计划如何补齐？");
        if (score.getSkillScore() != null && score.getSkillScore() < 60) questions.add("请说明你提升该岗位所需技能的具体计划。");
        Map<String, Object> payload = Map.of("candidateName", candidate.getName(), "targetPosition", jobTitle, "questions", questions);
        result.put("intent", "interview_question");
        result.put("status", "SUCCESS");
        result.put("reply", "已为候选人“" + candidate.getName() + "”生成 " + questions.size() + " 道面试题。");
        result.put("summary", "面试题已结合候选人档案和目标岗位生成。");
        result.put("steps", List.of("已找到候选人", "已读取解析后的档案和评分", "已生成针对性面试题"));
        attachTools(result, List.of("parse_resume_tool", "generate_interview_questions_tool"), payload);
        return result;
    }

    private Map<String, Object> collectScheduleSlots(AgentChatDTO request, String message, Map<String, Object> result) {
        Map<String, Object> slots = previousSlots(request.getPendingContext());
        Candidate candidate = findCandidate(message);
        if (candidate == null && slots.get("candidateId") != null) candidate = candidateMapper.selectById(asLong(slots.get("candidateId")));
        if (candidate != null) {
            slots.put("candidateId", candidate.getId());
            slots.put("candidateName", candidate.getName());
            slots.put("jobId", candidate.getJobId());
        }

        LocalDate date = parseDate(message);
        if (date != null) slots.put("interviewDate", date.toString());
        LocalTime time = parseTime(message);
        if (time != null) slots.put("startTime", time.toString());
        SysUser interviewer = findInterviewer(message, slots);
        if (interviewer != null) {
            slots.put("interviewerId", interviewer.getId());
            slots.put("interviewer", interviewer.getName());
        }
        InterviewRoom room = findRoom(message, slots);
        if (room != null) {
            slots.put("roomId", room.getId());
            slots.put("location", room.getRoomName());
        }

        List<String> missing = new ArrayList<>();
        if (candidate == null) missing.add("candidateName");
        if (slots.get("interviewDate") == null || slots.get("startTime") == null) missing.add("interviewTime");
        if (interviewer == null) missing.add("interviewer");
        if (room == null) missing.add("location");
        result.put("intent", "interview_schedule");
        if (!missing.isEmpty()) {
            result.put("status", "WAITING_FOR_INFO");
            result.put("reply", "请补充以下面试排期信息：" + String.join("、", missing) + "。");
            result.put("summary", "招聘助手已选择面试排期工具，正在收集创建预约所需的信息。");
            result.put("steps", List.of("已识别面试排期意图", "已合并本轮与已保存的信息", "正在等待补充信息"));
            result.put("missingSlots", missing);
            result.put("pendingContext", Map.of("workflow", "interview_schedule", "slots", slots));
            attachTools(result, List.of("schedule_interview_tool"), Map.of("slots", slots, "missingSlots", missing));
            return result;
        }

        com.hragent.dto.InterviewScheduleCreateDTO dto = new com.hragent.dto.InterviewScheduleCreateDTO();
        dto.setCandidateId(candidate.getId());
        dto.setJobId(candidate.getJobId());
        dto.setInterviewerId(interviewer.getId());
        dto.setRoomId(room.getId());
        dto.setInterviewDate(LocalDate.parse(String.valueOf(slots.get("interviewDate"))));
        dto.setStartTime(LocalTime.parse(String.valueOf(slots.get("startTime"))));
        dto.setDurationMinutes(60);
        Map<String,Object> proposal = tools.propose("schedule_commit", executionJson.map(executionJson.write(dto)),
                Map.of("candidateName", candidate.getName(), "candidateId", candidate.getId(),
                    "interviewer", interviewer.getName(), "location", room.getRoomName(),
                    "interviewDate", dto.getInterviewDate().toString(), "startTime", dto.getStartTime().toString(),
                    "durationMinutes", 60));
        result.putAll(proposal);
        return result;
    }

    private Map<String, Object> jobLookup(String message, Map<String, Object> result) {
        RecruitJob job = findJob(message);
        if (job == null) {
            result.put("intent", "jd_parse");
            result.put("status", "WAITING_FOR_INFO");
            result.put("reply", "请提供目标岗位名称或该岗位的 JD 文本。");
            result.put("missingSlots", List.of("jobTitleOrJd"));
            result.put("summary", "招聘助手需要岗位上下文后才能调用 JD 分析工具。");
            return result;
        }
        Map<String, Object> payload = Map.of("jobId", job.getId(), "jobTitle", job.getJobTitle(), "requiredSkills", job.getRequiredSkills(), "preferredSkills", job.getPreferredSkills());
        result.put("intent", "jd_parse");
        result.put("status", "SUCCESS");
        result.put("reply", "已获取岗位“" + job.getJobTitle() + "”的岗位要求。");
        result.put("summary", "招聘助手已读取岗位记录并返回 JD 技能要求。");
        result.put("steps", List.of("已识别岗位/JD 查询意图", "已选择岗位查询工具", "已返回岗位要求"));
        attachTools(result, List.of("parse_jd_tool"), payload);
        return result;
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> previousSlots(Map<String, Object> pendingContext) {
        if (pendingContext == null) return new LinkedHashMap<>();
        Object rawSlots = pendingContext.get("slots");
        if (!(rawSlots instanceof Map<?, ?> map)) return new LinkedHashMap<>();
        Map<String, Object> slots = new LinkedHashMap<>();
        for (Map.Entry<?, ?> entry : map.entrySet()) slots.put(String.valueOf(entry.getKey()), entry.getValue());
        return slots;
    }

    private LocalDate parseDate(String message) {
        Matcher date = Pattern.compile("\\d{4}-\\d{2}-\\d{2}").matcher(message);
        if (date.find()) return LocalDate.parse(date.group());
        if (message.contains("\u660e\u5929")) return LocalDate.now().plusDays(1);
        if (message.contains("\u540e\u5929")) return LocalDate.now().plusDays(2);
        return null;
    }

    private LocalTime parseTime(String message) {
        Matcher matcher = Pattern.compile("(\\d{1,2})(?::|\u70b9)(\\d{2})?").matcher(message);
        int hour;
        int minute;
        if (matcher.find()) {
            hour = Integer.parseInt(matcher.group(1));
            minute = matcher.group(2) == null ? 0 : Integer.parseInt(matcher.group(2));
        } else {
            String[] chineseHours = {"\u5341\u4e8c", "\u5341\u4e00", "\u5341", "\u4e5d", "\u516b", "\u4e03", "\u516d", "\u4e94", "\u56db", "\u4e09", "\u4e24", "\u4e8c", "\u4e00"};
            int[] chineseHourValues = {12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 2, 1};
            hour = 0;
            for (int index = 0; index < chineseHours.length; index++) {
                if (message.contains(chineseHours[index] + "\u70b9")) { hour = chineseHourValues[index]; break; }
            }
            if (hour == 0) return null;
            minute = 0;
        }
        if (message.contains("\u4e0b\u5348") && hour < 12) hour += 12;
        if (hour > 23 || minute > 59) return null;
        return LocalTime.of(hour, minute);
    }

    private SysUser findInterviewer(String message, Map<String, Object> slots) {
        List<SysUser> matches = userMapper.selectList(new QueryWrapper<SysUser>()).stream()
                .filter(user -> interviewerMatchLength(message, user) > 0)
                .sorted(Comparator.comparingInt((SysUser user) -> interviewerMatchLength(message, user)).reversed())
                .toList();
        if (!matches.isEmpty()) {
            if (matches.size() > 1 && interviewerMatchLength(message, matches.get(0)) == interviewerMatchLength(message, matches.get(1)))
                throw new IllegalArgumentException("面试官匹配到多条记录，请提供唯一账号");
            return matches.get(0);
        }
        Long id = asLong(slots.get("interviewerId"));
        return id == null ? null : userMapper.selectById(id);
    }

    private int interviewerMatchLength(String message, SysUser user) {
        int nameLength = user.getName() != null && message.contains(user.getName()) ? user.getName().length() : 0;
        int accountLength = user.getUsername() != null && message.contains(user.getUsername()) ? user.getUsername().length() : 0;
        return Math.max(nameLength, accountLength);
    }

    private InterviewRoom findRoom(String message, Map<String, Object> slots) {
        if (message.contains("\u7ebf\u4e0a")) {
            InterviewRoom online = roomMapper.selectOne(new QueryWrapper<InterviewRoom>().eq("room_name", "\u7ebf\u4e0a\u4f1a\u8bae\u5ba4").last("LIMIT 1"));
            if (online != null) return online;
        }
        for (InterviewRoom room : roomMapper.selectList(new QueryWrapper<InterviewRoom>())) {
            if (room.getRoomName() != null && message.contains(room.getRoomName())) return room;
        }
        Long id = asLong(slots.get("roomId"));
        return id == null ? null : roomMapper.selectById(id);
    }

    private Long asLong(Object value) {
        try { return value == null || String.valueOf(value).isBlank() ? null : Long.valueOf(String.valueOf(value)); }
        catch (NumberFormatException ex) { return null; }
    }

    private Map<String, Object> recruitmentReport(Map<String, Object> result) {
        long jobCount = jobMapper.selectCount(new QueryWrapper<>());
        long candidateCount = candidateMapper.selectCount(new QueryWrapper<>());
        Map<String, Object> payload = Map.of("jobCount", jobCount, "resumeCount", candidateCount);
        result.put("intent", "recruitment_report");
        result.put("status", "SUCCESS");
        result.put("reply", "招聘报表已生成：共 " + jobCount + " 个岗位、" + candidateCount + " 位候选人。");
        result.put("summary", "招聘助手已基于后端数据调用招聘报表工具。");
        result.put("steps", List.of("已识别报表意图", "已汇总招聘记录", "已返回报表指标"));
        attachTools(result, List.of("generate_recruitment_report_tool"), payload);
        return result;
    }

    private Map<String, Object> applyLeave(AgentChatDTO request, String message, Map<String, Object> result) {
        String[] dates = extractDates(message);
        result.put("intent", "leave_apply");
        if (dates.length < 2 || !message.contains("\u539f\u56e0")) {
            result.put("status", "WAITING_FOR_INFO");
            result.put("reply", "请提供请假开始日期、结束日期和请假原因。");
            result.put("missingSlots", List.of("startTime", "endTime", "reason"));
            result.put("summary", "招聘助手已识别请假申请，正在收集必要信息。");
            return result;
        }
        LeaveCreateDTO dto = new LeaveCreateDTO();
        dto.setUserId(request.getUserId());
        dto.setStartTime(LocalDate.parse(dates[0]));
        dto.setEndTime(LocalDate.parse(dates[1]));
        dto.setReason(extractReason(message));
        LeaveRequest leave = leaveService.createLeave(dto);
        result.put("status", "SUCCESS");
        result.put("reply", "请假申请已创建，等待审批。");
        result.put("summary", "招聘助手已调用请假申请工具。");
        result.put("steps", List.of("已识别请假意图", "已校验请假信息", "已创建请假申请"));
        attachTools(result, List.of("create_leave_request_tool"), Map.of("leaveRequestId", leave.getId(), "status", leave.getStatus()));
        return result;
    }

    private Map<String, Object> requestCandidate(Map<String, Object> result, String intent) {
        result.put("intent", intent);
        result.put("status", "WAITING_FOR_INFO");
        result.put("reply", "请提供候选人姓名，以便继续处理。");
        result.put("summary", "招聘助手需要候选人姓名后才能调用简历相关工具。");
        result.put("steps", List.of("已识别招聘意图", "缺少候选人姓名"));
        result.put("missingSlots", List.of("candidateName"));
        result.put("pendingContext", Map.of("workflow", "candidate_recruitment", "intent", intent));
        return result;
    }

    private ResumeScore ensureScore(Candidate candidate) {
        try { profileService.getByCandidateId(candidate.getId()); }
        catch (RuntimeException ignored) { profileService.parseAndSave(candidate.getId()); }
        try { return scoreService.getByCandidateId(candidate.getId()); }
        catch (RuntimeException ignored) { return scoreService.calculateAndSave(candidate.getId()); }
    }

    private Candidate findCandidate(String message) {
        List<Candidate> matches = candidateMapper.selectList(new QueryWrapper<Candidate>()).stream()
                .filter(candidate -> candidate.getName() != null && message.contains(candidate.getName())).toList();
        if (matches.size() > 1) throw new IllegalArgumentException("候选人姓名匹配到多条记录，请使用唯一姓名或完善候选人资料");
        return matches.isEmpty() ? null : matches.get(0);
    }

    private RecruitJob findJob(String message) {
        for (RecruitJob job : jobMapper.selectList(new QueryWrapper<>())) {
            if (job.getJobTitle() != null && message.contains(job.getJobTitle())) return job;
        }
        return null;
    }

    private String jobTitle(Long jobId) {
        RecruitJob job = jobId == null ? null : jobMapper.selectById(jobId);
        return job == null ? "" : job.getJobTitle();
    }

    private void attachTools(Map<String, Object> result, List<String> names, Map<String, Object> payload) {
        List<Map<String, Object>> calls = new ArrayList<>();
        List<Map<String, Object>> outputs = new ArrayList<>();
        for (String name : names) {
            calls.add(Map.of("toolName", name, "status", "SUCCESS"));
            outputs.add(Map.of("toolName", name, "toolResult", payload));
        }
        result.put("toolCalls", calls);
        result.put("toolResults", outputs);
        result.put("payload", payload);
        result.put("agentState", Map.of("routeReason", "后端招聘助手", "authMessage", "后端工具执行完成"));
    }

    private Map<String, Object> baseResult(AgentChatDTO request, String message) {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("agent", "RecruitmentAgent");
        result.put("userId", request.getUserId());
        result.put("userRole", request.getUserRole() == null ? "employee" : request.getUserRole());
        result.put("originalMessage", message);
        return result;
    }

    private boolean isExplicitLeaveApplication(String message) {
        boolean leaveTopic = containsAny(message, "请假", "休假", "年假", "病假", "事假", "调休", "leave");
        if (!leaveTopic) return false;
        if (containsAny(message, "我要请", "我想请", "帮我请", "提交请假", "发起请假", "申请请假")) return true;
        return extractDates(message).length > 0 && containsAny(message, "原因", "从", "到");
    }

    private boolean isKnowledgeQuestion(String message) {
        return containsAny(
                message,
                "什么", "怎么", "如何", "哪些", "多少", "是否", "能否", "可以吗", "为什么", "为何",
                "规定", "制度", "规则", "流程", "标准", "要求", "条件", "类型", "详细", "怎么办", "如何处理",
                "policy", "rule", "process", "standard", "requirement", "?", "？"
        );
    }

    private boolean isDocumentKnowledgeQuestion(String message) {
        if (containsAny(message, "JD", "岗位", "job")) return false;
        return containsAny(
                message,
                "制度", "政策", "规定", "规则", "流程", "标准", "要求", "条件", "类型", "证明",
                "怎么", "如何", "为什么", "为何", "怎么办", "如何处理", "由哪些部分组成"
        );
    }

    private boolean containsAny(String value, String... terms) { for (String term : terms) if (value.toLowerCase().contains(term.toLowerCase())) return true; return false; }
    private String[] extractDates(String message) {
        Matcher matcher = Pattern.compile("\\d{4}-\\d{2}-\\d{2}").matcher(message);
        List<String> dates = new ArrayList<>(); while (matcher.find() && dates.size() < 2) dates.add(matcher.group()); return dates.toArray(new String[0]);
    }
    private String extractReason(String message) { int index = message.indexOf("\u539f\u56e0"); return index < 0 ? "" : message.substring(index + 2).replace("\uff1a", "").replace(":", "").trim(); }
}
