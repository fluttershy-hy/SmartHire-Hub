package com.hragent.task;

import com.hragent.dto.CandidateCreateDTO;
import com.hragent.dto.ResumeExplainResultDTO;
import com.hragent.dto.ResumeParseResultDTO;
import com.hragent.service.*;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class ResumeTaskProcessor {
    private static final Logger LOG = LoggerFactory.getLogger(ResumeTaskProcessor.class);
    private final ResumeTaskService tasks;
    private final CandidateService candidates;
    private final ResumeDocumentTextExtractor extractor;
    private final ResumeProfileService profiles;
    private final ResumeScoreService scores;
    private final ResumeRecommendationService recommendations;
    private final ResumeIngestionService ingestion;

    public ResumeTaskProcessor(ResumeTaskService tasks, CandidateService candidates,
                               ResumeDocumentTextExtractor extractor, ResumeProfileService profiles,
                               ResumeScoreService scores, ResumeRecommendationService recommendations,
                               ResumeIngestionService ingestion) {
        this.tasks = tasks;
        this.candidates = candidates;
        this.extractor = extractor;
        this.profiles = profiles;
        this.scores = scores;
        this.recommendations = recommendations;
        this.ingestion = ingestion;
    }

    /** One stage per claim. Agent I/O finishes before the fenced transaction begins. */
    public boolean process(String taskId) {
        ResumeTask task = tasks.claim(taskId);
        if (task == null) return false;
        long started = System.nanoTime();
        try {
            if (tasks.attemptsExhausted(task)) throw new IllegalStateException("Stage attempt limit reached");
            switch (task.getStage()) {
                case "CREATE_CANDIDATE" -> tasks.commitStage(task, current -> {
                    CandidateCreateDTO input = new CandidateCreateDTO();
                    input.setJobId(current.getJobId());
                    input.setName(extractor.guessCandidateName(current.getResumeText(), current.getFileName()));
                    input.setResumeFileUrl(current.getFileName());
                    input.setRawResumeText(current.getResumeText());
                    current.setCandidateId(candidates.createCandidate(input).getId());
                    advance(current, "PARSE");
                });
                case "PARSE" -> {
                    ResumeParseResultDTO result = profiles.prepareParse(task.getCandidateId());
                    tasks.commitStage(task, current -> {
                        profiles.saveParsed(current.getCandidateId(), result);
                        advance(current, "SCORE");
                    });
                }
                case "SCORE" -> tasks.commitStage(task, current -> {
                    scores.calculateAndSave(current.getCandidateId());
                    advance(current, "EXPLAIN");
                });
                case "EXPLAIN" -> {
                    ResumeExplainResultDTO result = recommendations.prepareExplanation(task.getCandidateId());
                    tasks.commitStage(task, current -> {
                        recommendations.saveExplanation(current.getCandidateId(), result);
                        current.setResultJson(tasks.resultJson(ingestion.readProcessingResult(current.getCandidateId(),
                                current.getFileName(), current.getSourceChannel(), current.getReceiver())));
                        current.setStage("COMPLETE");
                        current.setStatus("SUCCEEDED");
                    });
                }
                default -> throw new IllegalStateException("Unknown task stage");
            }
        } catch (RuntimeException failure) {
            tasks.fail(task, failure);
        } finally {
            LOG.info("resumeTask taskId={} event=stageFinished stage={} elapsedMs={}",
                    taskId, task.getStage(), (System.nanoTime() - started) / 1_000_000);
        }
        return true;
    }

    private void advance(ResumeTask task, String stage) {
        task.setStage(stage);
        task.setStatus("QUEUED");
    }
}
