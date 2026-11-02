"""Export an explicit facts/code allowlist; full article snapshots stay local."""
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILES = [
    'PUBLIC_EVENT_CRAWL_VI.md', 'crawl_public_events.py', 'public_crawl_sources.json',
    'prepare_public_event_cases.py', 'public_event_reviews.json',
    'test_public_crawl.py', 'test_public_event_cases.py',
    'package_public_event_review.py', 'requirements.txt',
    'data/processed/public_event_crawl/article_candidates.csv',
    'data/processed/public_event_crawl/case_candidates.csv',
    'data/processed/public_event_crawl/case_source_relations.csv',
    'data/processed/public_event_crawl/summary.json',
    'data/processed/public_event_crawl/case_summary.json',
]


def main():
    for summary_name in ['summary.json', 'case_summary.json']:
        summary = json.loads((ROOT / 'data/processed/public_event_crawl' / summary_name).read_text(encoding='utf-8'))
        for path, digest in summary['source_sha256'].items():
            if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != digest:
                raise ValueError(f'Source changed: {path}')
    members = {p: (ROOT / p).read_bytes() for p in FILES}
    manifest = {p: hashlib.sha256(data).hexdigest() for p, data in members.items()}
    manifest['note'] = ('Facts/code only. Raw HTML, full article text and robots snapshots remain on the collection machine. '
                        'Re-crawl before prepare_public_event_cases.py on another machine; website content may change. '
                        'These are review candidates, not training labels.')
    members['BUNDLE_MANIFEST.json'] = json.dumps(manifest, indent=2).encode()
    target = ROOT.parent / 'geosentry-public-event-review.zip'
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as bundle:
        for name, data in members.items():
            bundle.writestr('public-event-review/' + name, data)
    with zipfile.ZipFile(target) as bundle:
        if bundle.testzip() is not None:
            raise ValueError('ZIP CRC failure')
        for name, expected in manifest.items():
            if name == 'note':
                continue
            if hashlib.sha256(bundle.read('public-event-review/' + name)).hexdigest() != expected:
                raise ValueError('ZIP digest mismatch')
    result = dict(path=str(target), files=len(members), bytes=target.stat().st_size,
                  sha256=hashlib.sha256(target.read_bytes()).hexdigest(), crc_and_member_hashes_verified=True,
                  full_articles_included=False, training_labels_created=0)
    (ROOT / 'PUBLIC_EVENT_BUNDLE_QA.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
