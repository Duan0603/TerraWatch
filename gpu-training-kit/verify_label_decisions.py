"""Check source claims independently against point-cell and date relations."""
import json

import pandas as pd

from prepare_label_decisions import ROOT, OUT, sha


def main():
    summary = json.loads((OUT / 'summary.json').read_text())
    for name, h in summary['source_sha256'].items():
        assert sha(ROOT / name) == h
    for name, h in summary['output_sha256'].items():
        assert sha(OUT / name) == h
    decisions = pd.read_csv(OUT / 'all_label_decisions.csv', keep_default_na=False)
    positive = pd.read_csv(OUT / 'source_positive_cohort.csv', keep_default_na=False)
    links = pd.read_csv(OUT / 'source_positive_evidence_links.csv', keep_default_na=False)
    points = pd.read_csv(ROOT / 'data/processed/assessment_grid/point_coordinate_cell_relations.csv', keep_default_na=False).set_index('record_id')
    source = pd.read_csv(ROOT / 'data/processed/label_audit/retrospective_candidates.csv', keep_default_na=False).set_index('record_id')
    assert len(decisions) == decisions.sample_id.nunique() == 7471
    assert len(positive) == positive.sample_id.nunique() == 449
    assert positive.input_coverage_complete.sum() == 425
    assert decisions.verified_next24h_label.eq('').all() and not decisions.training_ready.any()
    assert not decisions.verified_negative_observation.any()
    assert not decisions.source_evidence_label.eq('0').any()
    assert decisions.split.eq('').all() and decisions.storm_id.eq('').all()
    assert len(links) == links.record_id.nunique() == 1590
    for row in links.itertuples():
        cell, record = points.loc[row.record_id], source.loc[row.record_id]
        assert cell.unit_id == row.unit_id
        assert record.inventory == 'mapped' and record['flags'] == ''
        assert record.occurrence_date_start == record.occurrence_date_end_inclusive == row.target_local_date
    counts = links.groupby('sample_id').size()
    assert set(counts.index) == set(positive.sample_id)
    for row in positive.itertuples():
        assert row.accepted_source_point_count == counts[row.sample_id]
    october = positive[positive.target_local_date.isin(['2020-10-12', '2020-10-18'])]
    assert october.provisional_dependence_group.nunique() == 1
    a = pd.Timestamp('2020-10-11T17:00:00Z')
    b = pd.Timestamp('2020-10-17T17:00:00Z')
    overlap = min(a, b)-max(a-pd.Timedelta(hours=168), b-pd.Timedelta(hours=168))
    assert overlap == pd.Timedelta(hours=24)
    queue = ROOT / 'data/processed/non_event_review/review_queue.csv'
    assert sha(queue) == '7d72827ef01a0e94646fd9f1da74755dcc3502ccf22925af1769f2b9e5e00af1'
    report = {'rows_checked': 7471, 'source_positive_units': 449, 'source_positive_units_with_complete_coverage': 425,
        'source_point_cell_day_links_checked': 1590, 'verified_labels_created': 0, 'negative_labels_created': 0,
        'unknown_rows': 7022, 'october_history_overlap_hours': 24,
        'all_source_and_output_hashes_match': True, 'original_unknown_queue_preserved': True}
    (ROOT / 'LABEL_DECISIONS_QA.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
