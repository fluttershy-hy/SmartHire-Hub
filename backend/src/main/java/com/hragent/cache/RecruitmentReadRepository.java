package com.hragent.cache;

import com.hragent.dto.RecruitmentDashboardDTO;
import com.hragent.entity.RecruitJob;
import com.hragent.mapper.RecruitJobMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import java.util.List;
import java.util.Map;

/** Only committed data may enter a shared cache, including calls from Agent transactions. */
@Repository
public class RecruitmentReadRepository {
    private final JdbcTemplate jdbc;
    private final RecruitJobMapper jobs;

    public RecruitmentReadRepository(JdbcTemplate jdbc, RecruitJobMapper jobs) {
        this.jdbc=jdbc; this.jobs=jobs;
    }

    @Transactional(readOnly=true, propagation=Propagation.REQUIRES_NEW, timeout=3)
    public List<RecruitJob> jobs() {
        return jobs.selectList(new com.baomidou.mybatisplus.core.conditions.query.QueryWrapper<RecruitJob>().orderByAsc("id"));
    }

    @Transactional(readOnly=true, propagation=Propagation.REQUIRES_NEW, timeout=3)
    public RecruitmentDashboardDTO dashboard() {
        Map<String,Object> row=jdbc.queryForMap("""
            SELECT (SELECT COUNT(*) FROM recruit_job) AS jobCount,
                   (SELECT COUNT(*) FROM candidate) AS candidateCount,
                   (SELECT COUNT(*) FROM interview_schedule) AS interviewCount,
                   COUNT(*) AS scoreCount, COALESCE(SUM(final_score),0) AS totalScore,
                   COALESCE(SUM(screening_status='RECOMMENDED'),0) AS recommendedCount,
                   COALESCE(SUM(screening_status='PENDING_REVIEW'),0) AS pendingReviewCount,
                   COALESCE(SUM(screening_status='NOT_RECOMMENDED'),0) AS notRecommendedCount,
                   COALESCE(SUM(COALESCE(final_score,0)>=80),0) AS highCount,
                   COALESCE(SUM(COALESCE(final_score,0)>=60 AND COALESCE(final_score,0)<80),0) AS middleCount,
                   COALESCE(SUM(COALESCE(final_score,0)<60),0) AS lowCount
            FROM resume_score
            """);
        var dto=new RecruitmentDashboardDTO();
        dto.setJobCount(number(row,"jobCount")); dto.setCandidateCount(number(row,"candidateCount"));
        dto.setInterviewCount(number(row,"interviewCount")); dto.setRecommendedCount(number(row,"recommendedCount"));
        dto.setPendingReviewCount(number(row,"pendingReviewCount")); dto.setNotRecommendedCount(number(row,"notRecommendedCount"));
        long count=number(row,"scoreCount");
        dto.setAverageScore(count==0 ? 0.0 : Math.round(((Number)row.get("totalScore")).doubleValue()/count*10.0)/10.0);
        dto.setScoreDistribution(Map.of("high",number(row,"highCount"),"middle",number(row,"middleCount"),"low",number(row,"lowCount")));
        return dto;
    }

    private long number(Map<String,Object> row,String key) { return ((Number)row.get(key)).longValue(); }
}
