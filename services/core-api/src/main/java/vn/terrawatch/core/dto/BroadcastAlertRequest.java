package vn.terrawatch.core.dto;

import jakarta.validation.constraints.Size;

/** areaId (an active monitoring area) is required: the alert reaches exactly that area. runId optionally cites an approved, unexpired forecast run. */
public record BroadcastAlertRequest(
    @Size(max = 100) String eventId,
    String riskLevel,
    @Size(max = 1000) String message,
    Integer areaId,
    String runId,
    String incidentPhase
) {}
