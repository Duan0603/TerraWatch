---
title: 'Audit run identity of downloaded IMERG gap granules'
type: 'feature'
created: '2026-11-02'
status: 'done'
route: 'one-shot'
---

# Audit run identity of downloaded IMERG gap granules

## Intent

**Problem:** A reported comparison describes V07C versus NRT Late as if those were distinct run identities, and infers reprocessing from identical files. V07C is a version token; internal metadata identifies the GES DISC downloads as Late.

**Approach:** Independently hash all 42 files and read internal DOI/product/run metadata. Verify all 14 GES DISC/PPS Late pairs, preserve generation times without asserting availability, and record a decision to keep canonical rasters/training unchanged. Early stays separate for prospective protocol evaluation. No credentials, downloads or user-authored inventory/comparison code are changed.

## Suggested Review Order

1. [GAP_PRODUCT_IDENTITY_VI.md:1](../../gpu-training-kit/GAP_PRODUCT_IDENTITY_VI.md#L1): corrected interpretation and source policy.
2. [audit_gap_product_identity.py:1](../../gpu-training-kit/audit_gap_product_identity.py#L1): header parsing, run identity and full-file hashes.
3. [test_gap_product_identity.py:1](../../gpu-training-kit/test_gap_product_identity.py#L1): version tokens cannot substitute for run identity.

All 60 kit tests pass. All 14 Late pairs are byte identical; all 14 Early pairs differ. Local metadata records DOI-L/PPS-NRT for the GES DISC set and DOI-E for Early. An official GEE catalog confirms that its collection mixes provisional/permanent products and references Late/Final DOIs. No inference of accuracy ranking, independent measurements, as-issued history or a specific reprocessing event is made. User-owned untracked scripts remain untouched; the transfer ZIP is not rebuilt around newly added external files.

Independent review identified one provenance qualification, patched: download-service names are local directory labels, not independently verified retrieval origins. Internal header identity and full-file hashes remain directly verified.
