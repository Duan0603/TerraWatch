---
title: 'Collect and screen retrospective observation evidence for uncertain labels'
type: 'feature'
created: '2026-11-02'
status: 'done'
route: 'one-shot'
---

# Collect and screen retrospective observation evidence for uncertain labels

## Intent

**Problem:** UNKNOWN review cells have no observation evidence, and source-supported local days still need time alignment without invented clock precision. The user authorized event/non-event evidence review while retaining the 24h forecast target.

**Approach:** Retrieve public Planetary Computer Sentinel-2 L2A catalogs where GEE early SR coverage is missing, choose up to three nearest granules on each conservative side, score SCL over whole fixed units and download representative RGB pairs. Pin source raster bytes and metadata. Keep manual visual screening in a separate registry, preserve the original review queue and prepare full-local-day hypotheses for two source-supported reports. No observation masks, vague clock phrases or missing reports become training labels.

## Suggested Review Order

1. [OBSERVATION_REVIEW_VI.md:1](../../gpu-training-kit/OBSERVATION_REVIEW_VI.md#L1): bounded search scope and concrete findings.
2. [prepare_observation_review.py:1](../../gpu-training-kit/prepare_observation_review.py#L1): catalogs, conservative cutoffs, native quality layers and public token caching.
3. [observation_visual_screening.json:1](../../gpu-training-kit/observation_visual_screening.json#L1): all fifteen pinned HOLD/UNKNOWN visual notes.
4. [prepare_label_review_cases.py:1](../../gpu-training-kit/prepare_label_review_cases.py#L1): source-pinned full local-day proposals, never precise inferred hours.
5. [verify_observation_review.py:1](../../gpu-training-kit/verify_observation_review.py#L1): full hashes and independent centre sampling.
6. [test_observation_review.py:1](../../gpu-training-kit/test_observation_review.py#L1): cutoffs, masks, absent scenes and proposed 24h calendar windows.

All 66 kit tests pass. Retrieved 103 SCL rasters for 1,794 scene/cell assessments across all 299 review cells. Fifteen pairs pass the algorithmic 95% visible-surface threshold on both sides; all fifteen were visually screened and remain UNKNOWN due to haze/cloud, unresolved surface change or missing validated detection limits. Thirty georeferenced RGB crops were retained. Two supported report dates have explicit UTC+7 full-day proposals, not target labels.

Independent review identified and patched source provenance: the run now pins all SCL rasters and metadata sidecars, and cache reuse checks item identity, unsigned URL and actual SHA256. Initial per-asset signing hit rate limits; the implementation now caches public container tokens in memory using the official SDK protocol. No tokens/credentials are persisted, no original queue or labels are modified, and no source mask is treated as absence proof. This completes the bounded evidence-screening pass, not full label adjudication or model training.

A follow-up review finding was also patched: QA pins the visual-screening notes JSON itself, in addition to the referenced source previews. A separate allowlisted observation bundle includes all used SCL inputs and excludes unrelated account/download files; the existing training ZIP remains unchanged.
