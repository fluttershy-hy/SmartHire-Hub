package com.hragent.resume.tasks;

import jakarta.annotation.PreDestroy;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import java.util.UUID;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;

@Component
@ConditionalOnProperty(name="resume.tasks.worker-enabled", havingValue="true", matchIfMissing=true)
public class ResumeTaskWorker {
    private static final Logger LOG = LoggerFactory.getLogger(ResumeTaskWorker.class);
    private final ResumeTaskStore store;
    private final ResumeComputation computation;
    private final String workerId = UUID.randomUUID().toString();
    private final Semaphore capacity;
    private final ExecutorService workers;
    private final ScheduledExecutorService heartbeats;
    private final long timeoutNanos;
    private final AtomicBoolean closed = new AtomicBoolean();

    public ResumeTaskWorker(ResumeTaskStore store, ResumeComputation computation,
            @Value("${resume.tasks.concurrency:2}") int concurrency,
            @Value("${resume.tasks.execution-timeout-seconds:120}") int timeoutSeconds) {
        if (concurrency < 1 || concurrency > 16 || timeoutSeconds < 1)
            throw new IllegalArgumentException("Invalid resume worker limits");
        this.store = store;
        this.computation = computation;
        capacity = new Semaphore(concurrency);
        workers = Executors.newFixedThreadPool(concurrency, runnable -> {
            Thread thread = new Thread(runnable, "resume-worker-" + workerId);
            thread.setDaemon(true);
            return thread;
        });
        heartbeats = Executors.newScheduledThreadPool(1, runnable -> {
            Thread thread = new Thread(runnable, "resume-heartbeat-" + workerId);
            thread.setDaemon(true);
            return thread;
        });
        timeoutNanos = TimeUnit.SECONDS.toNanos(timeoutSeconds);
    }

    @Scheduled(fixedDelayString="${resume.tasks.poll-ms:1000}")
    public void poll() {
        while (!closed.get() && capacity.tryAcquire()) {
            try {
                ResumeTaskStore.Claim claim = store.claim(workerId);
                if (claim == null) { capacity.release(); return; }
                workers.execute(() -> run(claim));
            } catch (RuntimeException error) {
                capacity.release();
                LOG.warn("Resume task claim failed type={}", error.getClass().getSimpleName());
                return;
            }
        }
    }

    private void run(ResumeTaskStore.Claim claim) {
        long started = System.nanoTime();
        Thread thread = Thread.currentThread();
        AtomicBoolean owned = new AtomicBoolean(true);
        long period = Math.max(500, store.leaseSeconds() * 1000L / 3);
        ScheduledFuture<?> renewal = heartbeats.scheduleWithFixedDelay(() -> {
            if (!owned.get() || closed.get()) return;
            try {
                if (System.nanoTime() - started > timeoutNanos) {
                    owned.set(false);
                    store.fail(claim, "EXECUTION_TIMEOUT", true);
                    thread.interrupt();
                } else if (!store.heartbeat(claim)) {
                    owned.set(false);
                    thread.interrupt();
                }
            } catch (RuntimeException error) {
                // A failed renewal never grants ownership. Publication checks the DB lease again.
                LOG.warn("Resume task heartbeat failed taskId={} generation={} type={}",
                        claim.taskId(), claim.generation(), error.getClass().getSimpleName());
            }
        }, period, period, TimeUnit.MILLISECONDS);
        LOG.info("Resume task started taskId={} generation={} attempt={}", claim.taskId(), claim.generation(), claim.attempt());
        try {
            PreparedResume prepared = computation.compute(claim.candidate(), claim.job(), claim.attempt(), claim.maxAttempts());
            if (owned.get() && !closed.get()) {
                if (System.nanoTime() - started > timeoutNanos) store.fail(claim, "EXECUTION_TIMEOUT", true);
                else {
                    boolean published = store.publish(claim, prepared);
                    LOG.info("Resume task publication taskId={} generation={} accepted={}", claim.taskId(), claim.generation(), published);
                }
            }
        } catch (RuntimeException error) {
            if (owned.get() && !closed.get()) {
                try { store.fail(claim, error.getClass().getSimpleName(), ResumeComputation.isRetryable(error)); }
                catch (RuntimeException storageError) {
                    LOG.warn("Resume task failure persistence deferred to lease recovery taskId={} type={}",
                            claim.taskId(), storageError.getClass().getSimpleName());
                }
            }
        } finally {
            owned.set(false);
            renewal.cancel(false);
            Thread.interrupted();
            capacity.release();
        }
    }

    @PreDestroy
    public void close() {
        closed.set(true);
        heartbeats.shutdownNow();
        workers.shutdownNow();
    }
}
