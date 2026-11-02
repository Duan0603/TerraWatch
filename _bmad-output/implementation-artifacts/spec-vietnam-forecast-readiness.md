---
title: 'Audit evidence gaps before 24-hour forecast training'
type: 'feature'
created: '2026-11-02'
status: 'done'
route: 'one-shot'
---

# Audit evidence gaps before 24-hour forecast training

## Intent

**Problem:** Complete retrospective covariates are being mistaken for forecast-ready training examples. Calendar anchors, uncertain locations, missing observation evidence and unknown historical release times prevent that inference.

**Approach:** User reconfirmed the original 24h target. Audit every unit/window without changing source dates or existing features. Pin three carefully scoped publisher constraints, including one UTC research anchor that can follow the approximate local event clock. Preserve relative-date and related-location uncertainties, quantify missing target/unit/availability evidence, and prepare an unsent data request for suitable observations. Do not switch to susceptibility or generate negative labels.

## Suggested Review Order

1. [FORECAST_READINESS_VI.md:1](../../gpu-training-kit/FORECAST_READINESS_VI.md#L1): concrete scientific limits and source findings.
2. [forecast_source_constraints.json:1](../../gpu-training-kit/forecast_source_constraints.json#L1): pinned evidence and source relationship scope.
3. [audit_forecast_readiness.py:1](../../gpu-training-kit/audit_forecast_readiness.py#L1): diagnostic blockers and strict boolean parsing.
4. [DATA_REQUEST_24H_VI.md:1](../../gpu-training-kit/DATA_REQUEST_24H_VI.md#L1): missing evidence request, not sent externally.
5. [test_forecast_readiness.py:1](../../gpu-training-kit/test_forecast_readiness.py#L1): complete features versus labels and changed snapshot protection.

All 58 kit tests pass. Independent Blind Hunter review found and patched CSV boolean inference: explicit boolean true values are required and unknown/mixed values fail closed. No label corrections are inferred from a related-location page or a republished relative-day phrase. All 2,956 research windows remain held by documented missing evidence; 299 unknown review cells have no filled observation evidence. The audit is diagnostic and never authorizes a training export. Existing source and feature hashes remain unchanged.
