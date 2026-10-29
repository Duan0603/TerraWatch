"""Download country boundary and NASA inventory candidates; NOT training labels."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import requests
import sys

ROOT = Path(__file__).resolve().parent / 'data' / 'raw'
BASE = 'https://gis.earthdata.nasa.gov/portal/rest/services/Landslides'


def get(url, **kwargs):
    r = requests.get(url, timeout=90, **kwargs)
    r.raise_for_status()
    data = r.json()
    if isinstance(data, dict) and 'error' in data:
        raise RuntimeError(data['error'])
    return data


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    log = []
    def save(name, data, source, status='downloaded'):
        payload = json.dumps(data, ensure_ascii=False).encode('utf-8')
        (ROOT / name).write_bytes(payload)
        log.append({'file': name, 'source': source, 'status': status,
                    'sha256': hashlib.sha256(payload).hexdigest(),
                    'features': len(data.get('features', [])) if isinstance(data, dict) else None})
    boundary_url = 'https://www.geoboundaries.org/api/current/gbOpen/VNM/ADM0/'
    try:
        meta = get(boundary_url)
        save('vietnam_boundary_metadata.json', meta, boundary_url)
        save('vietnam.geojson', get(meta['gjDownloadURL']), meta['gjDownloadURL'])
    except Exception as e:
        log.append({'source': boundary_url, 'status': 'failed', 'error': str(e)})
    # Envelope is candidate retrieval only. Exact polygon/country audit is mandatory.
    # Includes a broad offshore envelope; these are not asserted sovereign boundaries.
    for service in ['COOLR_Reports_Points', 'COOLR_Events_Points', 'COOLR_Reports_Polygons', 'COOLR_Events_Polygons']:
        url = f'{BASE}/{service}/FeatureServer'
        try:
            layers = get(url, params={'f': 'json'})['layers']
            for layer in layers:
                endpoint = f"{url}/{layer['id']}"
                metadata = get(endpoint, params={'f': 'json'})
                save(f"{service}_{layer['id']}_metadata.json", metadata, endpoint)
                params = {'f': 'json', 'where': '1=1', 'geometry': '100,7,118,25',
                          'geometryType': 'esriGeometryEnvelope', 'inSR': 4326,
                          'spatialRel': 'esriSpatialRelIntersects', 'returnIdsOnly': 'true'}
                ids = get(endpoint + '/query', params=params).get('objectIds') or []
                features = []
                for start in range(0, len(ids), 200):
                    page = get(endpoint + '/query', params={'f': 'geojson', 'objectIds': ','.join(map(str, ids[start:start+200])),
                                                           'outFields': '*', 'outSR': 4326, 'returnGeometry': 'true'})
                    if page.get('exceededTransferLimit'):
                        raise RuntimeError('Server truncated inventory response')
                    features.extend(page['features'])
                returned = [f['properties'][metadata['objectIdField']] for f in features]
                if len(returned) != len(set(returned)) or set(returned) != set(ids):
                    raise RuntimeError('Object IDs missing/duplicated; incomplete download')
                save(f"{service}_{layer['id']}_candidates.geojson", {'type': 'FeatureCollection', 'features': features}, endpoint)
                if service == 'COOLR_Reports_Points':
                    vn = [f for f in features if f['properties'].get('country_code') in ['VN', 'VNM']]
                    save('vietnam_reports_points.geojson', {'type': 'FeatureCollection', 'features': vn}, endpoint,
                         'country_code_filtered_not_label_audited')
                if service == 'COOLR_Events_Points':
                    vn = [f for f in features if f['properties'].get('country_code') in ['VN', 'VNM']]
                    save('vietnam_event_points.geojson', {'type': 'FeatureCollection', 'features': vn}, endpoint,
                         'country_code_filtered_not_label_audited')
                print(service, layer['id'], len(features), 'candidate features', flush=True)
        except Exception as e:
            log.append({'source': url, 'status': 'failed', 'error': str(e)})
            print(service, 'FAILED:', e, flush=True)
    manifest = {'retrieved_at': datetime.now(timezone.utc).isoformat(), 'scope': 'Vietnam candidate envelope; exact country filtering required', 'files': log}
    (ROOT / 'download_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    if any(x['status'] == 'failed' for x in log):
        sys.exit('Partial download: read download_manifest.json; old files may remain, do not use them as new results.')


if __name__ == '__main__':
    main()
