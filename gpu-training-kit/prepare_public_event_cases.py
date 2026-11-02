"""Validate pinned public evidence and export review candidates, never training labels."""
import csv
import hashlib
import json
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW = ROOT / 'data/raw/public_event_crawl'
OUT = ROOT / 'data/processed/public_event_crawl'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    crawl = json.loads((OUT / 'summary.json').read_text(encoding='utf-8'))
    # Validate the entire crawl closure before trusting any extracted evidence.
    for path, expected in crawl['source_sha256'].items():
        if sha(ROOT / path) != expected:
            raise ValueError(f'Changed crawl source: {path}')
    if sha(OUT / 'article_candidates.csv') != crawl['output_sha256']:
        raise ValueError('Changed article table')
    manifest = json.loads((RAW / 'run_manifest.json').read_text(encoding='utf-8'))
    current_articles = {r['article_id']: r for r in manifest['pages']}
    config = json.loads((ROOT / 'public_event_reviews.json').read_text(encoding='utf-8'))
    cases, relations, pins = [], [], {}
    seen = set()
    for case in config['cases']:
        if case['case_id'] in seen:
            raise ValueError('Duplicate case identifier')
        seen.add(case['case_id'])
        if date.fromisoformat(case['date_start']) > date.fromisoformat(case['date_end']):
            raise ValueError('Reversed local calendar dates')
        metadata_path = RAW / (case['article_id'] + '.json')
        if case['article_id'] not in current_articles or metadata_path.relative_to(ROOT).as_posix() not in crawl['source_sha256']:
            raise ValueError('Case article outside validated crawl closure')
        article = json.loads(metadata_path.read_text(encoding='utf-8'))
        if any(article.get(k) != current_articles[case['article_id']].get(k)
               for k in ['source_url', 'html_file', 'html_sha256', 'text_file', 'body_text_sha256', 'lead_file', 'lead_text_sha256']):
            raise ValueError('Case metadata differs from validated manifest')
        if any(article[k] not in crawl['source_sha256'] for k in ['html_file', 'text_file', 'lead_file']):
            raise ValueError('Case evidence outside validated crawl closure')
        if article['status'] != 'ARTICLE_EXTRACTED_NOT_VERIFIED':
            raise ValueError('Evidence must have an extracted article body')
        texts = {}
        for kind, field, digest in [('body', 'text_file', 'body_text_sha256'), ('lead', 'lead_file', 'lead_text_sha256')]:
            path = ROOT / article[field]
            if sha(path) != article[digest]:
                raise ValueError('Text digest mismatch')
            texts[kind] = path.read_text(encoding='utf-8')
        for kind, cue in case['cues']:
            if cue not in texts[kind]:
                raise ValueError(f'Missing evidence cue: {case["case_id"]} {cue}')
        row = {k: v for k, v in case.items() if k != 'cues'}
        row.update(source_url=article['source_url'], published_at_raw=article['published_at_raw'],
                   reviewer='AGENT_SCREENED_NOT_EXPERT_VALIDATED',
                   event_date_verified=False, latitude='', longitude='', assessment_unit='',
                   storm_independence_verified=False, binary_label='', training_ready=False)
        cases.append(row)
        relations.append(dict(case_id=case['case_id'], article_id=case['article_id'],
                              source_url=article['source_url'], html_sha256=article['html_sha256'],
                              body_sha256=article['body_text_sha256'], lead_sha256=article['lead_text_sha256'],
                              cues_json=json.dumps(case['cues'], ensure_ascii=False)))
    for filename, rows in [('case_candidates.csv', cases), ('case_source_relations.csv', relations)]:
        with (OUT / filename).open('w', encoding='utf-8-sig', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    for path in [ROOT / 'public_event_reviews.json', Path(__file__), OUT / 'summary.json',
                 OUT / 'case_candidates.csv', OUT / 'case_source_relations.csv']:
        pins[path.relative_to(ROOT).as_posix()] = sha(path)
    result = dict(case_candidates=len(cases), primary_articles=len({r['article_id'] for r in cases}),
                  reporting_groups_not_verified_independent_storms=len({r['group'] for r in cases}),
                  date_basis_counts=dict(Counter(r['date_basis'] for r in cases)),
                  verified_training_labels=0, verified_absence_labels=0, training_ready=False,
                  source_sha256=pins, policy=config['policy'])
    (OUT / 'case_summary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return cases


if __name__ == '__main__':
    build()
