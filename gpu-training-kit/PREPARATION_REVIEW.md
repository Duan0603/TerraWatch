---
title: Portable Vietnam GPU training starter
type: chore
created: 2026-10-29
status: done
route: one-shot
---

# Portable Vietnam GPU training starter

## Intent

**Problem:** Prepare a standalone transfer folder with reviewed sources and working
deep-learning training code, preserving existing untracked notebooks and documents.
**Approach:** Download public inventories and boundary, clone a NASA reference,
provide a CNN/MLP trainer and an authenticated national raster export path.
Preparation is complete; real training data assembly remains blocked as described
in STATUS.json. No scientific model skill has been established.

## Suggested Review Order

1. [Current gaps](STATUS.json) — what is/is not ready.
2. [Inventory summary](INVENTORY_SUMMARY.json) — event/date coverage.
3. [Source provenance](SOURCES.md) — sources and limitations.
4. [Dataset contract](DATA_CONTRACT.md) — no future rain or synthetic negatives.
5. [Trainer](train.py) and [checks](smoke_test.py).
6. [Transfer instructions](README.md) and [account setup](SETUP_EARTH_ENGINE_VI.md).

Independent adversarial review performed. Fixed nodata ranges, failed download
exit status, ID reconciliation, lineage manifest, positional rain representation,
date parsing, reproducible VN filtering. Known limits are explicit: source-level
availability cannot be verified from a CSV alone; no label/forecast join is invented;
no automatic resume, calibration, operational event metrics or GPU benchmark yet.
Old files after a failed refresh must be rejected using the manifest; do not silently
mix retrieval generations. A starter is not an operational forecast system.
