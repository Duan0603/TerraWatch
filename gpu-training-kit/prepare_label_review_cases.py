"""Prioritize report evidence; proposed local-day windows are not target labels."""
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

ROOT=Path(__file__).resolve().parent


def proposed_local_day(day):
    # Only a source-supported local date hypothesis, never narrow vague clock words.
    start=datetime.fromisoformat(day).replace(tzinfo=timezone(timedelta(hours=7)))
    return start.astimezone(timezone.utc).isoformat(),(start+timedelta(days=1)).astimezone(timezone.utc).isoformat()


def main():
    path=ROOT/'data/processed/label_audit/retrospective_candidates.csv'
    reviews_path=ROOT/'source_evidence_reviews.json'
    frame=pd.read_csv(path,keep_default_na=False)
    reports=frame[frame.inventory=='reports'].copy()
    reviews={r['record_id']:r for r in json.loads(reviews_path.read_text(encoding='utf-8'))['records']}
    rows=[]
    for row in reports.itertuples():
        review=reviews.get(row.record_id)
        start=end=''
        if review:
            snapshot=ROOT/review['snapshot_file']
            if hashlib.sha256(snapshot.read_bytes()).hexdigest()!=review['snapshot_sha256']:
                raise ValueError('Reviewed source snapshot changed')
            start,end=proposed_local_day(review['source_supported_local_date'])
        rows.append({'record_id':row.record_id,'source_link':row.source_link,
            'location_description':row.location_description,'reported_location_uncertainty_m':row.reported_location_uncertainty_m,
            'source_review_status':row.source_review_status,'source_review_note':row.source_review_note,
            'priority':'SOURCE_DAY_SUPPORTED_NEEDS_UNIT_AND_INPUT_EVIDENCE' if review else 'ORIGINAL_ARTICLE_AND_DATE_REVIEW_REQUIRED',
            'proposed_utc_target_start':start,'proposed_utc_target_end_exclusive':end,
            'timezone_policy':'UTC+7 local narrative hypothesis; not independently verified clock metadata' if review else '',
            'source_day_proposal_only':True,'precise_clock_inferred':False,'binary_label':'','training_ready':False})
    out=ROOT/'data/processed/label_review_cases';out.mkdir(parents=True,exist_ok=True)
    result=pd.DataFrame(rows).sort_values(['priority','record_id'])
    result.to_csv(out/'report_review_priorities.csv',index=False,encoding='utf-8-sig')
    summary={'report_candidates':len(result),'source_day_supported_proposals':int(result.proposed_utc_target_start.ne('').sum()),
        'labels_created':0,'training_ready':False,
        'policy':'Proposed local-calendar 24h intervals only; date support does not verify spatial unit, mechanism, issue time, archived forecast interval or availability. No clock-hour estimate is inferred from morning or witness uncertainty.',
        'source_sha256':{p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in [path,reviews_path,Path(__file__).resolve()]},
        'output_sha256':hashlib.sha256((out/'report_review_priorities.csv').read_bytes()).hexdigest()}
    (out/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
