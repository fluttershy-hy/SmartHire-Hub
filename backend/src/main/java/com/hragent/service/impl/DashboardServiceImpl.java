package com.hragent.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.hragent.dto.RecruitmentDashboardDTO;
import com.hragent.entity.Candidate;
import com.hragent.entity.InterviewSchedule;
import com.hragent.entity.RecruitJob;
import com.hragent.entity.ResumeScore;
import com.hragent.mapper.CandidateMapper;
import com.hragent.mapper.InterviewScheduleMapper;
import com.hragent.mapper.RecruitJobMapper;
import com.hragent.mapper.ResumeScoreMapper;
import com.hragent.service.DashboardService;
import org.springframework.stereotype.Service;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

@Service
public class DashboardServiceImpl implements DashboardService {
    private final RecruitJobMapper recruitJobMapper;
    private final CandidateMapper candidateMapper;
    private final ResumeScoreMapper resumeScoreMapper;
    private final InterviewScheduleMapper interviewScheduleMapper;

    public DashboardServiceImpl(RecruitJobMapper recruitJobMapper,
                                CandidateMapper candidateMapper,
                                ResumeScoreMapper resumeScoreMapper,
                                InterviewScheduleMapper interviewScheduleMapper) {
        this.recruitJobMapper = recruitJobMapper;
        this.candidateMapper = candidateMapper;
        this.resumeScoreMapper = resumeScoreMapper;
        this.interviewScheduleMapper = interviewScheduleMapper;
    }

    @Override
    public RecruitmentDashboardDTO getRecruitmentDashboard() {
        RecruitmentDashboardDTO dto = new RecruitmentDashboardDTO();

        Long jobCount = recruitJobMapper.selectCount(new QueryWrapper<RecruitJob>());
        Long candidateCount = candidateMapper.selectCount(new QueryWrapper<Candidate>());
        Long interviewCount = interviewScheduleMapper.selectCount(new QueryWrapper<InterviewSchedule>());

        List<ResumeScore> scores = resumeScoreMapper.selectList(new QueryWrapper<ResumeScore>());

        long recommended = 0;
        long pending = 0;
        long notRecommended = 0;
        long high = 0;
        long middle = 0;
        long low = 0;
        double totalScore = 0;

        for (ResumeScore score : scores) {
            Double finalScore = score.getFinalScore() == null ? 0 : score.getFinalScore();
            totalScore += finalScore;

            if ("RECOMMENDED".equals(score.getScreeningStatus())) {
                recommended++;
            } else if ("PENDING_REVIEW".equals(score.getScreeningStatus())) {
                pending++;
            } else if ("NOT_RECOMMENDED".equals(score.getScreeningStatus())) {
                notRecommended++;
            }

            if (finalScore >= 80) {
                high++;
            } else if (finalScore >= 60) {
                middle++;
            } else {
                low++;
            }
        }

        Map<String, Long> distribution = new HashMap<>();
        distribution.put("high", high);
        distribution.put("middle", middle);
        distribution.put("low", low);

        dto.setJobCount(jobCount);
        dto.setCandidateCount(candidateCount);
        dto.setInterviewCount(interviewCount);
        dto.setRecommendedCount(recommended);
        dto.setPendingReviewCount(pending);
        dto.setNotRecommendedCount(notRecommended);
        // Sprint2 Review FIX-04: an empty score set has a defined average of zero.
        dto.setAverageScore(scores.isEmpty() ? 0 : Math.round(totalScore / scores.size() * 10.0) / 10.0);
        dto.setScoreDistribution(distribution);

        return dto;
    }
}
