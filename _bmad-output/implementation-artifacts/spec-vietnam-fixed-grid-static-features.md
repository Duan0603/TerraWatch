---
title: 'Extract terrain and soil over fixed Vietnam assessment units'
type: 'feature'
created: '2026-11-02'
status: 'done'
route: 'one-shot'
---

# Extract terrain and soil over fixed Vietnam assessment units

## Intent

**Problem:** Event-footprint summaries cannot substitute for features of the fixed forecast units. Both the evidence-linked subset and the complete national research grid need reproducible static summaries with explicit missingness.

**Approach:** Compute exact separable rectangle/pixel intersection weights over whole 1km units for elevation, slope, clay, sand and bulk density. Preserve full-cell nodata coverage, blank labels/splits and UNKNOWN outcomes. Keep evidence selection separate from national coverage and exclude post-event source counts from model predictors. No historic availability or 24h label certification is inferred.

## Suggested Review Order

1. [GRID_FEATURES_VI.md:1](../../gpu-training-kit/GRID_FEATURES_VI.md#L1): scope, reproduction and modeling limits.
2. [prepare_grid_features.py:1](../../gpu-training-kit/prepare_grid_features.py#L1): vector area weighting and grid-aligned selection.
3. [verify_grid_features.py:1](../../gpu-training-kit/verify_grid_features.py#L1): full-output checks and independent polygon-intersection crosscheck.
4. [test_grid_features.py:1](../../gpu-training-kit/test_grid_features.py#L1): nodata, fractional cells, tiles and scope regression tests.
5. [GRID_FEATURES_QA.json:1](../../gpu-training-kit/GRID_FEATURES_QA.json#L1): current generated verification results.

Independent Blind Hunter review found no extraction defect. One verifier provenance issue was patched: generated QA no longer claims tests or reviews it did not perform. Tests are run separately; 49 pass. The generated verifier records its own code hash, checks source/output hashes, compares the evidence subset against national results and crosschecks 20 cells against exact polygon/pixel intersections. Evidence labels remain unverified and all training readiness flags remain false.
