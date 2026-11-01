---
title: 'Audit and normalize central Vietnam polygon inventories'
type: 'feature'
created: '2026-11-02'
status: 'done'
route: 'one-shot'
---

# Audit and normalize central Vietnam polygon inventories

## Intent

**Problem:** Three newly downloaded inventories contain 19,916 polygons with mixed projected CRSs, invalid topology, duplicate geometries and unexplained GIS codes that must not become negative labels.

**Approach:** Preserve publisher sidecars, normalize coordinate systems and GeoJSON winding, audit exact same-event geometries and cross-event overlaps, retain point-containment relations without asserting duplicate events, and produce derived-only conservative repairs. Accept repairs only for a single polygon without holes, Ring Self-intersection, valid polygonal output and relative area preservation <=1e-9. Hold all other ambiguous cases with previews. Leave binary labels unknown.

## Suggested Review Order

1. [Audit report](../../gpu-training-kit/POLYGON_AUDIT_VI.md): counts and interpretation.
2. [Audit implementation](../../gpu-training-kit/audit_vietnam_polygons.py): CRS handling, repair gate and evidence preservation.
3. [Regression tests](../../gpu-training-kit/test_polygon_audit.py): cancelling area changes, holes, multipart geometries, winding and overlap.
4. [QA results](../../gpu-training-kit/POLYGON_AUDIT_QA.json): all 19,402 candidates checked; 24 original sidecars unchanged.

Independent review identified two findings, both patched: GeoJSON ring winding and aggregate-area cancellation during multipart repairs. All 34 kit tests pass. This completes polygon preparation, not supervised model training or independent label validation.
