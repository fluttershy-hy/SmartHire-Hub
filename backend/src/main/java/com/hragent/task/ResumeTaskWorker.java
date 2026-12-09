package com.hragent.task;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;

@Configuration
@EnableScheduling
@ConditionalOnProperty(prefix = "resume.tasks", name = "enabled", havingValue = "true")
public class ResumeTaskWorker {
    private static final Logger LOG = LoggerFactory.getLogger(ResumeTaskWorker.class);
    private final ResumeTaskService tasks;
    private final ResumeTaskProcessor processor;

    public ResumeTaskWorker(ResumeTaskService tasks, ResumeTaskProcessor processor) {
        this.tasks = tasks;
        this.processor = processor;
    }

    @Scheduled(fixedDelayString = "${resume.tasks.poll-delay-ms:1000}")
    public void poll() {
        for (String id : tasks.readyIds()) {
            try { processor.process(id); }
            catch (RuntimeException failure) {
                // A DB outage must not prevent other tasks from being attempted on the next poll.
                LOG.warn("resumeTask taskId={} event=workerFailure failureType={}", id, failure.getClass().getSimpleName());
            }
        }
    }
}
