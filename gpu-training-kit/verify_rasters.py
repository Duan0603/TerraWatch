"""Read every rainfall band; check temporal coverage and static raster metadata.
No assumption that verified raster collection supplies valid supervised labels.
"""
import json
import math
from datetime import datetime, timedelta
from pathlib import Path
import numpy as np
import rasterio
from rasterio.features import geometry_mask, bounds
from rasterio.warp import transform_bounds, transform_geom, reproject
from rasterio.transform import from_origin

ROOT = Path(__file__).resolve().parent


def main():
    jobs = json.loads((ROOT / 'data/raw/rain_history_jobs.json').read_text())['jobs']
    result = {'rain_months': [], 'static_files': [], 'errors': [], 'warnings': [], 'real_training_ready': False}
    folder = ROOT / 'data/rasters'
    country = json.loads((ROOT / 'data/raw/vietnam.geojson').read_text(encoding='utf-8'))
    geometries = [f['geometry'] for f in country['features']]
    gap_path = ROOT / 'data/raw/gpm_source_gaps.json'
    known_gaps = json.loads(gap_path.read_text(encoding='utf-8')) if gap_path.exists() else []
    boxes = [bounds(g) for g in geometries]
    bbox = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
    left, bottom, right, top = transform_bounds('EPSG:4326', 'EPSG:32648', *bbox)
    shape = (math.ceil((top-bottom)/1000), math.ceil((right-left)/1000))
    transform = from_origin(left, top, 1000, 1000)
    country_mask = geometry_mask([transform_geom('EPSG:4326', 'EPSG:32648', g) for g in geometries],
                                out_shape=shape, transform=transform, invert=True)
    static_coverage = {kind: np.zeros(shape, dtype=np.uint8) for kind in ['terrain', 'soil']}
    for job in jobs:
        name = 'vietnam_rain_' + job['start'].replace('-', '') + '_' + job['end'].replace('-', '') + '.tif'
        expected = int((datetime.fromisoformat(job['end']) - datetime.fromisoformat(job['start'])).total_seconds() / 3600)
        try:
            with rasterio.open(folder / name) as source:
                if source.count != expected:
                    raise ValueError(f'Expected {expected} bands, got {source.count}')
                if source.crs != rasterio.crs.CRS.from_epsg(4326):
                    raise ValueError('Unexpected rainfall CRS')
                start = datetime.fromisoformat(job['start'])
                expected_names = tuple((start + timedelta(hours=i)).strftime('%Y%m%d_%H') + '_mm' for i in range(expected))
                if source.descriptions != expected_names:
                    raise ValueError('Rainfall band timestamps/order do not match requested interval')
                values = source.read(masked=True)
                # EE's clipped-out pixels can be NaN even with -9999 nodata metadata.
                valid = ~np.ma.getmaskarray(values) & np.isfinite(values.data)
                missing = np.where(valid.sum(axis=(1, 2)) == 0)[0].tolist()
                inside = geometry_mask(geometries, out_shape=(source.height, source.width), transform=source.transform, invert=True)
                if not inside.any():
                    raise ValueError('Empty country mask')
                coverage = (valid & inside[None]).sum(axis=(1, 2)) / inside.sum()
                incomplete = np.where(coverage < .99)[0].tolist()
                known_missing = {int((datetime.fromisoformat(t.replace('+00:00','')) - start).total_seconds() // 3600)
                    for gap in known_gaps if gap['start'] == job['start'] and gap['end'] == job['end']
                    for t in gap['missing_halfhours_utc']}
                observed = values.data[valid]
                if not len(observed) or not np.isfinite(observed).all() or observed.min() < 0:
                    raise ValueError('Nonfinite/negative/empty rainfall')
                row = {'file': name, 'hours': expected, 'missing_hours': missing,
                       'crs': str(source.crs), 'width': source.width, 'height': source.height,
                       'first_band': source.descriptions[0], 'last_band': source.descriptions[-1],
                       'minimum_country_center_pixel_coverage': float(coverage.min()),
                       'coverage_threshold': .99, 'undercovered_hours': incomplete,
                       'min_mm': float(observed.min()), 'max_mm': float(observed.max())}
                result['rain_months'].append(row)
                unexpected = sorted((set(missing) | set(incomplete)) - known_missing)
                if unexpected:
                    result['errors'].append({'file': name, 'unexpected_missing_or_undercovered_hours': unexpected})
                if known_missing:
                    result['warnings'].append({'file': name, 'known_source_missing_hours': sorted(known_missing),
                                               'policy': 'Preserved as nodata; exclude affected training windows.'})
        except Exception as error:
            result['errors'].append({'file': name, 'error': str(error)})
    for path in sorted(folder.glob('vietnam_terrain*.tif')) + sorted(folder.glob('vietnam_soil*.tif')):
        with rasterio.open(path) as source:
            kind = 'terrain' if path.name.startswith('vietnam_terrain') else 'soil'
            expected_bands = ('elevation_m', 'slope_deg') if path.name.startswith('vietnam_terrain') else ('clay_pct', 'sand_pct', 'bulk_density_g_cm3')
            if source.descriptions != expected_bands:
                result['errors'].append({'file': path.name, 'error': 'Unexpected static bands'})
            result['static_files'].append({'file': path.name, 'bands': source.count, 'crs': str(source.crs),
                                           'resolution': list(source.res), 'nodata': source.nodata,
                                           'descriptions': list(source.descriptions)})
            # Read base pixels before decimation. NaN-filled COG overview averages
            # otherwise spread coastal missing values into nearby valid land.
            sy, sx = max(1, round(1000/abs(source.res[1]))), max(1, round(1000/abs(source.res[0])))
            sample = source.read(masked=True)[:, ::sy, ::sx]
            good = (np.isfinite(sample.data) & ~np.ma.getmaskarray(sample)).all(axis=0).astype(np.uint8)
            projected = np.zeros(shape, dtype=np.uint8)
            reproject(good, projected, src_transform=source.transform * source.transform.scale(sx, sy),
                      src_crs=source.crs, dst_transform=transform, dst_crs='EPSG:32648', src_nodata=0, dst_nodata=0)
            static_coverage[kind] |= projected
    result['static_coverage_1km_center_mask'] = {k: float(v[country_mask].mean()) for k,v in static_coverage.items()}
    for kind, coverage in result['static_coverage_1km_center_mask'].items():
        # Source masks themselves exclude some locations; never invent soil values.
        source_baseline = json.loads((ROOT / 'source_coverage_expectations.json').read_text(encoding='utf-8'))
        threshold = .99 if kind == 'terrain' else source_baseline['soil_minimum_mask_mean'] - .015
        if coverage < threshold:
            result['errors'].append({'source': kind, 'country_coverage_at_1km': coverage, 'threshold': threshold})
        if coverage < .99:
            result['warnings'].append({'source': kind, 'missing_country_fraction_at_1km': 1-coverage,
                                       'policy': 'Missing remains unknown; exclude or return unavailable, never fill with zero.'})
    original = json.loads((ROOT / 'data/raw/drive_export_files.json').read_text(encoding='utf-8'))
    expected_static = {f['name'] for f in original if f['name'].startswith(('vietnam_terrain', 'vietnam_soil'))}
    if {f['file'] for f in result['static_files']} != expected_static:
        result['errors'].append({'error': 'Static tile coverage differs from original completed exports'})
    result['collection_complete'] = not result['errors'] and len(result['rain_months']) == len(jobs)
    result['full_country_static_coverage'] = all(v >= .99 for v in result['static_coverage_1km_center_mask'].values())
    result['temporal_coverage_complete'] = not any(m['missing_hours'] or m['undercovered_hours'] for m in result['rain_months'])
    result['coverage_definition'] = 'Collection complete means all requested files/timestamps and no unexpected gaps. Known provider-missing hours remain nodata and are explicitly reported; it does NOT mean complete temporal coverage. Other rain hours require >=99% center-mask coverage. Soil retains native gaps; static audit is sampled at 1km. Boundary/islands and native-resolution local gaps require independent audit.'
    result['remaining_training_requirements'] = ['verified dated event labels', 'monitored non-event samples',
        'as-issued forecast archive aligned with occurrence windows', 'feature extraction and leakage-safe split',
        'historical input availability policy']
    (ROOT / 'RASTER_QA.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    if result['collection_complete']:
        status_path = ROOT / 'STATUS.json'
        status = json.loads(status_path.read_text(encoding='utf-8'))
        status.update(collection_running=False, raster_collection_complete=True,
                      real_training_ready=False, raster_quality_warnings=result['warnings'])
        status_path.write_text(json.dumps(status, indent=2), encoding='utf-8')
    print('RASTER_QA', len(result['rain_months']), 'months,', len(result['errors']), 'errors', flush=True)
    if not result['collection_complete']:
        raise SystemExit('Collection incomplete or QA errors; inspect RASTER_QA.json.')


if __name__ == '__main__':
    main()
