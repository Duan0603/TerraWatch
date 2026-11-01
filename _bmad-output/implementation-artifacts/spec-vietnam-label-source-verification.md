---
title: 'Verify publisher evidence for Vietnam landslide candidates'
type: 'feature'
created: '2026-11-02'
status: 'done'
route: 'one-shot'
---

# Verify publisher evidence for Vietnam landslide candidates

## Intent

**Problem:** Catalog date/time entries and rainfall trigger tags had not been checked against original publisher narratives; riverbank context was lost in the audit/join. These defects could introduce unsupported temporal and mechanism precision.

**Approach:** Attempt 116 public source URLs, cache retrieval provenance without content-verification claims, pin seven article-reading reviews, correct two derived dates while retaining catalog values, hold riverbank mechanisms for target-scope review, and regenerate research covariates. Scientific training readiness remains false: this work does not supply independently verified non-events or historic input availability.

## Suggested Review Order

1. [Source findings](../../gpu-training-kit/SOURCE_VERIFICATION_VI.md): corrections and uncertainty.
2. [Pinned reviews](../../gpu-training-kit/source_evidence_reviews.json): narrative interpretation and snapshot hashes.
3. [Audit application](../../gpu-training-kit/audit_labels.py): immutable catalog fields and fail-closed snapshot checks.
4. [Retrieval](../../gpu-training-kit/fetch_label_sources.py): access aliases and unverified HTTP results.
5. [Feature join](../../gpu-training-kit/prepare_research_features.py): retained review/setting metadata.
6. [Tests](../../gpu-training-kit/test_label_sources.py): missing-source reporting and parsing.

Independent review checked all seven source readings and both date corrections; one retrieval robustness finding was patched (missing URL must be reported instead of crashing). No findings deferred.
