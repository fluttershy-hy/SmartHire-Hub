package com.hragent.resume.tasks;

import com.hragent.cache.RecruitmentReadCache;
import com.hragent.cache.RecruitmentReadCache.Region;
import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.hragent.entity.*;
import com.hragent.mapper.*;
import com.hragent.service.ResumeIngestionService;
import org.springframework.stereotype.Service;
import java.util.Map;

/** Invoked only inside the task store's fenced publication transaction. */
@Service
public class ResumePublication {
    private final CandidateMapper candidates;
    private final ResumeProfileMapper profiles;
    private final ResumeScoreMapper scores;
    private final ResumeRecommendationMapper recommendations;
    private final ResumeIngestionService assembler;
    private final RecruitmentReadCache cache;

    public ResumePublication(CandidateMapper candidates, ResumeProfileMapper profiles, ResumeScoreMapper scores,
                             ResumeRecommendationMapper recommendations, ResumeIngestionService assembler, RecruitmentReadCache cache) {
        this.cache=cache;
        this.candidates = candidates;
        this.profiles = profiles;
        this.scores = scores;
        this.recommendations = recommendations;
        this.assembler = assembler;
    }

    public Map<String,Object> publish(PreparedResume prepared, RecruitJob job, String fileName,
                                     String sourceChannel, String receiver) {
        Candidate candidate = prepared.candidate();
        // Full replacement also clears obsolete contact fields absent in the new version.
        int updated = candidates.update(null, new com.baomidou.mybatisplus.core.conditions.update.UpdateWrapper<Candidate>()
                .eq("id", candidate.getId()).eq("job_id", job.getId())
                .set("name", candidate.getName()).set("phone", candidate.getPhone())
                .set("email", candidate.getEmail()).set("resume_file_url", candidate.getResumeFileUrl())
                .set("raw_resume_text", candidate.getRawResumeText()));
        if (updated != 1) throw new IllegalStateException("候选人所属岗位已更新");
        ResumeProfile profile = prepared.profile();
        ResumeProfile previousProfile = profiles.selectOne(new QueryWrapper<ResumeProfile>().eq("candidate_id", candidate.getId()));
        if (previousProfile == null) profiles.insert(profile);
        else { profile.setId(previousProfile.getId()); profiles.updateById(profile); }
        ResumeScore score = prepared.score();
        ResumeScore previousScore = scores.selectOne(new QueryWrapper<ResumeScore>().eq("candidate_id", candidate.getId()));
        if (previousScore == null) scores.insert(score);
        else { score.setId(previousScore.getId()); scores.updateById(score); }
        ResumeRecommendation recommendation = prepared.recommendation();
        ResumeRecommendation previous = recommendations.selectOne(new QueryWrapper<ResumeRecommendation>()
                .eq("candidate_id", candidate.getId()).eq("job_id", job.getId()));
        if (previous == null) recommendations.insert(recommendation);
        else { recommendation.setId(previous.getId()); recommendations.updateById(recommendation); }
        cache.invalidateAfterCommit(Region.DASHBOARD);
        return assembler.buildProcessingResult(candidate, job, fileName, sourceChannel, receiver, profile, score, recommendation);
    }
}
