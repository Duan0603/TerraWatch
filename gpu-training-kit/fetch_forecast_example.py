"""Fetch verifiable GFS archived forecast fields for the 2023-08-05 event day.
Not complete forecast coverage. Historical availability time is UNKNOWN.
"""
import hashlib
import json
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent / 'data/raw/gfs_20230804_00'


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    manifest = {'run_initialization_utc': '2023-08-04T00:00:00Z',
                'forecast_valid_interval': ['2023-08-05T00:00:00Z', '2023-08-06T00:00:00Z'],
                'historical_available_at': None,
                'warning': 'Actual issue/availability time and occurrence time need independent verification. Do not substitute initialization for availability.',
                'fields': []}
    for hour, interval in [(24, ':0-1 day acc fcst:'), (48, ':0-2 day acc fcst:')]:
        url = f'https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.20230804/00/atmos/gfs.t00z.pgrb2.0p25.f{hour:03}'
        idx = requests.get(url + '.idx', timeout=30)
        idx.raise_for_status()
        lines = idx.text.splitlines()
        matches = [i for i, line in enumerate(lines) if ':APCP:surface:' in line and interval in line]
        if len(matches) != 1 or matches[0] + 1 >= len(lines):
            raise ValueError('Expected unique cumulative precipitation field with bounded byte range')
        i = matches[0]
        start, end = int(lines[i].split(':')[1]), int(lines[i+1].split(':')[1]) - 1
        if not 0 < end-start < 10_000_000:
            raise ValueError('Unexpected GRIB field size')
        with requests.get(url, headers={'Range': f'bytes={start}-{end}'}, stream=True, timeout=60) as response:
            if response.status_code != 206 or not response.headers.get('Content-Range', '').startswith(f'bytes {start}-{end}/'):
                raise ValueError('Server did not honor bounded byte range')
            payload = response.content
        if len(payload) != end-start+1 or payload[:4] != b'GRIB' or payload[-4:] != b'7777':
            raise ValueError('Incomplete/invalid GRIB field')
        name = f'apcp_0_to_{hour}h.grib2'
        (ROOT / name).write_bytes(payload)
        (ROOT / f'f{hour:03}.idx').write_text(idx.text, encoding='utf-8')
        manifest['fields'].append({'file': name, 'url': url, 'range': [start, end], 'index_line': lines[i],
                                   'size': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()})
        print('FORECAST_FIELD_VERIFIED', name, len(payload), flush=True)
    (ROOT / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
