"""Explicit allowlist bundle, separate from the training ZIP and account files."""
import hashlib
import json
import zipfile
import argparse
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parent


def check_unsigned_blob_urls(value):
    if isinstance(value,dict):
        for child in value.values():check_unsigned_blob_urls(child)
    elif isinstance(value,list):
        for child in value:check_unsigned_blob_urls(child)
    elif isinstance(value,str) and value.startswith('https://'):
        parsed=urlsplit(value)
        if parsed.netloc.endswith('.blob.core.windows.net') and parsed.query:
            raise ValueError('Refusing to bundle signed blob URL')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',default='geosentry-observation-review.zip')
    args=parser.parse_args()
    if Path(args.output).name!=args.output or not args.output.endswith('.zip'):
        raise ValueError('Output must be a ZIP basename in the workspace')
    files=[ROOT/name for name in ['prepare_observation_review.py','prepare_label_review_cases.py',
        'verify_observation_review.py','test_observation_review.py','package_observation_review.py',
        'REVIEW_REQUIREMENTS.txt','OBSERVATION_REVIEW_VI.md','OBSERVATION_REVIEW_QA.json',
        'observation_visual_screening.json','source_evidence_reviews.json',
        'data/processed/non_event_review/review_queue.csv',
        'data/processed/non_event_review/review_cells.geojson',
        'data/processed/label_audit/retrospective_candidates.csv']]
    for folder in ['data/raw/observation_review_sentinel2','data/processed/observation_review','data/processed/label_review_cases']:
        files.extend(p for p in (ROOT/folder).rglob('*') if p.is_file() and p.suffix in {'.json','.csv','.png','.tif'})
    reviews=json.loads((ROOT/'source_evidence_reviews.json').read_text(encoding='utf-8'))
    files.extend(ROOT/row['snapshot_file'] for row in reviews['records'] if row['record_id'] in {'reports:805','reports:4528'})
    payloads={p.relative_to(ROOT).as_posix():p.read_bytes() for p in sorted(set(files))}
    for name,payload in payloads.items():
        if name.endswith('.json'):check_unsigned_blob_urls(json.loads(payload))
    manifest={name:hashlib.sha256(data).hexdigest() for name,data in payloads.items()}
    payloads['BUNDLE_SHA256SUMS.json']=json.dumps(manifest,indent=2).encode()
    target=ROOT.parent/args.output
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as archive:
        for name,payload in payloads.items():archive.writestr('observation-review-kit/'+name,payload)
    print(target.name,target.stat().st_size,'bytes;',len(payloads),'files')


if __name__=='__main__':main()
