"""Download archived GFS for every candidate association-day (not verified targets).
Four disjoint six-hour accumulations from a fixed previous-day 12Z model run.
Historical publication/arrival times remain unknown, never replaced by run time.
"""
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import ee
import numpy as np
import pandas as pd
import rasterio
import requests

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'data/forecast_archive'
LEADS = [18, 24, 30, 36]
# Previous-day 12Z +12h = day 00Z; intervals ending at +18,+24,+30,+36.


def target_days(frame):
    days = set()
    for row in frame.itertuples():
        days.update(d.strftime('%Y-%m-%d') for d in pd.date_range(
            row.occurrence_date_start, row.occurrence_date_end_inclusive))
    return sorted(d for d in days if d >= '2015-07-02')


def main():
    frame = pd.read_csv(ROOT / 'data/processed/label_audit/retrospective_candidates.csv')
    days = target_days(frame)
    ee.Initialize(project='nhien-504619')
    OUT.mkdir(parents=True, exist_ok=True)
    images, rows = [], []
    for day in days:
        start = datetime.fromisoformat(day).replace(tzinfo=timezone.utc)
        run = start - timedelta(hours=12)
        collection = (ee.ImageCollection('NOAA/GFS0P25')
            .filter(ee.Filter.eq('creation_time', int(run.timestamp()*1000)))
            .filter(ee.Filter.inList('forecast_hours', LEADS)))
        metadata = collection.map(lambda i: i.set('audit_metadata', i.toDictionary(
            ['system:index', 'creation_time', 'forecast_time', 'forecast_hours'])))
        metadata = metadata.aggregate_array('audit_metadata').getInfo()
        if sorted(m['forecast_hours'] for m in metadata) != LEADS:
            raise ValueError(f'{day}: missing or duplicate forecast lead')
        for m in metadata:
            if m['forecast_time'] != int(run.timestamp()*1000) + m['forecast_hours']*3600000:
                raise ValueError('Forecast valid time mismatch')
        band = collection.select('total_precipitation_surface')
        image = band.sum().updateMask(band.count().eq(4)).rename('gfs_' + day.replace('-', ''))
        images.append(image)
        rows.append({'association_day_utc': day, 'run_initialization_utc': run.isoformat(),
            'valid_start_utc': start.isoformat(), 'valid_end_utc': (start+timedelta(days=1)).isoformat(),
            'historical_available_at': None, 'lead_hours': LEADS, 'source_images': metadata})
        print('FOUND', day, flush=True)
    country = ee.FeatureCollection(json.loads((ROOT/'data/raw/vietnam.geojson').read_text())).geometry()
    stack = ee.Image.cat(images).clip(country).toFloat()
    url = stack.getDownloadURL({'format': 'GEO_TIFF', 'filePerBand': False,
        'region': ee.Geometry.Rectangle([101.75, 8, 110, 23.75], geodesic=False),
        'crs': 'EPSG:4326', 'crs_transform': [.25, 0, -180.125, 0, -.25, 90.125]})
    response = requests.get(url, timeout=180)
    response.raise_for_status()
    path = OUT/'gfs_association_days.tif'
    temp = path.with_suffix('.tif.part')
    temp.write_bytes(response.content)
    with rasterio.open(temp) as dataset:
        if dataset.count != len(days):
            raise ValueError('Wrong band count')
        data = dataset.read(masked=True)
        for i, row in enumerate(rows):
            values = data[i].compressed()
            if not len(values) or not np.isfinite(values).all() or (values < 0).any():
                raise ValueError(f'Invalid precipitation: {days[i]}')
            row['band'] = i+1
            row['min_mm'], row['max_mm'], row['valid_pixels'] = float(values.min()), float(values.max()), len(values)
    temp.replace(path)
    manifest = {'source': 'NOAA/GFS0P25', 'documentation': 'https://developers.google.com/earth-engine/datasets/catalog/NOAA_GFS0P25',
        'created_utc': datetime.now(timezone.utc).isoformat(), 'file': path.name,
        'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'unit': 'mm',
        'aggregation': 'Sum six-hour blocks ending at forecast leads 18,24,30,36; no overlapping accumulations',
        'purpose': 'Research covariates on UTC association-calendar anchors, NOT verified forecast target labels',
        'historical_availability_verified': False, 'operational_training_ready': False, 'days': rows}
    (OUT/'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print('VERIFIED', len(days), 'days', path.stat().st_size, 'bytes', flush=True)


if __name__ == '__main__':
    main()
