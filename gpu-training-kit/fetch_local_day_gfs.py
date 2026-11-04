"""Fetch original GFS accumulation fields for exact local-day windows, not prorated days."""
import json
from datetime import datetime, timezone
from pathlib import Path

import ee
import numpy as np
import pandas as pd
import rasterio
import requests

from prepare_next24h_windows import ROOT, sha, clocks

OUT = ROOT / 'data/forecast_archive/local_day_gfs'
LEADS = [11, 12, 18, 24, 30, 35]
COEFFICIENTS = [-1, 1, 1, 1, 1, 1]
DOC = 'https://developers.google.com/earth-engine/datasets/catalog/NOAA_GFS0P25'


def main():
    source = ROOT / 'data/processed/next24h_local_day_candidates/forecast_interval_audit.csv'
    days = pd.read_csv(source).target_local_date.tolist()
    OUT.mkdir(parents=True, exist_ok=True)
    ee.Initialize(project='nhien-504619')
    country = ee.FeatureCollection(json.loads((ROOT / 'data/raw/vietnam.geojson').read_text())).geometry()
    grid = {'crs': 'EPSG:4326', 'crsTransform': [.25, 0, -180.125, 0, -.25, 90.125]}
    images, records, missing = [], [], []
    for day in days:
        issue, _ = clocks(day)
        run = issue-pd.Timedelta(hours=11)  # Previous day 06Z, not a claimed publication timestamp.
        if run < pd.Timestamp('2017-07-10T00:00:00Z'):
            missing.append({'target_local_date': day, 'reason': 'HOURLY_ENDPOINTS_NOT_IN_DOCUMENTED_EE_ARCHIVE_PERIOD',
                            'target_start_utc': issue.isoformat(), 'target_end_utc': (issue+pd.Timedelta(hours=24)).isoformat()})
            continue
        collection = ee.ImageCollection('NOAA/GFS0P25').filter(ee.Filter.eq('creation_time', int(run.timestamp()*1000)))
        selected = collection.filter(ee.Filter.inList('forecast_hours', LEADS))
        metadata = selected.map(lambda image: image.set('audit_metadata', image.toDictionary(
            ['system:index', 'creation_time', 'forecast_time', 'forecast_hours']))).aggregate_array('audit_metadata').getInfo()
        if sorted(m['forecast_hours'] for m in metadata) != LEADS:
            missing.append({'target_local_date': day, 'reason': 'MISSING_OR_DUPLICATE_REQUIRED_LEADS',
                            'available_leads': sorted(m['forecast_hours'] for m in metadata)})
            continue
        terms = []
        for lead, coefficient in zip(LEADS, COEFFICIENTS):
            m = next(m for m in metadata if m['forecast_hours'] == lead)
            assert m['creation_time'] == int(run.timestamp()*1000)
            assert m['forecast_time'] == int((run+pd.Timedelta(hours=lead)).timestamp()*1000)
            name = f'gfs_{day.replace("-", "")}_f{lead:03}'
            images.append(selected.filter(ee.Filter.eq('forecast_hours', lead)).first()
                          .select('total_precipitation_surface').rename(name).reproject(**grid).clip(country))
            duration = ((lead-1) % 6)+1
            terms.append({'forecast_hours': lead, 'coefficient': coefficient,
                'accumulation_start_utc': (run+pd.Timedelta(hours=lead-duration)).isoformat(),
                'accumulation_end_utc': (run+pd.Timedelta(hours=lead)).isoformat(),
                'band': len(images), 'band_name': name, 'source_metadata': m})
        records.append({'target_local_date': day, 'target_start_utc': issue.isoformat(),
            'target_end_utc': (issue+pd.Timedelta(hours=24)).isoformat(),
            'run_initialization_utc': run.isoformat(), 'run_before_target_hours': 11,
            'historical_available_at': None, 'historical_availability_verified': False,
            'terms': terms})
        print('FOUND_HOURLY_GFS', day, flush=True)
    if not images:
        raise ValueError('No complete forecast fields found')
    (OUT / 'queried_metadata.json').write_text(json.dumps({'days': records, 'held_days': missing}, indent=2), encoding='utf-8')
    stack = ee.Image.cat(images).clip(country).toFloat()
    expected_names = [term['band_name'] for record in records for term in record['terms']]
    if stack.bandNames().getInfo() != expected_names:
        raise ValueError('Earth Engine stack band order differs from the manifest')
    url = stack.getDownloadURL({'format': 'GEO_TIFF', 'filePerBand': False,
        'region': ee.Geometry.Rectangle([101.75, 8, 110, 23.75], geodesic=False),
        'crs': 'EPSG:4326', 'crs_transform': [.25, 0, -180.125, 0, -.25, 90.125]})
    response = requests.get(url, timeout=180)
    response.raise_for_status()
    path = OUT / 'gfs_accumulation_terms.tif'
    temp = path.with_suffix('.tif.part')
    temp.write_bytes(response.content)
    downloaded_sha256 = sha(temp)
    with rasterio.open(temp, 'r+') as dataset:
        assert dataset.count == len(images)
        # EE's GeoTIFF response can omit descriptions. Set labels only after checking server band order.
        for band, name in enumerate(expected_names, 1):
            if dataset.descriptions[band-1] not in (None, name):
                raise ValueError('Unexpected downloaded band description')
            dataset.set_band_description(band, name)
        for record in records:
            data = dataset.read([t['band'] for t in record['terms']], masked=True)
            assert data.count() and np.isfinite(data.compressed()).all() and (data.compressed() >= 0).all()
            for term in record['terms']:
                assert dataset.descriptions[term['band']-1] == term['band_name']
            first_hour = data[1]-data[0]
            total = first_hour+data[2]+data[3]+data[4]+data[5]
            record['valid_pixels_all_terms'] = int(total.count())
            record['negative_first_hour_pixels'] = int(np.ma.sum(first_hour < 0))
            record['negative_total_pixels'] = int(np.ma.sum(total < 0))
            record['min_total_mm'] = float(total.min())
            record['max_total_mm'] = float(total.max())
    temp.replace(path)
    manifest = {'source': 'NOAA/GFS0P25 total_precipitation_surface', 'documentation': DOC,
        'created_utc': datetime.now(timezone.utc).isoformat(), 'file': path.name, 'sha256': sha(path),
        'requested_target_days': len(days), 'downloaded_target_days': len(records),
        'raw_bands': len(images), 'formula': 'C12-C11+C18+C24+C30+C35 from previous-day 06Z run',
        'http_payload_sha256_before_local_band_labels': downloaded_sha256,
        'server_stack_band_order_verified': True,
        'intervals': '11-12,12-18,18-24,24-30,30-35 forecast hours; total 24h from local 00:00',
        'cohort_input_sha256': sha(source), 'country_clip_sha256': sha(ROOT / 'data/raw/vietnam.geojson'),
        'historical_availability_verified': False, 'training_ready': False, 'days': records, 'held_days': missing,
        'policy': 'Original forecast fields from the archive, not observed future rainfall or a later reforecast. Run time is not proven download availability. Negative derived increments are retained for QA, never silently clipped.'}
    (OUT / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print(json.dumps({'downloaded_days': len(records), 'held_days': len(missing), 'bands': len(images),
        'bytes': path.stat().st_size, 'negative_first_hour_pixels': sum(r['negative_first_hour_pixels'] for r in records)}, indent=2), flush=True)


if __name__ == '__main__':
    main()
