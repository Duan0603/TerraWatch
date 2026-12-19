package vn.terrawatch.core.service;

import jakarta.annotation.PreDestroy;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import vn.terrawatch.core.client.FcmSender;
import vn.terrawatch.core.client.SmsSender;
import vn.terrawatch.core.repository.BroadcastRepository;
import vn.terrawatch.core.repository.BroadcastRepository.Task;
import vn.terrawatch.core.repository.DeviceTokenRepository;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.SynchronousQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

/** Story 4.48: sends the stored delivery tasks in the background and tries again when the provider surely did not take the message. */
@Service
public class BroadcastDispatcher {
    private static final Logger log = LoggerFactory.getLogger(BroadcastDispatcher.class);
    /** Wait after attempt 1, 2 and 3; attempt 4 is the last one. */
    private static final int[] RETRY_SECONDS = {30, 120, 600};

    private final BroadcastRepository broadcasts;
    private final DeviceTokenRepository devices;
    private final FcmSender fcm;
    private final SmsSender sms;
    private final LiveUpdateHub live;
    private final int workers;
    // Not a bean: an extra Executor bean would switch off Boot's applicationTaskExecutor, which ForecastJobService uses.
    private final ExecutorService pool;
    private volatile boolean stopping;

    public BroadcastDispatcher(BroadcastRepository broadcasts, DeviceTokenRepository devices, FcmSender fcm, SmsSender sms,
                               LiveUpdateHub live, @Value("${alerts.workers:8}") int workers) {
        this.broadcasts = broadcasts;
        this.devices = devices;
        this.fcm = fcm;
        this.sms = sms;
        this.live = live;
        this.workers = workers;
        // All workers busy = nothing to start: they go on until no task is due, and the next tick covers the rest.
        this.pool = workers == 0 ? null : new ThreadPoolExecutor(0, workers, 30, TimeUnit.SECONDS,
            new SynchronousQueue<>(), new ThreadPoolExecutor.DiscardPolicy());
    }

    /** Returns at once; with alerts.workers=0 (tests) the sending happens on the calling thread. */
    public void start() {
        if (pool == null) sendDueTasks();
        else for (int i = 0; i < workers; i++) pool.execute(this::sendDueTasks);
    }

    /** Picks up resends and what a restart left behind. Never sends here: that would block the other scheduled jobs. */
    @Scheduled(fixedDelayString = "${alerts.tick-ms:5000}")
    public void tick() {
        if (broadcasts.closeUnsendable() > 0) live.publish("broadcasts");
        if (broadcasts.hasDueTask()) start();
    }

    @PreDestroy
    void stop() throws InterruptedException {
        stopping = true;
        if (pool == null) return;
        pool.shutdown();
        pool.awaitTermination(8, TimeUnit.SECONDS); // docker stop kills after 10 s
    }

    private void sendDueTasks() {
        boolean worked = false;
        try {
            while (!stopping) {
                Optional<Task> task = broadcasts.claimTask();
                if (task.isEmpty()) break;
                worked = true;
                send(task.get());
            }
        } catch (RuntimeException e) {
            log.error("Alert delivery worker stopped, the next tick goes on", e);
        }
        if (worked) live.publish("broadcasts");
    }

    private void send(Task t) {
        if (t.channel().equals("sms")) {
            SmsSender.Result r = sms.send(t.phoneNumber(), t.smsBody());
            record(t, r.ok(), r.retryable(), r.error(), r.providerMessageId());
        } else {
            FcmSender.Result r = fcm.send(t.fcmToken(), push(t));
            record(t, r.ok(), r.retryable(), r.error(), null);
            if (r.unregistered()) devices.forget(t.fcmToken());
        }
    }

    private void record(Task t, boolean ok, boolean retryable, String error, String providerMessageId) {
        if (retryable && t.attempts() <= RETRY_SECONDS.length) broadcasts.retryLater(t.deliveryId(), RETRY_SECONDS[t.attempts() - 1], error);
        else broadcasts.finish(t.deliveryId(), ok, error, providerMessageId);
    }

    private static FcmSender.Message push(Task t) {
        Map<String, String> data = new LinkedHashMap<>();
        data.put("type", "EMERGENCY_ALERT");
        data.put("broadcastId", t.broadcastId().toString());
        data.put("title", t.title());
        data.put("message", t.message());
        data.put("severity", t.severity());
        data.put("areaName", t.areaName());
        data.put("issuedAt", t.issuedAt().toString());
        data.put("validUntil", t.validUntil().toString());
        return new FcmSender.Message(t.title(), t.message(), data);
    }
}
