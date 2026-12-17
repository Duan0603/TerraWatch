package vn.terrawatch.core.controller;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import vn.terrawatch.core.entity.ForecastRun;
import vn.terrawatch.core.service.ForecastJobService;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.anyMap;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.timeout;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

/**
 * Story 4.47: forecast jobs against committed data. Unlike the other flow tests this class runs WITHOUT a test transaction,
 * so every write is really committed and a plain JDBC read sees only what another connection could see.
 * Rows are removed in {@link #cleanUp()}.
 */
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class ForecastJobCommitApiTest extends FlowTestBase {
    @Autowired ForecastJobService jobs;

    private static final Map<String, Object> AI_VALID = Map.of("availability", "available", "probability", 0.42, "hazard_level", "high");
    private final Set<String> units = ConcurrentHashMap.newKeySet();

    private String unit() {
        String id = "FJOB_" + UUID.randomUUID().toString().substring(0, 8);
        jdbc.update("""
            INSERT INTO gis_schema.spatial_assessment_units (unit_id, admin_province, admin_district, geom)
            VALUES (?, 'Lao Cai', 'Bat Xat', ST_GeomFromText('POLYGON((103.9 22.5, 104.0 22.5, 104.0 22.6, 103.9 22.6, 103.9 22.5))', 4326))
            """, id);
        units.add(id);
        return id;
    }

    private String committedStatus(UUID id) {
        return jdbc.queryForObject("SELECT job_status FROM core_schema.forecast_runs WHERE run_id = ?", String.class, id);
    }

    @AfterEach
    void cleanUp() {
        for (String u : units) {
            jdbc.update("DELETE FROM core_schema.forecast_runs WHERE unit_id = ?", u);
            jdbc.update("DELETE FROM gis_schema.spatial_assessment_units WHERE unit_id = ?", u);
        }
    }

    @Test
    void aCreatedJobRunsAtOnceAndEveryEventSeesACommittedRow() {
        List<String> seenAtPublish = new java.util.concurrent.CopyOnWriteArrayList<>(); // written from the run thread
        doAnswer(c -> seenAtPublish.add("wakeup:" + committedStatus(UUID.fromString((String) c.<Map<String, Object>>getArgument(1).get("run_id")))))
            .when(events).publishEvent(eq("RAINFALL_INPUTS_UPDATED"), anyMap());
        doAnswer(c -> seenAtPublish.add("ready:" + committedStatus(UUID.fromString((String) c.<Map<String, Object>>getArgument(1).get("run_id")))))
            .when(events).publishEvent(eq("HAZARD_FORECAST_READY"), anyMap());
        when(ai.requestForecast(anyMap())).thenReturn(AI_VALID);

        ForecastRun run = jobs.createJob(unit(), "v1", null, "m", "t");

        // no poller involved: the run is executed straight after its row commits
        verify(events, timeout(5_000)).publishEvent(eq("HAZARD_FORECAST_READY"), anyMap());
        assertThat(committedStatus(run.getRunId())).isEqualTo("completed");
        assertThat(seenAtPublish).containsExactly("wakeup:pending", "ready:completed");
    }

    @Test
    void anAiFailureCannotRollBackTheRetryCountSoTheJobEndsFailedAtMaxRetries() {
        String unit = unit();
        UUID id = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO core_schema.forecast_runs (run_id, unit_id, unit_version, issued_at, valid_from, valid_until, model_version,
                threshold_version, review_status, is_active, job_status, retry_count, idempotency_key)
            VALUES (?, ?, 'v1', now(), now(), now() + interval '23 hours', 'm', 't', CAST('pending' AS core_schema.forecast_review_status),
                TRUE, 'pending', 0, ?)
            """, id, unit, "fjob-" + id);
        when(ai.requestForecast(anyMap())).thenThrow(new IllegalStateException("AI read timed out"));

        for (int attempt = 1; attempt <= 3; attempt++) {
            assertThatThrownBy(() -> jobs.executeJob(id)).hasMessage("AI read timed out");
            assertThat(jdbc.queryForMap("SELECT job_status, retry_count FROM core_schema.forecast_runs WHERE run_id = ?", id))
                .containsEntry("job_status", "running").containsEntry("retry_count", attempt);
        }
        jobs.executeJob(id);

        assertThat(committedStatus(id)).isEqualTo("failed");
    }

    @Test
    void twoConcurrentCreatesWithTheSameKeyGetTheSameRunAndOneRow() throws Exception {
        String unit = unit();
        when(ai.requestForecast(anyMap())).thenReturn(AI_VALID);
        CountDownLatch go = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            List<Future<UUID>> results = new ArrayList<>();
            for (int i = 0; i < 2; i++) results.add(pool.submit(() -> { go.await(); return jobs.createJob(unit, "v1", null, "m", "t").getRunId(); }));
            go.countDown();

            assertThat(results.get(0).get()).isEqualTo(results.get(1).get());
        } finally {
            pool.shutdown();
        }
        assertThat(count("SELECT count(*) FROM core_schema.forecast_runs WHERE unit_id = ?", unit)).isEqualTo(1);
        verify(events, timeout(5_000)).publishEvent(eq("HAZARD_FORECAST_READY"), anyMap()); // let the started run finish before cleanup
    }
}
