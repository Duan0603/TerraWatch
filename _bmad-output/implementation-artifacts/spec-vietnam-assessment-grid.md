---
title: 'Create a fixed Vietnam research grid and evidence links'
type: 'feature'
created: '2026-11-02'
status: 'done'
route: 'one-shot'
---

# Create a fixed Vietnam research grid and evidence links

## Intent

**Problem:** Post-event inventory polygons are not fixed forecast units. A stable spatial scaffold is needed to organize evidence without assigning unsupported occurrence or absence labels.

**Approach:** Generate whole 1km squares with positive-area intersection against the existing research boundary, preserve grid version and source hashes, link polygon intersections and point coordinates, and reference existing human review records without editing them. Keep every outcome UNKNOWN, labels/splits unset, and explicitly retain temporal, location and historical-availability limitations. The provisional 1km resolution is not asserted as optimal or legally complete national coverage.

## Suggested Review Order

1. [ASSESSMENT_GRID_VI.md:1](../../gpu-training-kit/ASSESSMENT_GRID_VI.md#L1): research scope and evidence gates.
2. [prepare_assessment_grid.py:1](../../gpu-training-kit/prepare_assessment_grid.py#L1): stable units, positive-area relations and source provenance.
3. [test_assessment_grid.py:1](../../gpu-training-kit/test_assessment_grid.py#L1): holes, boundary-only touches, point boundaries and area conservation.
4. [ASSESSMENT_GRID_QA.json:1](../../gpu-training-kit/ASSESSMENT_GRID_QA.json#L1): full-data relation and provenance validation.

Independent Blind Hunter review found no actionable defects; no patches or deferrals required. All 44 kit tests pass. Outputs contain 336,388 fixed units, 22,570 polygon relations for all 19,402 source candidates, 10,577 coordinate-only point relations and 299 existing review links. Human review source content remains byte-identical. This delivers the grid and evidence scaffold; it does not certify labels, finalize a split, extract all unit features or make training ready.
