"""Close source-evidence label decisions without promoting them to verified targets."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'data/processed/label_decisions_2017_2020'


def sha(path):
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_positive(record, target_day):
    return (record['inventory'] == 'mapped' and record['flags'] == '' and
            record['occurrence_date_start'] == record['occurrence_date_end_inclusive'] == target_day)


def main():
    protocol_path = ROOT / 'label_protocol_2017_2020.json'
    protocol = json.loads(protocol_path.read_text(encoding='utf-8'))
    context_path = ROOT / 'data/processed/next24h_local_day_gfs_context/candidate_context_with_gfs.csv'
    context_summary_path = context_path.with_name('summary.json')
    context_summary = json.loads(context_summary_path.read_text())
    assert sha(context_path) == context_summary['output_sha256'][context_path.name]
    paths = [protocol_path, context_path, context_summary_path,
        ROOT / 'data/processed/next24h_local_day_candidates/parent_window_relations.csv',
        ROOT / 'data/processed/grid_rain_research/window_source_relations.csv',
        ROOT / 'data/processed/label_audit/retrospective_candidates.csv',
        ROOT / 'data/processed/assessment_grid/point_coordinate_cell_relations.csv']
    hashes = {p.relative_to(ROOT).as_posix(): sha(p) for p in paths}
    context = pd.read_csv(context_path, keep_default_na=False, low_memory=False)
    selected = context[(context.target_local_date >= protocol['scope_start']) &
        (context.target_local_date < protocol['scope_end_exclusive']) & context.forecast_interval_matched].copy()
    assert len(selected) == 7471 and selected.label.eq('').all() and not selected.training_ready.any()
    parents, links, audit, cells = [pd.read_csv(p, keep_default_na=False) for p in paths[3:]]
    assert not audit.record_id.duplicated().any()
    assert not cells.record_id.duplicated().any()
    lineage = selected[['sample_id', 'unit_id', 'target_local_date']].merge(parents, on='sample_id', validate='one_to_many')
    lineage = lineage.merge(links, left_on='parent_research_window_id', right_on='window_id', validate='many_to_many')
    point_links = lineage[lineage.source_kind == 'point_coordinate_only'].merge(
        audit, left_on='source_record_id', right_on='record_id', validate='many_to_one')
    point_links = point_links.merge(cells[['record_id', 'unit_id']].rename(columns={'unit_id': 'source_coordinate_unit'}),
        on='record_id', validate='many_to_one')
    assert point_links.unit_id.eq(point_links.source_coordinate_unit).all()
    point_links['accepted_source_positive'] = [source_positive(r, r['target_local_date'])
                                               for r in point_links.to_dict('records')]
    accepted = point_links[point_links.accepted_source_positive].drop_duplicates(['sample_id', 'record_id'])
    grouped = {sample: frame for sample, frame in accepted.groupby('sample_id')}
    decisions = []
    # Group nearby October dates together before proposing any future split.
    dependence = {'2018-08-03': 'source_period_2018_aug03', '2018-11-18': 'source_period_2018_nov18',
                  '2020-10-12': 'central_vietnam_2020_oct_correlated_period',
                  '2020-10-18': 'central_vietnam_2020_oct_correlated_period'}
    for row in selected.itertuples():
        evidence = grouped.get(row.sample_id)
        has_source = evidence is not None
        has_coverage = bool(row.all_research_context_coverage_complete)
        decisions.append({'sample_id': row.sample_id, 'unit_id': row.unit_id,
            'target_local_date': row.target_local_date, 'issue_time': row.issue_time,
            'target_end_utc_exclusive': row.target_end_utc_exclusive,
            'source_evidence_label': '1' if has_source else '',
            'label_status': 'SOURCE_ATTRIBUTED_POSITIVE' if has_source else 'UNKNOWN',
            'source_quality': protocol['source_quality'] if has_source else 'NO_SINGLE_DAY_MAPPED_POSITIVE_ACCEPTED',
            'accepted_source_records': '|'.join(sorted(evidence.record_id)) if has_source else '',
            'accepted_source_point_count': len(evidence) if has_source else 0,
            'source_day_verified_per_point': False, 'source_unit_assignment_verified': False,
            'verified_next24h_label': '', 'verified_negative_observation': False,
            'input_coverage_complete': has_coverage, 'input_historical_availability_verified': False,
            'provisional_dependence_group': dependence.get(row.target_local_date, ''),
            'storm_id': '', 'split': '', 'training_ready': False,
            'review_priority': ('SINGLE_DAY_SOURCE_POSITIVE_COMPLETE_CONTEXT' if has_source and has_coverage else
                                'SOURCE_POSITIVE_WITH_CONTEXT_GAPS' if has_source else 'UNKNOWN_NOT_A_NEGATIVE'),
            'decision': 'HOLD_FOR_DAY_UNIT_AND_AVAILABILITY_ADJUDICATION' if has_source else 'HOLD_UNKNOWN'})
    result = pd.DataFrame(decisions)
    positive = result[result.source_evidence_label == '1']
    assert len(positive) == 449 and positive.input_coverage_complete.sum() == 425
    assert len(accepted) == 1590
    OUT.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUT / 'all_label_decisions.csv', index=False, encoding='utf-8-sig')
    positive.to_csv(OUT / 'source_positive_cohort.csv', index=False, encoding='utf-8-sig')
    columns = ['sample_id', 'unit_id', 'target_local_date', 'record_id', 'longitude', 'latitude',
        'inventory', 'method', 'original_district', 'occurrence_date_start', 'occurrence_date_end_inclusive',
        'occurrence_timezone', 'date_evidence', 'source_link', 'citation', 'image_before_text', 'image_after_text']
    accepted[columns].to_csv(OUT / 'source_positive_evidence_links.csv', index=False, encoding='utf-8-sig')
    day_rows = positive.groupby('target_local_date').agg(
        source_positive_units=('sample_id', 'count'), complete_input_coverage=('input_coverage_complete', 'sum'),
        source_points=('accepted_source_point_count', 'sum')).reset_index()
    day_rows.to_csv(OUT / 'source_positive_day_summary.csv', index=False)
    report = {'protocol_id': protocol['protocol_id'], 'candidate_rows_reviewed_by_rule': len(result),
        'source_positive_unit_days': len(positive), 'source_positive_with_complete_input_coverage': int(positive.input_coverage_complete.sum()),
        'source_mapped_point_records': len(accepted), 'source_positive_dates': len(day_rows),
        'remaining_unknown_unit_days': int((result.label_status == 'UNKNOWN').sum()),
        'verified_next24h_labels_created': 0, 'verified_negatives_created': 0,
        'training_ready_rows': 0, 'train_val_test_split_created': False,
        'day_summary': day_rows.to_dict('records'),
        'decision': 'Source-positive evidence separated from UNKNOWN. No automatic binary forecast export. Verified negatives and availability remain missing; no further broad source search performed.',
        'source_sha256': hashes,
        'output_sha256': {p.name: sha(p) for p in OUT.iterdir() if p.name in
            ('all_label_decisions.csv', 'source_positive_cohort.csv', 'source_positive_evidence_links.csv', 'source_positive_day_summary.csv')}}
    (OUT / 'summary.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    for name, h in hashes.items():
        assert sha(ROOT / name) == h, 'Source changed during label decisions'
    print(json.dumps({k:v for k,v in report.items() if k not in ('source_sha256', 'output_sha256')}, indent=2))


if __name__ == '__main__':
    main()
