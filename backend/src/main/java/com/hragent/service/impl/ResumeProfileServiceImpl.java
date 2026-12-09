package com.hragent.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.hragent.dto.ResumeParseRequestDTO;
import com.hragent.dto.ResumeParseResultDTO;
import com.hragent.entity.Candidate;
import com.hragent.entity.RecruitJob;
import com.hragent.entity.ResumeProfile;
import com.hragent.mapper.CandidateMapper;
import com.hragent.mapper.RecruitJobMapper;
import com.hragent.mapper.ResumeProfileMapper;
import com.hragent.service.ResumeAgentClient;
import com.hragent.service.LocalResumeParser;
import com.hragent.service.ResumeProfileService;
import org.springframework.stereotype.Service;

@Service
public class ResumeProfileServiceImpl implements ResumeProfileService {

    private final CandidateMapper candidateMapper;
    private final RecruitJobMapper recruitJobMapper;
    private final ResumeProfileMapper resumeProfileMapper;
    private final ResumeAgentClient resumeAgentClient;
    private final LocalResumeParser localResumeParser;
    private final ObjectMapper objectMapper;

    public ResumeProfileServiceImpl(CandidateMapper candidateMapper,
                                    RecruitJobMapper recruitJobMapper,
                                    ResumeProfileMapper resumeProfileMapper,
                                    ResumeAgentClient resumeAgentClient,
                                    LocalResumeParser localResumeParser,
                                    ObjectMapper objectMapper) {
        this.candidateMapper = candidateMapper;
        this.recruitJobMapper = recruitJobMapper;
        this.resumeProfileMapper = resumeProfileMapper;
        this.resumeAgentClient = resumeAgentClient;
        this.localResumeParser = localResumeParser;
        this.objectMapper = objectMapper;
    }

    @Override
    public ResumeProfile parseAndSave(Long candidateId) {
        return saveParsed(candidateId, prepareParse(candidateId));
    }

    @Override
    public ResumeParseResultDTO prepareParse(Long candidateId) {
        if (candidateId == null) {
            throw new RuntimeException("候选人ID不能为空");
        }

        Candidate candidate = candidateMapper.selectById(candidateId);
        if (candidate == null) {
            throw new RuntimeException("候选人不存在");
        }

        if (candidate.getRawResumeText() == null
                || candidate.getRawResumeText().trim().isEmpty()) {
            throw new RuntimeException("候选人简历文本为空，无法解析");
        }

        RecruitJob job = recruitJobMapper.selectById(candidate.getJobId());
        if (job == null) {
            throw new RuntimeException("候选人关联的岗位不存在");
        }

        ResumeParseRequestDTO requestDTO = new ResumeParseRequestDTO();
        requestDTO.setJobId(job.getId());
        requestDTO.setCandidateId(candidate.getId());
        requestDTO.setJobTitle(job.getJobTitle());
        requestDTO.setJobDescription(job.getJobDescription());
        requestDTO.setResumeText(candidate.getRawResumeText());

        ResumeParseResultDTO resultDTO = parseResume(requestDTO);

        validateResult(candidateId, resultDTO);
        return resultDTO;
    }

    private void validateResult(Long candidateId, ResumeParseResultDTO resultDTO) {

        if (resultDTO == null) {
            throw new RuntimeException("Agent 返回结果为空");
        }

        if (resultDTO.getCandidateId() == null
                || !resultDTO.getCandidateId().equals(candidateId)) {
            throw new RuntimeException("Agent 返回的候选人ID不一致");
        }
    }

    @Override
    public ResumeProfile saveParsed(Long candidateId, ResumeParseResultDTO resultDTO) {
        validateResult(candidateId, resultDTO);
        Candidate candidate = candidateMapper.selectById(candidateId);
        if (candidate == null) throw new IllegalArgumentException("候选人不存在");

        updateCandidateContact(candidate, resultDTO);

        ResumeProfile profile = findProfileByCandidateId(candidateId);
        if (profile == null) {
            profile = new ResumeProfile();
            profile.setCandidateId(candidateId);
        }

        profile.setEducationJson(toJson(resultDTO.getEducation()));
        profile.setSkillsJson(toJson(resultDTO.getSkills()));
        profile.setProjectsJson(toJson(resultDTO.getProjects()));
        profile.setInternshipsJson(toJson(resultDTO.getInternships()));
        profile.setCertificatesJson(toJson(resultDTO.getCertificates()));
        profile.setAwardsJson(toJson(resultDTO.getAwards()));
        profile.setJdRelatedEvidenceJson(toJson(resultDTO.getJdRelatedEvidence()));

        if (profile.getId() == null) {
            resumeProfileMapper.insert(profile);
        } else {
            resumeProfileMapper.updateById(profile);
        }

        return profile;
    }

    private ResumeParseResultDTO parseResume(ResumeParseRequestDTO requestDTO) {
        try {
            ResumeParseResultDTO agentResult = resumeAgentClient.parseResume(requestDTO);
            if (agentResult != null) {
                return agentResult;
            }
        } catch (RuntimeException ignored) {
            // The deterministic local parser keeps resume intake available when the optional Agent is offline.
        }
        return localResumeParser.parse(requestDTO);
    }

    private void updateCandidateContact(Candidate candidate, ResumeParseResultDTO resultDTO) {
        boolean changed = false;
        if (hasText(resultDTO.getCandidateName()) && !resultDTO.getCandidateName().equals(candidate.getName())) {
            candidate.setName(resultDTO.getCandidateName());
            changed = true;
        }
        if (resultDTO.getContact() != null) {
            if (hasText(resultDTO.getContact().getPhone()) && !resultDTO.getContact().getPhone().equals(candidate.getPhone())) {
                candidate.setPhone(resultDTO.getContact().getPhone());
                changed = true;
            }
            if (hasText(resultDTO.getContact().getEmail()) && !resultDTO.getContact().getEmail().equals(candidate.getEmail())) {
                candidate.setEmail(resultDTO.getContact().getEmail());
                changed = true;
            }
        }
        if (changed) {
            candidateMapper.updateById(candidate);
        }
    }

    @Override
    public ResumeProfile getByCandidateId(Long candidateId) {
        if (candidateId == null) {
            throw new RuntimeException("候选人ID不能为空");
        }

        ResumeProfile profile = findProfileByCandidateId(candidateId);
        if (profile == null) {
            throw new RuntimeException("该候选人还没有结构化简历信息");
        }

        return profile;
    }

    private ResumeProfile findProfileByCandidateId(Long candidateId) {
        QueryWrapper<ResumeProfile> wrapper = new QueryWrapper<>();
        wrapper.eq("candidate_id", candidateId);
        return resumeProfileMapper.selectOne(wrapper);
    }

    private String toJson(Object data) {
        try {
            if (data == null) {
                return "[]";
            }
            return objectMapper.writeValueAsString(data);
        } catch (Exception e) {
            throw new RuntimeException("JSON转换失败：" + e.getMessage());
        }
    }

    private boolean hasText(String value) {
        return value != null && !value.isBlank();
    }
}
