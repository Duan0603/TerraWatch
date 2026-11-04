"""Explicit, streamed transfer bundle; no credentials, environments or unrelated files."""
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TARGET = ROOT.parent / 'geosentry-research-current-20261104.zip'


def main():
    selected = {}

    def add(path):
        if not path.is_file():
            raise FileNotFoundError(path)
        relative = path.relative_to(ROOT).as_posix()
        if set(path.relative_to(ROOT).parts) & {'.git', '.venv', '__pycache__'} or path.name == '.env':
            raise ValueError('Excluded path')
        selected[relative] = path

    def tree(relative, suffixes=None):
        for path in (ROOT / relative).rglob('*'):
            if path.is_file() and (suffixes is None or path.suffix in suffixes):
                add(path)

    for path in (ROOT / 'data/rasters').glob('*.tif'):
        add(path)
    assert len(selected) == 368
    for relative in ['data/processed/rain_late_patch_v1', 'data/processed/next24h_local_day_candidates',
                     'data/processed/next24h_local_day_gfs_context', 'data/processed/grid_static_features_national',
                     'data/processed/desinventar_vietnam_audit']:
        tree(relative, {'.csv', '.json', '.tif'})
    tree('data/forecast_archive/local_day_gfs', {'.json', '.tif'})
    for path in (ROOT / 'data/raw/gap_granules_nrt_late').glob('3B-*'):
        add(path)
    for relative in ['data/raw/vietnam.geojson', 'data/raw/vietnam_boundary_metadata.json',
                     'data/raw/vietnam_event_points.geojson', 'data/raw/vietnam_reports_points.geojson',
                     'data/raw/Landslides_LMR.zip', 'data/raw/final_gap_review_20261104/DI_export_vnm.zip',
                     'data/raw/final_gap_review_20261104/desinventar_receipt.json',
                     'data/processed/gap_product_identity/all_granule_metadata.csv',
                     'data/processed/gap_product_identity/summary.json',
                     'data/processed/label_audit/canonical_records.csv', 'data/processed/label_audit/summary.json',
                     'data/raw/gru_temporal_audit/lim_2024_published.pdf']:
        add(ROOT / relative)
    for name in ['BAT_DAU_TAI_DAY_VI.md', 'README.md', 'STATUS.json', 'SOURCES.md', 'DATA_CONTRACT.md',
                 'DATA_REQUEST_24H_VI.md', 'NEXT24H_LOCAL_DAY_VI.md', 'LOCAL_DAY_GFS_VI.md',
                 'GAP_PRODUCT_IDENTITY_VI.md', 'RAIN_LATE_PATCH_QA.json', 'LOCAL_DAY_GFS_QA.json',
                 'NEXT24H_LOCAL_DAY_QA.json', 'requirements.txt', 'train.py', 'prepare_grid_rain.py',
                 'prepare_next24h_windows.py', 'fetch_local_day_gfs.py', 'join_local_day_gfs.py',
                 'verify_local_day_gfs.py', 'build_late_rain_patch.py', 'verify_late_rain_patch.py',
                 'audit_gap_product_identity.py', 'package_current_research.py']:
        add(ROOT / name)
    experiment = ROOT / 'experiments/vietnam_gru_benchmark'
    for path in experiment.iterdir():
        if path.is_file() and path.suffix in {'.py', '.md', '.json', '.txt'}:
            add(path)
    for path in (experiment / 'outputs').rglob('*'):
        if path.is_file() and 'download_check' not in path.relative_to(experiment).parts and path.suffix in {'.csv', '.json', '.pt', '.png'}:
            add(path)
    total = sum(p.stat().st_size for p in selected.values())
    print('PACKING', len(selected), 'files', total, 'bytes', flush=True)
    entries = {}
    with zipfile.ZipFile(TARGET, 'w', compression=zipfile.ZIP_STORED, allowZip64=True) as archive:
        for index, (name, path) in enumerate(sorted(selected.items()), 1):
            digest = hashlib.sha256()
            before = path.stat()
            with path.open('rb') as source, archive.open(ROOT.name+'/'+name, 'w', force_zip64=True) as dest:
                while block := source.read(1024*1024):
                    digest.update(block)
                    dest.write(block)
            after = path.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise ValueError('Source changed during packaging: '+name)
            entries[name] = {'sha256': digest.hexdigest(), 'bytes': before.st_size}
            if index % 60 == 0:
                print('PACKED', index, '/', len(selected), flush=True)
        patch = json.loads((ROOT / 'data/processed/rain_late_patch_v1/manifest.json').read_text())
        overrides = {Path(m['canonical_source']).name: 'data/processed/rain_late_patch_v1/'+m['variant_file'] for m in patch['months']}
        catalog = []
        for path in sorted((ROOT / 'data/rasters').glob('*.tif')):
            original = path.relative_to(ROOT).as_posix()
            effective = overrides.get(path.name, original)
            catalog.append({'name': path.name, 'canonical_path': original, 'effective_research_path': effective,
                            'effective_sha256': entries[effective]['sha256'],
                            'variant': 'IMERG_LATE_PATCH_V1' if effective != original else 'ORIGINAL'})
        catalog_path = ROOT / 'effective_raster_catalog.json'
        catalog_path.write_text(json.dumps({'rasters': catalog, 'policy': 'Research selection only; not a uniform-product or as-issued history.'}, indent=2), encoding='utf-8')
        payload = catalog_path.read_bytes()
        archive.writestr(ROOT.name+'/'+catalog_path.name, payload)
        entries[catalog_path.name] = {'sha256': hashlib.sha256(payload).hexdigest(), 'bytes': len(payload)}
        manifest = {'purpose': 'Current research data and runnable retrospective benchmark, NOT a verified NEXT24H training dataset',
                    'canonical_rasters': 368, 'late_patch_variant_months': 2, 'rain_gap_hours_patched_in_variant': 7,
                    'effective_raster_catalog': catalog_path.name, 'verified_next24h_ready': False,
                    'excluded': ['credentials', 'tokens', '.env', '.venv', '.git', 'unrelated workspace files'],
                    'entries': entries}
        manifest_path = ROOT / 'TRANSFER_CURRENT_MANIFEST.json'
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
        archive.writestr(ROOT.name+'/'+manifest_path.name, manifest_path.read_bytes())
    print('CHECKING_ARCHIVE_CRC', flush=True)
    with zipfile.ZipFile(TARGET) as archive:
        assert archive.testzip() is None
        assert len(archive.infolist()) == len(entries)+1
    print('HASHING_FINAL_ARCHIVE', flush=True)
    digest = hashlib.sha256()
    with TARGET.open('rb') as source:
        while block := source.read(1024*1024):
            digest.update(block)
    qa = {'bundle': TARGET.name, 'bytes': TARGET.stat().st_size, 'sha256': digest.hexdigest(),
          'data_members_verified_crc': len(entries), 'all_source_files_stable_during_packaging': True,
          'canonical_raster_files': 368, 'all_seven_hours_filled_in_separate_research_variant': True,
          'verified_next24h_training_ready': False,
          'manifest_sha256': hashlib.sha256(manifest_path.read_bytes()).hexdigest()}
    (ROOT / 'TRANSFER_CURRENT_QA.json').write_text(json.dumps(qa, indent=2), encoding='utf-8')
    print(json.dumps(qa, indent=2), flush=True)


if __name__ == '__main__':
    main()
