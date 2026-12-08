package com.hragent.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.hragent.dto.CandidateEvaluationDetailDTO;
import com.hragent.dto.CandidateEvaluationListDTO;
import com.hragent.entity.*;
import com.hragent.mapper.*;
import com.hragent.service.CandidateEvaluationService;
import org.springframework.stereotype.Service;

import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;

@Service
public class CandidateEvaluationServiceImpl implements CandidateEvaluationService {

    private final CandidateMapper candidateMapper;
    private final RecruitJobMapper recruitJobMapper;
    private final ResumeProfileMapper resumeProfileMapper;
    private final ResumeScoreMapper resumeScoreMapper;
    private final ResumeRecommendationMapper resumeRecommendationMapper;

    public CandidateEvaluationServiceImpl(CandidateMapper candidateMapper,
                                          RecruitJobMapper recruitJobMapper,
                                          ResumeProfileMapper resumeProfileMapper,
                                          ResumeScoreMapper resumeScoreMapper,
                                          ResumeRecommendationMapper resumeRecommendationMapper) {
        this.candidateMapper = candidateMapper;
        this.recruitJobMapper = recruitJobMapper;
        this.resumeProfileMapper = resumeProfileMapper;
        this.resumeScoreMapper = resumeScoreMapper;
        this.resumeRecommendationMapper = resumeRecommendationMapper;
    }

    @Override
    public List<CandidateEvaluationListDTO> listByJobId(Long jobId) {
        if (jobId == null) {
            throw new RuntimeException("岗位ID不能为空");
        }

        RecruitJob job = recruitJobMapper.selectById(jobId);
        if (job == null) {
            throw new RuntimeException("招聘岗位不存在");
        }

        QueryWrapper<Candidate> wrapper = new QueryWrapper<>();
        wrapper.eq("job_id", jobId);
        List<Candidate> candidates = candidateMapper.selectList(wrapper);

        return candidates.stream()
                .map(candidate -> buildListItem(candidate, job))
                .sorted(Comparator.comparing(
                        CandidateEvaluationListDTO::getFinalScore,
                        Comparator.nullsLast(Comparator.reverseOrder())
                ))
                .collect(Collectors.toList());
    }

    @Override
    public CandidateEvaluationDetailDTO getDetail(Long candidateId) {
        if (candidateId == null) {
            throw new RuntimeException("候选人ID不能为空");
        }

        Candidate candidate = candidateMapper.selectById(candidateId);
        if (candidate == null) {
            throw new RuntimeException("候选人不存在");
        }

        RecruitJob job = recruitJobMapper.selectById(candidate.getJobId());

        CandidateEvaluationDetailDTO detail = new CandidateEvaluationDetailDTO();
        detail.setCandidate(candidate);
        detail.setJob(job);
        detail.setResumeProfile(findProfile(candidateId));
        detail.setResumeScore(findScore(candidateId));
        detail.setRecommendation(findRecommendation(candidateId));

        return detail;
    }

    private CandidateEvaluationListDTO buildListItem(Candidate candidate, RecruitJob job) {
        ResumeScore score = findScore(candidate.getId());
        ResumeRecommendation recommendation = findRecommendation(candidate.getId());

        CandidateEvaluationListDTO dto = new CandidateEvaluationListDTO();
        dto.setCandidateId(candidate.getId());
        dto.setCandidateName(candidate.getName());
        dto.setPhone(candidate.getPhone());
        dto.setEmail(candidate.getEmail());
        dto.setJobId(candidate.getJobId());
        dto.setJobTitle(job.getJobTitle());

        if (score != null) {
            dto.setFinalScore(score.getFinalScore());
            dto.setScreeningStatus(score.getScreeningStatus());
            dto.setSkillScore(score.getSkillScore());
            dto.setProjectScore(score.getProjectScore());
            dto.setExperienceScore(score.getExperienceScore());
            dto.setEducationScore(score.getEducationScore());
        } else {
            dto.setScreeningStatus("未评分");
        }

        if (recommendation != null) {
            dto.setRecommendationSummary(recommendation.getRecommendationReason());
        } else {
            dto.setRecommendationSummary("暂无推荐理由");
        }

        return dto;
    }

    private ResumeProfile findProfile(Long candidateId) {
        QueryWrapper<ResumeProfile> wrapper = new QueryWrapper<>();
        wrapper.eq("candidate_id", candidateId);
        return resumeProfileMapper.selectOne(wrapper);
    }

    private ResumeScore findScore(Long candidateId) {
        QueryWrapper<ResumeScore> wrapper = new QueryWrapper<>();
        wrapper.eq("candidate_id", candidateId);
        return resumeScoreMapper.selectOne(wrapper);
    }

    private ResumeRecommendation findRecommendation(Long candidateId) {
        QueryWrapper<ResumeRecommendation> wrapper = new QueryWrapper<>();
        wrapper.eq("candidate_id", candidateId);
        return resumeRecommendationMapper.selectOne(wrapper);
    }
}