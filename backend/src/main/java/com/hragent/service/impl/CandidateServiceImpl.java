package com.hragent.service.impl;

import com.hragent.cache.RecruitmentReadCache;
import com.hragent.cache.RecruitmentReadCache.Region;
import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.hragent.dto.CandidateCreateDTO;
import com.hragent.entity.Candidate;
import com.hragent.entity.RecruitJob;
import com.hragent.mapper.CandidateMapper;
import com.hragent.mapper.RecruitJobMapper;
import com.hragent.service.CandidateService;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
public class CandidateServiceImpl implements CandidateService {

    private final CandidateMapper candidateMapper;
    private final RecruitmentReadCache cache;
    private final RecruitJobMapper recruitJobMapper;

    public CandidateServiceImpl(CandidateMapper candidateMapper,
                                RecruitJobMapper recruitJobMapper, RecruitmentReadCache cache) {
        this.cache=cache;
        this.candidateMapper = candidateMapper;
        this.recruitJobMapper = recruitJobMapper;
    }

    @Override
    public Candidate createCandidate(CandidateCreateDTO dto) {
        if (dto == null) {
            throw new RuntimeException("候选人信息不能为空");
        }

        if (dto.getJobId() == null) {
            throw new RuntimeException("岗位ID不能为空");
        }

        if (dto.getName() == null || dto.getName().trim().isEmpty()) {
            throw new RuntimeException("候选人姓名不能为空");
        }

        if (dto.getRawResumeText() == null
                || dto.getRawResumeText().trim().isEmpty()) {
            throw new RuntimeException("简历文本不能为空");
        }

        RecruitJob job = recruitJobMapper.selectById(dto.getJobId());

        if (job == null) {
            throw new RuntimeException("招聘岗位不存在");
        }

        Candidate candidate = new Candidate();
        candidate.setJobId(dto.getJobId());
        candidate.setName(dto.getName());
        candidate.setPhone(dto.getPhone());
        candidate.setEmail(dto.getEmail());
        candidate.setResumeFileUrl(dto.getResumeFileUrl());
        candidate.setRawResumeText(dto.getRawResumeText());

        candidateMapper.insert(candidate);
        cache.invalidateAfterCommit(Region.DASHBOARD);

        return candidate;
    }

    @Override
    public Candidate getCandidateById(Long id) {
        if (id == null) {
            throw new RuntimeException("候选人ID不能为空");
        }

        Candidate candidate = candidateMapper.selectById(id);

        if (candidate == null) {
            throw new RuntimeException("候选人不存在");
        }

        return candidate;
    }

    @Override
    public List<Candidate> listByJobId(Long jobId) {
        if (jobId == null) {
            throw new RuntimeException("岗位ID不能为空");
        }

        RecruitJob job = recruitJobMapper.selectById(jobId);

        if (job == null) {
            throw new RuntimeException("招聘岗位不存在");
        }

        QueryWrapper<Candidate> wrapper = new QueryWrapper<>();
        wrapper.eq("job_id", jobId);
        wrapper.orderByDesc("created_time");

        return candidateMapper.selectList(wrapper);
    }
}