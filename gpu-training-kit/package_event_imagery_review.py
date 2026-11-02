"""Allowlisted self-contained imagery review package, without accounts or signed URLs."""
import hashlib
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'data/processed/event_imagery_review'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    selected = set(['EVENT_IMAGERY_REVIEW_VI.md', 'requirements.txt',
                    'prepare_event_imagery_review.py', 'finalize_event_imagery_review.py',
                    'prepare_observation_review.py', 'verify_public_event_cases.py',
                    'test_event_imagery_review.py', 'event_imagery_visual_review.json',
                    'package_event_imagery_review.py'])
    for filename in ['summary.json', 'visual_review_qa.json']:
        path = OUT / filename
        selected.add(path.relative_to(ROOT).as_posix())
        summary = json.loads(path.read_text(encoding='utf-8'))
        for name, digest in summary['source_sha256'].items():
            if sha((ROOT / name).read_bytes()) != digest:
                raise ValueError('Changed source: ' + name)
            selected.add(name)
        for name, digest in summary['output_sha256'].items():
            source = OUT / name
            if sha(source.read_bytes()) != digest:
                raise ValueError('Changed output: ' + name)
            selected.add(source.relative_to(ROOT).as_posix())
    members = {}
    for name in sorted(selected):
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT.resolve()) or path.suffix not in {'.py', '.json', '.geojson', '.csv', '.tif', '.png', '.txt', '.md'}:
            raise ValueError('Unexpected bundle path')
        payload = path.read_bytes()
        if path.suffix in {'.json', '.geojson', '.csv', '.txt', '.md', '.py'}:
            if re.search(rb'[?&](?:sig|se|sp|sv)=', payload, re.IGNORECASE):
                raise ValueError('Signed URL material must not be packaged')
        members[name] = payload
    manifest = {name: sha(payload) for name, payload in members.items()}
    members['BUNDLE_SHA256.json'] = json.dumps(manifest, indent=2).encode()
    target = ROOT.parent / 'geosentry-event-imagery-review.zip'
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, payload in members.items():
            archive.writestr('event-imagery-review/' + name, payload)
    with zipfile.ZipFile(target) as archive:
        if archive.testzip() is not None:
            raise ValueError('ZIP CRC failure')
        for name, digest in manifest.items():
            if sha(archive.read('event-imagery-review/' + name)) != digest:
                raise ValueError('ZIP member digest mismatch')
    result = dict(path=str(target), files=len(members), bytes=target.stat().st_size,
                  sha256=sha(target.read_bytes()), member_sha256_and_crc_verified=True,
                  training_labels_created=0)
    (ROOT / 'EVENT_IMAGERY_BUNDLE_QA.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
