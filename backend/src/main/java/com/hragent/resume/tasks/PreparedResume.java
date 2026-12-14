package com.hragent.resume.tasks;

import com.hragent.entity.Candidate;
import com.hragent.entity.ResumeProfile;
import com.hragent.entity.ResumeRecommendation;
import com.hragent.entity.ResumeScore;

public record PreparedResume(Candidate candidate, ResumeProfile profile, ResumeScore score,
                             ResumeRecommendation recommendation, String parseSource) {}
