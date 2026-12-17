package vn.terrawatch.core.service;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.core.task.TaskExecutor;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.stereotype.Service;
import vn.terrawatch.core.client.AiServiceClient;
import vn.terrawatch.core.entity.ForecastRun;
import vn.terrawatch.core.entity.ForecastRun.JobStatus;
import vn.terrawatch.core.event.EventPublisher;
import vn.terrawatch.core.repository.ForecastRunJpaRepository;

import java.time.OffsetDateTime;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;

/**
 * Story 4.1: Persisted forecast job orchestration.
 * DB-first, event-second. Never fabricate forecasts.
 */
@Service
public class ForecastJobService {

    private static final Logger log = LoggerFactory.getLogger(ForecastJobService.class);

    private final ForecastRunJpaRepository repo;
    private final AiServiceClient aiClient;
    private final EventPublisher events;
    private final TaskExecutor executor;
    private final LiveUpdateHub live;

    public ForecastJobService(ForecastRunJpaRepository repo, AiServiceClient aiClient, EventPublisher events,
                              @Qualifier("applicationTaskExecutor") TaskExecutor executor, LiveUpdateHub live) {
        this.repo = repo;
        this.aiClient = aiClient;
        this.events = events;
        this.executor = executor;
        this.live = live;
    }

    /**
     * Create a forecast job. Idempotent: same key returns existing run.
     * Not transactional (Story 4.47): saveAndFlush commits on its own, so the event and the run start see a committed row.
     * Do not call it inside a caller's transaction: the event and the run would then go out before that transaction commits.
     * @return the persisted ForecastRun (PENDING or existing)
     */
    public ForecastRun createJob(String unitId, String unitVersion, UUID snapshotId,
                                 String modelVersion, String thresholdVersion) {
        var run = new ForecastRun();
        run.setUnitId(unitId);
        run.setUnitVersion(unitVersion);
        run.setSnapshotId(snapshotId);
        run.setModelVersion(modelVersion);
        run.setThresholdVersion(thresholdVersion);
        OffsetDateTime now = OffsetDateTime.now().truncatedTo(java.time.temporal.ChronoUnit.HOURS);
        run.setIssuedAt(now);
        run.setValidFrom(now);
        run.setValidUntil(now.plusHours(24));
        run.generateIdempotencyKey();

        // Idempotency check
        Optional<ForecastRun> existing = repo.findByIdempotencyKey(run.getIdempotencyKey());
        if (existing.isPresent()) {
            log.info("Idempotent hit: returning existing run {} for key {}", existing.get().getRunId(), run.getIdempotencyKey());
            return existing.get();
        }

        run.setJobStatus(JobStatus.PENDING);
        ForecastRun saved;
        try {
            saved = repo.saveAndFlush(run);
        } catch (DataIntegrityViolationException e) { // a concurrent create with the same key won the unique index
            return repo.findByIdempotencyKey(run.getIdempotencyKey()).orElseThrow(() -> e);
        }
        log.info("Created forecast job {} for unit {} (PENDING)", saved.getRunId(), unitId);

        // Optional Redis wakeup — non-fatal
        try {
            events.publishEvent("RAINFALL_INPUTS_UPDATED", Map.of("run_id", saved.getRunId().toString(), "unit_id", unitId));
        } catch (Exception e) {
            log.warn("Redis notification failed (non-fatal): {}", e.getMessage());
        }

        // Start now instead of waiting for the recovery poller; the poller stays the safety net.
        UUID runId = saved.getRunId();
        executor.execute(() -> {
            try {
                executeJob(runId);
                live.publish("queue");
            } catch (Exception e) {
                log.error("Immediate run of job {} failed: {}", runId, e.getMessage());
            }
        });
        return saved;
    }

    /**
     * Execute a pending/failed forecast job: call AI, persist result, then notify.
     * DB-first, event-second. Never fabricate.
     * Not transactional (Story 4.47): each save commits, so the claim survives an AI failure and no transaction spans the AI call.
     * Do not call it inside a caller's transaction: the claim would roll back with it and the AI call would hold it open.
     */
    public ForecastRun executeJob(UUID runId) {
        ForecastRun run = repo.findById(runId).orElseThrow(() ->
                new IllegalArgumentException("Forecast run not found: " + runId));

        if (run.getJobStatus() == JobStatus.COMPLETED) {
            log.info("Job {} already completed, skipping", runId);
            return run;
        }

        if (run.getRetryCount() >= run.getMaxRetries()) {
            log.warn("Job {} exceeded max retries ({}), marking FAILED", runId, run.getMaxRetries());
            run.setJobStatus(JobStatus.FAILED);
            run.setLastError("Max retries exceeded");
            return repo.save(run);
        }

        // Mark RUNNING (committed before the AI call: the retry count survives any later failure)
        // shortcut: no row lock on the claim; the immediate task and the poller both run one job only if an AI call outlives
        // the 5-min stuck timeout (read timeout is 30 s). Add a conditional UPDATE ... WHERE job_status claim if that changes.
        run.setJobStatus(JobStatus.RUNNING);
        run.setStartedAt(OffsetDateTime.now());
        run.setRetryCount(run.getRetryCount() + 1);
        repo.save(run);

        // Call AI service
        Map<String, Object> aiRequest = Map.of(
                "schema_version", "rainfall-terrain-24h.v1",
                "snapshot_id", run.getSnapshotId() != null ? run.getSnapshotId().toString() : "",
                "assessment_unit_id", run.getUnitId(),
                "assessment_unit_version", run.getUnitVersion(),
                "issued_at", run.getIssuedAt().toString(),
                "horizon_hours", run.getHorizonHours(),
                "model_version", run.getModelVersion()
        );

        Map<String, Object> aiResult = aiClient.requestForecast(aiRequest);

        if (aiResult == null) {
            // AI unavailable — persist unavailable, do NOT fabricate
            run.setJobStatus(JobStatus.UNAVAILABLE);
            run.setAvailability("unavailable");
            run.setUnavailabilityReason("AI service unavailable (circuit breaker)");
            run.setCompletedAt(OffsetDateTime.now());
            ForecastRun saved = repo.save(run);
            log.warn("Job {} marked UNAVAILABLE: AI service down", runId);
            return saved;
        }

        // Persist AI result BEFORE notification
        run.setJobStatus(JobStatus.COMPLETED);
        run.setCompletedAt(OffsetDateTime.now());
        run.setAvailability(String.valueOf(aiResult.getOrDefault("availability", "available")));
        if (aiResult.get("probability") instanceof Number n) run.setProbability(n.doubleValue());
        if (aiResult.get("experimental_score") instanceof Number n) run.setExperimentalScore(n.doubleValue());
        if (aiResult.get("hazard_level") instanceof String s) run.setHazardLevel(s);
        if (aiResult.get("unavailability_reason") instanceof String s) {
            run.setUnavailabilityReason(s);
            if ("unavailable".equals(run.getAvailability())) {
                run.setJobStatus(JobStatus.UNAVAILABLE);
            }
        }
        ForecastRun saved = repo.save(run);
        log.info("Job {} COMPLETED: hazard={}, prob={}", runId, run.getHazardLevel(), run.getProbability());

        // an unavailable answer is not a ready forecast, with or without a reason
        if (saved.getJobStatus() != JobStatus.COMPLETED || !"available".equals(saved.getAvailability())) return saved;

        // AFTER persist → notify
        try {
            events.publishEvent("HAZARD_FORECAST_READY", Map.of(
                    "run_id", saved.getRunId().toString(),
                    "unit_id", saved.getUnitId(),
                    "hazard_level", String.valueOf(saved.getHazardLevel())));
        } catch (Exception e) {
            log.warn("Redis HAZARD_FORECAST_READY failed (non-fatal): {}", e.getMessage());
        }

        return saved;
    }
}

