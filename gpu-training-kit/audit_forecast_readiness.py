"""Read-only audit: research coverage is not verified 24-hour training eligibility."""
import hashlib
import json
from collections import Counter
from pathlib import Path

import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parent
OUT = ROOT/'data/processed/forecast_readiness'


def verified_flag(value):
    """Only explicit booleans or CSV true strings establish a documented flag."""
    if isinstance(value,(bool,np.bool_)):
        return bool(value)
    return isinstance(value,str) and value.strip().lower()=='true'


def blockers(row):
    reasons = []
    if row['outcome']=='UNKNOWN' or row['binary_label']=='':
        reasons.append('UNADJUDICATED_TARGET_LABEL')
    if not verified_flag(row['source_unit_assignment_verified']):
        reasons.append('UNIT_ASSIGNMENT_UNVERIFIED')
    if not verified_flag(row['anchor_is_verified_occurrence_or_issue_time']):
        reasons.append('CALENDAR_ANCHOR_NOT_VERIFIED_ISSUE_TIME')
    if not verified_flag(row['input_historical_availability_verified']):
        reasons.append('HISTORICAL_INPUT_AVAILABILITY_UNVERIFIED')
    if row['association_date_start']!=row['association_date_end_inclusive']:
        reasons.append('MULTIDAY_ASSOCIATION_NOT_ADJUDICATED_24H_TARGET')
    if not verified_flag(row['static_coverage_at_least_95pct']):
        reasons.append('STATIC_COVERAGE_BELOW_95PCT')
    if not verified_flag(row['rain_all_168h_coverage_at_least_95pct']):
        reasons.append('HOURLY_RAIN_COVERAGE_BELOW_95PCT')
    if float(row['gfs_first_association_day_valid_area_fraction'])<.95:
        reasons.append('FIRST_DAY_GFS_COVERAGE_BELOW_95PCT')
    if row['split']=='':
        reasons.append('NO_AUDITED_SPLIT')
    return reasons


def verify_constraints(root, constraints):
    for record in constraints['records']:
        path = root/record['snapshot_file']
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest()!=record['snapshot_sha256']:
            raise ValueError('Constraint source snapshot missing/changed: '+record['record_id'])


def main():
    paths = [ROOT/'data/processed/grid_rain_research/unit_window_research_features.csv',
             ROOT/'data/processed/grid_rain_research/window_source_relations.csv',
             ROOT/'data/processed/non_event_review/review_queue.csv',ROOT/'forecast_source_constraints.json',
             ROOT/'data/processed/label_audit/retrospective_candidates.csv']
    features,relations,queue = [pd.read_csv(p,keep_default_na=False,low_memory=False) for p in paths[:3]]
    constraints = json.loads(paths[3].read_text(encoding='utf-8'))
    verify_constraints(ROOT,constraints)
    sources = {c['record_id']:c for c in constraints['records']}
    windows = {}
    for row in relations.itertuples():
        if row.source_kind=='point_coordinate_only':
            windows.setdefault(row.window_id,[]).append(row.source_record_id)
    rows,counts = [],Counter()
    for _,row in features.iterrows():
        reasons = blockers(row)
        matched = [sources[s] for s in windows.get(row.window_id,[]) if s in sources]
        reasons.extend(c['status'] for c in matched)
        counts.update(set(reasons))
        rows.append({'window_id':row.window_id,'unit_id':row.unit_id,
            'association_date_start':row.association_date_start,
            'association_date_end_inclusive':row.association_date_end_inclusive,
            'research_feature_coverage_complete':row.research_feature_coverage_complete,
            'related_constraint_record_ids':';'.join(c['record_id'] for c in matched),
            'blockers':';'.join(sorted(set(reasons))),'documented_checks_passed':not reasons,
            'training_ready':False})
    OUT.mkdir(parents=True,exist_ok=True)
    result = pd.DataFrame(rows)
    result.to_csv(OUT/'window_blockers.csv',index=False,encoding='utf-8-sig')
    candidates = pd.read_csv(paths[4],keep_default_na=False)
    reports = candidates[candidates.inventory=='reports']
    review_fields = ['reviewer','observation_start_utc','observation_end_utc',
        'cloud_free_full_unit_verified','detection_limit_evidence','independent_review_evidence_url']
    has_any_review = queue[review_fields].ne('').any(axis=1)
    summary = {'research_windows':len(result),'feature_coverage_complete_windows':int(features.research_feature_coverage_complete.sum()),
        'documented_checks_passed_windows':int(result.documented_checks_passed.sum()),
        'blocker_counts':dict(sorted(counts.items())),
        'review_queue_rows':len(queue),'review_queue_rows_with_any_review_fields':int(has_any_review.sum()),
        'review_queue_rows_marked_verified_non_event':int(queue.verified_non_event.map(verified_flag).sum()),
        'report_candidate_rows':len(reports),
        'report_candidate_location_accuracy_counts':reports.location_accuracy_text.value_counts().to_dict(),
        'pinned_supplemental_source_constraints':len(sources),
        'policy':'Diagnostic hold table only, not label validation or train export. Related-location articles do not prove event identity. A supported local calendar day may suffice for an aligned 24h label without an exact minute, but unit, mechanism, observation completeness and as-issued inputs still need evidence.',
        'source_sha256':{p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in [*paths,Path(__file__).resolve()]},
        'output_sha256':hashlib.sha256((OUT/'window_blockers.csv').read_bytes()).hexdigest()}
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k!='source_sha256'},indent=2),flush=True)


if __name__ == '__main__':
    main()
