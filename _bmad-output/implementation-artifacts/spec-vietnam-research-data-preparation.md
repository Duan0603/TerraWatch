---
title: 'Prepare Vietnam research covariates and non-event review cells'
type: 'feature'
created: '2026-11-02'
status: 'done'
route: 'one-shot'
---

# Prepare Vietnam research covariates and non-event review cells

## Intent

**Problem:** Audited inventory candidates lacked joined real covariates, overlapping archived forecasts and a concrete non-event verification queue. Completing a defensible supervised next-24h dataset additionally requires independently supported occurrence, non-event and input-availability evidence that these sources do not provide.

**Approach:** Download GFS fields for candidate association days; join existing rainfall, terrain and soil; retain time/location uncertainty and missing values; select unknown review cells within imagery footprints. Deliver research artifacts and document remaining evidence blockers. This trace marks the preparation implementation complete, not the broader supervised training dataset or scientific validation.

## Suggested Review Order

1. [Preparation report](../../gpu-training-kit/RESEARCH_PREPARATION_VI.md): artifacts and evidence gaps.
2. [Forecast downloader](../../gpu-training-kit/fetch_event_forecasts.py): disjoint accumulation intervals and provenance.
3. [Feature join](../../gpu-training-kit/prepare_research_features.py): sampling, uncertainty and unknown targets.
4. [Review queue](../../gpu-training-kit/prepare_non_event_review.py): unknown outcomes and protection of human evidence.
5. [Tests](../../gpu-training-kit/test_research_preparation.py): temporal, nodata and evidence guardrails.

Independent review found two issues, both patched: preserve spatial uncertainty in joined output and refuse to overwrite human review evidence. No remaining findings were deferred.
