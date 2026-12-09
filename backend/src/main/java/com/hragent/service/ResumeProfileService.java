package com.hragent.service;

import com.hragent.entity.ResumeProfile;
import com.hragent.dto.ResumeParseResultDTO;

public interface ResumeProfileService {

    ResumeProfile parseAndSave(Long candidateId);

    /** Performs optional Agent I/O without writing business data. */
    ResumeParseResultDTO prepareParse(Long candidateId);

    /** Persists a previously computed result; performs no external calls. */
    ResumeProfile saveParsed(Long candidateId, ResumeParseResultDTO result);

    ResumeProfile getByCandidateId(Long candidateId);
}
