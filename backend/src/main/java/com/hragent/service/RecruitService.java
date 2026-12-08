package com.hragent.service;

import com.hragent.dto.RecruitCreateDTO;
import com.hragent.entity.RecruitJob;

import java.util.List;
import org.springframework.web.multipart.MultipartFile;

public interface RecruitService {

    RecruitJob createRecruitJob(RecruitCreateDTO recruitCreateDTO);

    RecruitJob updateRecruitJob(Long jobId, RecruitCreateDTO recruitCreateDTO);

    RecruitJob importRecruitJob(MultipartFile file);

    List<RecruitJob> listRecruitJobs();
}
