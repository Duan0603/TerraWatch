---
title: 'Extract static terrain and soil features for audited Vietnam polygons'
type: 'feature'
created: '2026-11-02'
status: 'done'
route: 'one-shot'
---

# Extract static terrain and soil features for audited Vietnam polygons

## Intent

**Problem:** Audited polygon candidates need reproducible spatial covariates and grouping before research can proceed, without implying confirmed binary labels or operational forecast units.

**Approach:** Preserve all 19,402 candidate IDs and provenance. Compute exact polygon/pixel intersection area weighted summaries for terrain and soil in EPSG:32648, preserve nodata coverage, and union records sharing any intersected 10km cell across events. Leave labels and splits blank. Explain historical availability, event dependence, selection bias and buffer limitations. No existing training inputs are replaced.

## Suggested Review Order

1. [POLYGON_FEATURES_VI.md:1](../../gpu-training-kit/POLYGON_FEATURES_VI.md#L1): output interpretation and remaining evidence requirements.
2. [prepare_polygon_features.py:22](../../gpu-training-kit/prepare_polygon_features.py#L22): exact area weighting and full-area missingness denominator.
3. [prepare_polygon_features.py:70](../../gpu-training-kit/prepare_polygon_features.py#L70): transitive spatial grouping without assigning splits.
4. [test_polygon_features.py:1](../../gpu-training-kit/test_polygon_features.py#L1): fractional pixels, holes, nodata, tiles and grouping regressions.
5. [POLYGON_FEATURES_QA.json:1](../../gpu-training-kit/POLYGON_FEATURES_QA.json#L1): full output and source hash checks.

Independent Blind Hunter review reported no actionable defects. A docstring was clarified to avoid implying an unnecessary common grid-origin requirement. All 40 kit tests pass. Full-data QA verifies IDs, blank labels/splits, valid coverage/stat ranges, source/output hashes and shared-cell group consistency. 19,401 rows meet the 95% static coverage threshold; one lacks bulk density. 36 spatial groups include one very large group of 13,793 records; no random split or training readiness is claimed.
