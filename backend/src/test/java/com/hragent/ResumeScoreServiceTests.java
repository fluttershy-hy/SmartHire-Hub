package com.hragent;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.hragent.entity.Candidate;
import com.hragent.entity.RecruitJob;
import com.hragent.entity.ResumeProfile;
import com.hragent.entity.ResumeScore;
import com.hragent.mapper.CandidateMapper;
import com.hragent.mapper.RecruitJobMapper;
import com.hragent.mapper.ResumeProfileMapper;
import com.hragent.mapper.ResumeScoreMapper;
import com.hragent.service.impl.ResumeScoreServiceImpl;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class ResumeScoreServiceTests {

    @Test
    void scoresCommaSeparatedJdSkillsFoundInProjectAndInternshipEvidence() {
        CandidateMapper candidateMapper = mock(CandidateMapper.class);
        RecruitJobMapper jobMapper = mock(RecruitJobMapper.class);
        ResumeProfileMapper profileMapper = mock(ResumeProfileMapper.class);
        ResumeScoreMapper scoreMapper = mock(ResumeScoreMapper.class);
        ResumeScoreServiceImpl service = new ResumeScoreServiceImpl(
                candidateMapper, jobMapper, profileMapper, scoreMapper, new ObjectMapper(), mock(com.hragent.resume.tasks.ResumeVersionGuard.class), mock(com.hragent.cache.RecruitmentReadCache.class));

        Candidate candidate = new Candidate();
        candidate.setId(9L);
        candidate.setJobId(3L);
        candidate.setRawResumeText("Detailed candidate profile with Java, Spring Boot, MySQL, SQL, project delivery, "
                + "internship responsibilities, service API development, database optimization, and team collaboration.");
        RecruitJob job = new RecruitJob();
        job.setId(3L);
        job.setRequiredSkills("Java, SpringBoot, MySQL, SQL");
        job.setPreferredSkills("Redis，Docker");
        ResumeProfile profile = new ResumeProfile();
        profile.setSkillsJson("[{\"name\":\"Java\"}]");
        profile.setProjectsJson("[{\"name\":\"Recruitment platform\",\"description\":\"Spring Boot MySQL SQL API\",\"technologies\":[\"Spring Boot\",\"MySQL\",\"SQL\"]}]");
        profile.setInternshipsJson("[{\"company\":\"Example Tech\",\"position\":\"Backend intern\",\"description\":\"Java API development\"}]");
        profile.setEducationJson("[]");
        profile.setCertificatesJson("[]");
        profile.setAwardsJson("[]");

        when(candidateMapper.selectById(9L)).thenReturn(candidate);
        when(jobMapper.selectById(3L)).thenReturn(job);
        when(profileMapper.selectOne(any())).thenReturn(profile);
        when(scoreMapper.selectOne(any())).thenReturn(null);

        ResumeScore result = service.calculateAndSave(9L);

        assertThat(result.getSkillScore()).isEqualTo(80.0);
        assertThat(result.getProjectScore()).isGreaterThanOrEqualTo(90.0);
        assertThat(result.getExperienceScore()).isEqualTo(90.0);
        assertThat(result.getFinalScore()).isGreaterThan(70.0);
        ArgumentCaptor<ResumeScore> saved = ArgumentCaptor.forClass(ResumeScore.class);
        verify(scoreMapper).insert(saved.capture());
        assertThat(saved.getValue().getScreeningStatus()).isEqualTo("PENDING_REVIEW");
    }
}
