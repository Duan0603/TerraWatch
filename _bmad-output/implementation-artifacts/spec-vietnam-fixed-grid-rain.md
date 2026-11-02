---
title: 'Join retrospective rainfall and first-day forecasts to fixed grid windows'
type: 'feature'
created: '2026-11-02'
status: 'done'
route: 'one-shot'
---

# Join retrospective rainfall and first-day forecasts to fixed grid windows

## Intent

**Problem:** Fixed assessment units need source-linked rain covariates, while year-only polygons, uncertain point positions and calendar associations cannot become exact operational target labels.

**Approach:** Retain all point/review source relations, build unit/date-window research rows, aggregate 168 pre-anchor hourly IMERG values over whole metric cells and join only first-day GFS in the main table. Keep later daily runs separate, preserve coverage and unknown historical availability, and hold year-only polygons. Labels/splits stay blank and outcomes UNKNOWN. The UTC calendar anchor is explicitly a retrospective convention, never a verified occurrence or issue time.

## Suggested Review Order

1. [GRID_RAIN_VI.md:1](../../gpu-training-kit/GRID_RAIN_VI.md#L1): use restrictions, missing forecasts and data interpretation.
2. [prepare_grid_rain.py:1](../../gpu-training-kit/prepare_grid_rain.py#L1): native pixel weighting, calendar windows and first-day GFS.
3. [verify_grid_rain.py:1](../../gpu-training-kit/verify_grid_rain.py#L1): full-source hashes and geometry-density convergence checks.
4. [test_grid_rain.py:1](../../gpu-training-kit/test_grid_rain.py#L1): masks, leap-day boundaries, provenance and missing-hour regression.
5. [GRID_RAIN_QA.json:1](../../gpu-training-kit/GRID_RAIN_QA.json#L1): actual verification results.

All 54 kit tests pass. Independent Blind Hunter review found one verifier edge case, patched with a regression: valid zero-coverage hours must remain blank and not fail float conversion. Mixed CSV numeric/blank comparisons were also handled during full-data checks. All 2,954 units pass 32/64 segment edge-density comparison for both source grids; maximum L1 area-weight difference is about 5.9972e-6. Twenty sampled earliest-hour columns are reconstructed from source bands. Outputs contain 2,956 unit/windows, 10,876 source relations, 2,813 rows meeting research feature coverage thresholds and 11 missing first-day forecast dates. All 19,402 year-only polygons remain held. No training labels or readiness are certified.
