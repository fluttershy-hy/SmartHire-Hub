package com.hragent.service.impl;

import com.hragent.cache.RecruitmentReadCache;
import com.hragent.dto.RecruitmentDashboardDTO;
import com.hragent.service.DashboardService;
import org.springframework.stereotype.Service;

@Service
public class DashboardServiceImpl implements DashboardService {
    private final RecruitmentReadCache cache;
    public DashboardServiceImpl(RecruitmentReadCache cache) { this.cache=cache; }
    @Override
    public RecruitmentDashboardDTO getRecruitmentDashboard() { return cache.dashboard(); }
}
