"""Download separate alternative rainfall for exactly the seven GPM-missing hours.
Original monthly GPM files are NEVER changed. ERA5 accumulation timestamps are
end-of-hour, so H..H+1 uses the hourly band at H+1. Rates/amounts output in mm.
"""
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import ee
import numpy as np
import rasterio
import requests

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'data/gap_alternatives'
SOURCES = [
    ('gsmap_raw', 'JAXA/GPM_L3/GSMaP/v8/operational', 'hourlyPrecipRate', 1, 0),
    ('gsmap_gauge_adjusted', 'JAXA/GPM_L3/GSMaP/v8/operational', 'hourlyPrecipRateGC', 1, 0),
    ('era5_land', 'ECMWF/ERA5_LAND/HOURLY', 'total_precipitation_hourly', 1000, 1),
]


def main():
    ee.Initialize(project='nhien-504619')
    OUT.mkdir(parents=True, exist_ok=True)
    gaps = json.loads((ROOT / 'data/raw/gpm_source_gaps.json').read_text())
    hours = sorted({s[:13] + ':00:00Z' for g in gaps for s in g['missing_halfhours_utc']})
    assert len(hours) == 7
    country = ee.FeatureCollection(json.loads((ROOT / 'data/raw/vietnam.geojson').read_text())).geometry()
    with rasterio.open(ROOT / 'data/rasters/vietnam_rain_20230729_20230806.tif') as reference:
        transform = reference.transform
        crs = str(reference.crs)
        extent = list(reference.bounds)
        width, height = reference.width, reference.height
    region = ee.Geometry.Rectangle(extent, proj=crs, geodesic=False)
    manifest = {'created_utc': datetime.now(timezone.utc).isoformat(), 'hours_utc': hours,
        'hours_vietnam': [(datetime.fromisoformat(h.replace('Z', '+00:00')) + timedelta(hours=7)).strftime('%Y-%m-%d %H:%M') for h in hours],
        'purpose': 'Separate research alternatives, NOT original IMERG and NOT operational forecast inputs',
        'original_gpm_modified': False, 'automatically_merged': False, 'sources': []}
    for name, collection_id, band, multiplier, timestamp_offset in SOURCES:
        collection = ee.ImageCollection(collection_id)
        images, provenance = [], []
        for hour in hours:
            start = ee.Date(hour)
            source_time = start.advance(timestamp_offset, 'hour')
            match = collection.filterDate(source_time, source_time.advance(1, 'hour'))
            if match.size().getInfo() != 1:
                raise ValueError(f'{name}: missing or ambiguous image for {hour}')
            image = ee.Image(match.first())
            metadata = image.toDictionary(['system:index', 'system:time_start', 'status']).getInfo()
            label = datetime.fromisoformat(hour.replace('Z', '+00:00')).strftime('rain_%Y%m%d_%H')
            images.append(image.select(band).multiply(multiplier).rename(label))
            provenance.append({'target_interval_start_utc': hour,
                'target_interval_end_utc': (datetime.fromisoformat(hour.replace('Z', '+00:00')) + timedelta(hours=1)).isoformat(),
                'source_timestamp_offset_hours': timestamp_offset, 'metadata': metadata})
        stack = ee.Image.cat(images).clip(country).toFloat()
        url = stack.getDownloadURL({'name': name, 'format': 'GEO_TIFF', 'region': region,
                                   'crs': crs, 'crs_transform': list(transform)[:6], 'filePerBand': False})
        response = requests.get(url, timeout=180)
        response.raise_for_status()
        temp = OUT / (name + '.tif.part')
        temp.write_bytes(response.content)
        with rasterio.open(temp) as dataset:
            if dataset.count != 7 or (dataset.width, dataset.height) != (width, height) or dataset.transform != transform:
                raise ValueError('Download not aligned with GPM reference grid')
            values = dataset.read(masked=True)
            valid = np.isfinite(values.data) & ~np.ma.getmaskarray(values)
            stats = []
            for i in range(7):
                good = values.data[i][valid[i]]
                if not len(good):
                    raise ValueError(f'{name}: empty hour {hours[i]}')
                stats.append({'hour_utc': hours[i], 'valid_pixels': len(good), 'min_mm': float(good.min()),
                              'max_mm': float(good.max()), 'negative_pixels': int((good < 0).sum())})
        path = OUT / (name + '.tif')
        temp.replace(path)
        row = {'file': path.name, 'collection': collection_id, 'band': band,
               'input_unit': 'm/hour' if name == 'era5_land' else 'mm/hour', 'output_unit': 'mm per target hour',
               'multiplier': multiplier, 'time_alignment': 'H+1 end timestamp for H..H+1' if timestamp_offset else 'hour H timestamp',
               'regridding': 'nearest-neighbour onto existing GPM grid, no increase of information resolution',
               'image_provenance': provenance, 'statistics': stats,
               'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'size_bytes': path.stat().st_size}
        manifest['sources'].append(row)
        (OUT / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
        print('DOWNLOADED_VERIFIED', name, '7 hours;', path.stat().st_size, 'bytes', flush=True)


if __name__ == '__main__':
    main()
