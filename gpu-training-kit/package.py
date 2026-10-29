"""Rebuild transfer ZIP; exclude local environments, Git metadata and temporary files."""
import hashlib
import json
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parent
target = root.parent / 'geosentry-gpu-kit-vietnam.zip'
excluded = {'.git', '.venv', '__pycache__'}
files = [p for p in root.rglob('*') if p.is_file() and not excluded.intersection(p.relative_to(root).parts)
         and 'rasters' not in p.relative_to(root).parts
         and p.suffix not in {'.pyc', '.zip'} and p.name not in {'.env', 'SHA256SUMS.json'}]
hashes = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
(root / 'SHA256SUMS.json').write_text(json.dumps(hashes, indent=2), encoding='utf-8')
with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as archive:
    for p in files + [root / 'SHA256SUMS.json']:
        archive.write(p, root.name + '/' + p.relative_to(root).as_posix())
print(target, target.stat().st_size, 'bytes;', len(files) + 1, 'files')
