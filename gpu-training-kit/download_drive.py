"""Download only this kit's export folder. Verify Drive MD5 and size; resume .part files."""
import concurrent.futures
import hashlib
import json
import time
import argparse
from pathlib import Path
import ee
import requests
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

ROOT = Path(__file__).resolve().parent
FOLDER = '1Wsmj7t7n6EBrAy7wZMxbNr6rq1PJ1uYW'


def digest(path):
    h = hashlib.md5()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def list_files(credentials):
    drive = build('drive', 'v3', credentials=credentials, cache_discovery=False)
    files, token = [], None
    while True:
        response = drive.files().list(q=f"trashed=false and '{FOLDER}' in parents",
            fields='nextPageToken,files(id,name,size,md5Checksum)', pageSize=1000, pageToken=token).execute()
        files.extend(response['files'])
        token = response.get('nextPageToken')
        if not token:
            return files


def download_file(file, credentials):
    name = file['name']
    if Path(name).name != name or not name.endswith('.tif'):
        raise ValueError('Unexpected export filename')
    folder = ROOT / 'data' / 'rasters'
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / name
    size, checksum = int(file['size']), file['md5Checksum']
    if target.exists() and target.stat().st_size == size and digest(target) == checksum:
        return {**file, 'local_status': 'verified', 'local_path': str(target.relative_to(ROOT))}
    partial = target.with_suffix('.tif.part')
    for attempt in range(4):
        try:
            offset = partial.stat().st_size if partial.exists() else 0
            if offset > size:
                raise ValueError('Partial file larger than server file; preserve and inspect manually')
            if offset < size:
                # Independent transport per worker; tokens never leave memory/log into the kit.
                from google.auth.transport.requests import AuthorizedSession
                with AuthorizedSession(credentials) as session:
                    with session.get(f"https://www.googleapis.com/drive/v3/files/{file['id']}",
                                     params={'alt': 'media'}, headers={'Range': f'bytes={offset}-'} if offset else {},
                                     stream=True, timeout=(30, 120)) as response:
                        response.raise_for_status()
                        if response.status_code == 206 and not response.headers.get('Content-Range', '').startswith(f'bytes {offset}-'):
                            raise ValueError('Unexpected server range')
                        mode = 'ab' if offset and response.status_code == 206 else 'wb'
                        with partial.open(mode) as stream:
                            for block in response.iter_content(8 * 1024 * 1024):
                                stream.write(block)
            if partial.stat().st_size != size or digest(partial) != checksum:
                # Keep suspect bytes for audit; next attempt starts a fresh partial file.
                partial.replace(partial.with_suffix(f'.bad-{int(time.time())}'))
                raise ValueError('Size/MD5 mismatch')
            partial.replace(target)
            print('VERIFIED', name, size, flush=True)
            return {**file, 'local_status': 'verified', 'local_path': str(target.relative_to(ROOT))}
        except Exception:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--require-history', action='store_true')
    args = parser.parse_args()
    credentials = ee.data.get_persistent_credentials()
    credentials.refresh(Request())
    files = list_files(credentials)
    if not files:
        raise RuntimeError('Export folder empty; refusing to report successful download')
    by_name = {}
    for file in files:
        if not file['name'].endswith('.tif'):
            continue
        previous = by_name.get(file['name'])
        if previous and previous['md5Checksum'] != file['md5Checksum']:
            raise RuntimeError(f"Conflicting same-name Drive files: {file['name']}")
        by_name[file['name']] = file
    files = list(by_name.values())
    if args.require_history:
        jobs = json.loads((ROOT / 'data/raw/rain_history_jobs.json').read_text(encoding='utf-8'))['jobs']
        if any(j['state'] != 'COMPLETED' for j in jobs):
            raise RuntimeError('Not all monthly exports completed')
        expected = {'vietnam_rain_' + j['start'].replace('-', '') + '_' + j['end'].replace('-', '') + '.tif' for j in jobs}
        expected.add('vietnam_soil.tif')
        original = json.loads((ROOT / 'data/raw/drive_export_files.json').read_text(encoding='utf-8'))
        expected.update(f['name'] for f in original if f['name'].startswith('vietnam_terrain'))
        missing = expected - set(by_name)
        if missing:
            raise RuntimeError(f'{len(missing)} expected exported files not yet visible in pinned Drive folder')
    results, errors = [], []
    # Each worker gets independent credential state to avoid simultaneous refresh races.
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        futures = {executor.submit(download_file, f, ee.data.get_persistent_credentials()): f for f in files}
        for future in concurrent.futures.as_completed(futures):
            try:
                results.append(future.result())
            except Exception as error:
                errors.append({'file': futures[future]['name'], 'error': type(error).__name__})
    manifest = {'verified_count': len(results), 'files': results, 'errors': errors}
    path = ROOT / 'data' / 'raw' / 'local_raster_manifest.json'
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    temp.replace(path)
    print('DOWNLOAD_RESULT', len(results), 'verified;', len(errors), 'errors', flush=True)
    if errors:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
