package com.hragent.service.impl;

import com.hragent.cache.RecruitmentReadCache;
import com.hragent.cache.RecruitmentReadCache.Region;
import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.hragent.dto.ResumeParseResultDTO;
import com.hragent.entity.Candidate;
import com.hragent.entity.RecruitJob;
import com.hragent.entity.ResumeProfile;
import com.hragent.entity.ResumeScore;
import com.hragent.mapper.CandidateMapper;
import com.hragent.mapper.RecruitJobMapper;
import com.hragent.mapper.ResumeProfileMapper;
import com.hragent.mapper.ResumeScoreMapper;
import com.hragent.service.ResumeScoreService;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

@Service
public class ResumeScoreServiceImpl implements ResumeScoreService {
    private final com.hragent.resume.tasks.ResumeVersionGuard versionGuard;


    private final CandidateMapper candidateMapper;
    private final RecruitJobMapper recruitJobMapper;
    private final ResumeProfileMapper resumeProfileMapper;
    private final ResumeScoreMapper resumeScoreMapper;
    private final ObjectMapper objectMapper;
    private final RecruitmentReadCache cache;

    public ResumeScoreServiceImpl(CandidateMapper candidateMapper,
                                  RecruitJobMapper recruitJobMapper,
                                  ResumeProfileMapper resumeProfileMapper,
                                  ResumeScoreMapper resumeScoreMapper,
                                  ObjectMapper objectMapper, com.hragent.resume.tasks.ResumeVersionGuard versionGuard, RecruitmentReadCache cache) {
        this.cache=cache;
        this.versionGuard = versionGuard;
        this.candidateMapper = candidateMapper;
        this.recruitJobMapper = recruitJobMapper;
        this.resumeProfileMapper = resumeProfileMapper;
        this.resumeScoreMapper = resumeScoreMapper;
        this.objectMapper = objectMapper;
    }

    @Override
    @org.springframework.transaction.annotation.Transactional(isolation = org.springframework.transaction.annotation.Isolation.READ_COMMITTED)
    public ResumeScore calculateAndSave(Long candidateId) {
        if (candidateId == null) {
            throw new RuntimeException("候选人ID不能为空");
        }
        versionGuard.requirePublished(candidateId);


        Candidate candidate = candidateMapper.selectById(candidateId);
        if (candidate == null) {
            throw new RuntimeException("候选人不存在");
        }

        RecruitJob job = recruitJobMapper.selectById(candidate.getJobId());
        if (job == null) {
            throw new RuntimeException("候选人关联的岗位不存在");
        }

        ResumeProfile profile = findProfileByCandidateId(candidateId);
        if (profile == null) {
            throw new RuntimeException("请先调用 Agent 解析简历，再进行评分");
        }

        ResumeScore score = calculate(candidate, job, profile);
        ResumeScore existing = findScoreByCandidateId(candidateId);
        if (existing == null) resumeScoreMapper.insert(score);
        else {
            score.setId(existing.getId());
            resumeScoreMapper.updateById(score);
        }
        cache.invalidateAfterCommit(Region.DASHBOARD);
        return score;
    }

    @Override
    public ResumeScore calculate(Candidate candidate, RecruitJob job, ResumeProfile profile) {
        List<String> requiredSkills = readStringList(job.getRequiredSkills());
        List<String> preferredSkills = readStringList(job.getPreferredSkills());

        List<ResumeParseResultDTO.SkillItem> skills = readList(
                profile.getSkillsJson(),
                new TypeReference<List<ResumeParseResultDTO.SkillItem>>() {}
        );

        List<ResumeParseResultDTO.ProjectItem> projects = readList(
                profile.getProjectsJson(),
                new TypeReference<List<ResumeParseResultDTO.ProjectItem>>() {}
        );

        List<ResumeParseResultDTO.InternshipItem> internships = readList(
                profile.getInternshipsJson(),
                new TypeReference<List<ResumeParseResultDTO.InternshipItem>>() {}
        );

        List<ResumeParseResultDTO.EducationItem> education = readList(
                profile.getEducationJson(),
                new TypeReference<List<ResumeParseResultDTO.EducationItem>>() {}
        );

        List<String> certificates = readStringList(profile.getCertificatesJson());
        List<String> awards = readStringList(profile.getAwardsJson());

        double skillScore = calcSkillScore(skills, projects, internships, requiredSkills, preferredSkills);
        double projectScore = calcProjectScore(projects, requiredSkills, preferredSkills);
        double experienceScore = calcExperienceScore(internships);
        double educationScore = calcEducationScore(education);
        double bonusScore = calcBonusScore(certificates, awards);
        double deductionScore = calcDeductionScore(candidate, skills);

        double finalScore = skillScore * 0.35
                + projectScore * 0.25
                + experienceScore * 0.15
                + educationScore * 0.15
                + bonusScore
                - deductionScore;

        finalScore = clamp(finalScore, 0, 100);
        ResumeScore score = new ResumeScore();
        score.setCandidateId(candidate.getId());
        score.setJobId(job.getId());
        score.setSkillScore(skillScore);
        score.setProjectScore(projectScore);
        score.setExperienceScore(experienceScore);
        score.setEducationScore(educationScore);
        score.setBonusScore(bonusScore);
        score.setDeductionScore(deductionScore);
        score.setFinalScore(finalScore);
        score.setScreeningStatus(getScreeningStatus(finalScore));

        cache.invalidateAfterCommit(Region.DASHBOARD);
        return score;
    }

    @Override
    public ResumeScore getByCandidateId(Long candidateId) {
        if (candidateId == null) {
            throw new RuntimeException("候选人ID不能为空");
        }

        ResumeScore score = findScoreByCandidateId(candidateId);
        if (score == null) {
            throw new RuntimeException("该候选人还没有评分结果");
        }

        cache.invalidateAfterCommit(Region.DASHBOARD);
        return score;
    }

    @Override
    public List<ResumeScore> listByJobId(Long jobId) {
        if (jobId == null) {
            throw new RuntimeException("岗位ID不能为空");
        }

        QueryWrapper<ResumeScore> wrapper = new QueryWrapper<>();
        wrapper.eq("job_id", jobId);
        wrapper.orderByDesc("final_score");

        return resumeScoreMapper.selectList(wrapper);
    }

    private double calcSkillScore(List<ResumeParseResultDTO.SkillItem> skills,
                                  List<ResumeParseResultDTO.ProjectItem> projects,
                                  List<ResumeParseResultDTO.InternshipItem> internships,
                                  List<String> requiredSkills,
                                  List<String> preferredSkills) {
        Set<String> candidateSkillSet = new HashSet<>();
        for (ResumeParseResultDTO.SkillItem skill : skills) {
            if (skill.getName() != null) {
                candidateSkillSet.add(normalizeKeyword(skill.getName()));
            }
        }

        String evidenceText = joinResumeEvidence(skills, projects, internships);
        double requiredPart = calcMatchRatio(candidateSkillSet, evidenceText, requiredSkills) * 80;
        double preferredPart = calcMatchRatio(candidateSkillSet, evidenceText, preferredSkills) * 20;

        return clamp(requiredPart + preferredPart, 0, 100);
    }

    private double calcProjectScore(List<ResumeParseResultDTO.ProjectItem> projects,
                                    List<String> requiredSkills,
                                    List<String> preferredSkills) {
        if (projects == null || projects.isEmpty()) {
            return 30;
        }

        double bestScore = 50;

        for (ResumeParseResultDTO.ProjectItem project : projects) {
            double score = 50;
            String text = joinProjectText(project).toLowerCase();

            for (String skill : requiredSkills) {
                if (matchesKeyword(text, skill)) {
                    score += 10;
                }
            }

            for (String skill : preferredSkills) {
                if (matchesKeyword(text, skill)) {
                    score += 5;
                }
            }

            if (containsAny(text, "后端", "接口", "数据库", "spring", "mysql")) {
                score += 15;
            }

            bestScore = Math.max(bestScore, score);
        }

        return clamp(bestScore, 0, 100);
    }

    private double calcExperienceScore(List<ResumeParseResultDTO.InternshipItem> internships) {
        if (internships == null || internships.isEmpty()) {
            return 50;
        }

        double bestScore = 70;

        for (ResumeParseResultDTO.InternshipItem internship : internships) {
            String text = ((internship.getPosition() == null ? "" : internship.getPosition())
                    + " " + (internship.getDescription() == null ? "" : internship.getDescription()))
                    .toLowerCase();

            double score = 70;

            if (containsAny(text, "后端", "开发", "java", "spring", "接口", "数据库", "mysql")) {
                score = 90;
            }

            bestScore = Math.max(bestScore, score);
        }

        return clamp(bestScore, 0, 100);
    }

    private double calcEducationScore(List<ResumeParseResultDTO.EducationItem> education) {
        if (education == null || education.isEmpty()) {
            return 60;
        }

        double bestScore = 60;

        for (ResumeParseResultDTO.EducationItem item : education) {
            double score = 60;

            String degree = item.getDegree() == null ? "" : item.getDegree();
            String major = item.getMajor() == null ? "" : item.getMajor();

            if (degree.contains("本科")) {
                score = 80;
            }

            if (degree.contains("硕士")) {
                score = 90;
            }

            if (degree.contains("博士")) {
                score = 95;
            }

            if (containsAny(major, "软件", "计算机", "人工智能", "数据", "网络")) {
                score += 5;
            }

            bestScore = Math.max(bestScore, score);
        }

        return clamp(bestScore, 0, 100);
    }

    private double calcBonusScore(List<String> certificates, List<String> awards) {
        double score = 0;

        if (certificates != null && !certificates.isEmpty()) {
            score += 5;
        }

        if (awards != null && !awards.isEmpty()) {
            score += 5;
        }

        return clamp(score, 0, 10);
    }

    private double calcDeductionScore(Candidate candidate,
                                      List<ResumeParseResultDTO.SkillItem> skills) {
        double score = 0;

        if (candidate.getRawResumeText() == null
                || candidate.getRawResumeText().length() < 100) {
            score += 10;
        }

        if (skills == null || skills.isEmpty()) {
            score += 10;
        }

        return clamp(score, 0, 20);
    }

    private String getScreeningStatus(double finalScore) {
        if (finalScore >= 80) {
            return "RECOMMENDED";
        }

        if (finalScore >= 60) {
            return "PENDING_REVIEW";
        }

        return "NOT_RECOMMENDED";
    }

    private double calcMatchRatio(Set<String> candidateSkillSet, String evidenceText, List<String> targetSkills) {
        if (targetSkills == null || targetSkills.isEmpty()) {
            return 0;
        }

        int matched = 0;

        for (String target : targetSkills) {
            String normalizedTarget = normalizeKeyword(target);
            if (!normalizedTarget.isEmpty()
                    && (candidateSkillSet.contains(normalizedTarget) || matchesKeyword(evidenceText, target))) {
                matched++;
            }
        }

        return matched * 1.0 / targetSkills.size();
    }

    private String joinProjectText(ResumeParseResultDTO.ProjectItem project) {
        StringBuilder sb = new StringBuilder();

        if (project.getName() != null) {
            sb.append(project.getName()).append(" ");
        }

        if (project.getDescription() != null) {
            sb.append(project.getDescription()).append(" ");
        }

        if (project.getEvidence() != null) {
            sb.append(project.getEvidence()).append(" ");
        }

        if (project.getTechnologies() != null) {
            sb.append(String.join(" ", project.getTechnologies())).append(" ");
        }

        if (project.getResponsibilities() != null) {
            sb.append(String.join(" ", project.getResponsibilities())).append(" ");
        }

        return sb.toString();
    }

    private String joinResumeEvidence(List<ResumeParseResultDTO.SkillItem> skills,
                                      List<ResumeParseResultDTO.ProjectItem> projects,
                                      List<ResumeParseResultDTO.InternshipItem> internships) {
        StringBuilder evidence = new StringBuilder();
        for (ResumeParseResultDTO.SkillItem skill : skills) {
            if (skill.getName() != null) evidence.append(skill.getName()).append(' ');
            if (skill.getEvidence() != null) evidence.append(skill.getEvidence()).append(' ');
        }
        for (ResumeParseResultDTO.ProjectItem project : projects) evidence.append(joinProjectText(project)).append(' ');
        for (ResumeParseResultDTO.InternshipItem internship : internships) {
            if (internship.getCompany() != null) evidence.append(internship.getCompany()).append(' ');
            if (internship.getPosition() != null) evidence.append(internship.getPosition()).append(' ');
            if (internship.getDescription() != null) evidence.append(internship.getDescription()).append(' ');
        }
        return evidence.toString();
    }

    private boolean matchesKeyword(String text, String keyword) {
        String normalizedKeyword = normalizeKeyword(keyword);
        return !normalizedKeyword.isEmpty() && normalizeKeyword(text).contains(normalizedKeyword);
    }

    private String normalizeKeyword(String value) {
        if (value == null) return "";
        String normalized = value.toLowerCase(Locale.ROOT).replaceAll("[\\s_\\-./]+", "");
        return switch (normalized) {
            case "springframeworkboot" -> "springboot";
            case "vuejs" -> "vue";
            case "nodejs" -> "node";
            default -> normalized;
        };
    }

    private boolean containsAny(String text, String... keywords) {
        if (text == null) {
            return false;
        }

        for (String keyword : keywords) {
            if (text.contains(keyword.toLowerCase())) {
                return true;
            }
        }

        return false;
    }

    private ResumeProfile findProfileByCandidateId(Long candidateId) {
        QueryWrapper<ResumeProfile> wrapper = new QueryWrapper<>();
        wrapper.eq("candidate_id", candidateId);
        return resumeProfileMapper.selectOne(wrapper);
    }

    private ResumeScore findScoreByCandidateId(Long candidateId) {
        QueryWrapper<ResumeScore> wrapper = new QueryWrapper<>();
        wrapper.eq("candidate_id", candidateId);
        return resumeScoreMapper.selectOne(wrapper);
    }

    private List<String> readStringList(String value) {
        if (value == null || value.trim().isEmpty()) return new ArrayList<>();
        try {
            return objectMapper.readValue(value, new TypeReference<List<String>>() {});
        } catch (Exception ignored) {
            List<String> result = new ArrayList<>();
            for (String part : value.split("[,，、;；|\\r\\n]+")) {
                String skill = part.trim().replaceAll("^[\\[\\\"']+|[\\]\\\"']+$", "");
                if (!skill.isBlank()) result.add(skill);
            }
            return result;
        }
    }

    private <T> List<T> readList(String json, TypeReference<List<T>> typeReference) {
        try {
            if (json == null || json.trim().isEmpty()) {
                return new ArrayList<>();
            }
            return objectMapper.readValue(json, typeReference);
        } catch (Exception e) {
            return new ArrayList<>();
        }
    }

    private double clamp(double value, double min, double max) {
        return Math.max(min, Math.min(max, value));
    }
}
