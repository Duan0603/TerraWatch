"""Join exact forecast intervals as retrospective context, preserving availability holds."""
import json

import numpy as np
import pandas as pd
import rasterio

from prepare_next24h_windows import ROOT, sha
from prepare_grid_rain import aggregate, spatial_weights

RAW = ROOT / 'data/forecast_archive/local_day_gfs'
OUT = ROOT / 'data/processed/next24h_local_day_gfs_context'


def verify_signed_intervals(record):
    start, end = pd.Timestamp(record['target_start_utc']), pd.Timestamp(record['target_end_utc'])
    if end-start != pd.Timedelta(hours=24):
        raise ValueError('Target is not 24 hours')
    coverage = {}
    for term in record['terms']:
        a, b = pd.Timestamp(term['accumulation_start_utc']), pd.Timestamp(term['accumulation_end_utc'])
        if b <= a or any(t.minute or t.second or t.microsecond for t in (a, b)):
            raise ValueError('Invalid accumulation interval')
        for hour in pd.date_range(a, b-pd.Timedelta(hours=1), freq='h'):
            coverage[hour] = coverage.get(hour, 0)+term['coefficient']
    expected = set(pd.date_range(start, end-pd.Timedelta(hours=1), freq='h'))
    if {hour for hour, weight in coverage.items() if weight} != expected:
        raise ValueError('Forecast interval leaves gaps or includes hours outside target')
    if any(coverage[hour] != 1 for hour in expected):
        raise ValueError('Forecast hours double-counted or subtracted')
    return True


def main():
    manifest_path = RAW / 'manifest.json'
    manifest = json.loads(manifest_path.read_text())
    raw_path = RAW / manifest['file']
    assert sha(raw_path) == manifest['sha256']
    candidate_path = ROOT / 'data/processed/next24h_local_day_candidates/candidate_context.csv'
    candidate_summary = json.loads(candidate_path.with_name('summary.json').read_text())
    assert sha(candidate_path) == candidate_summary['output_sha256'][candidate_path.name]
    assert sha(candidate_path.with_name('forecast_interval_audit.csv')) == manifest['cohort_input_sha256']
    frame = pd.read_csv(candidate_path, keep_default_na=False, low_memory=False)
    assert len(frame) == 7486 and not frame.training_ready.any() and frame.label.eq('').all()
    frame['forecast_24h_mm'] = np.nan
    frame['forecast_24h_valid_area_fraction'] = 0.
    frame['forecast_run_initialization_utc'] = ''
    frame['forecast_valid_start_utc'], frame['forecast_valid_end_utc'] = '', ''
    frame['forecast_context_status'] = 'MISSING_EXACT_HOURLY_FORECAST'
    frame['forecast_interval_matched'] = False
    frame['forecast_available_at'] = ''
    frame['input_historical_availability_verified'] = False
    OUT.mkdir(parents=True, exist_ok=True)
    audits, arrays, names = [], [], []
    with rasterio.open(raw_path) as ds:
        profile = ds.profile.copy()
        for record in manifest['days']:
            verify_signed_intervals(record)
            day = record['target_local_date']
            selected = frame[frame.target_local_date == day]
            assert selected.issue_time.map(pd.Timestamp).eq(pd.Timestamp(record['target_start_utc'])).all()
            assert selected.target_end_utc_exclusive.map(pd.Timestamp).eq(pd.Timestamp(record['target_end_utc'])).all()
            data = ds.read([t['band'] for t in record['terms']], masked=True).astype('float64')
            coefficients = np.array([t['coefficient'] for t in record['terms']])
            # Sum must require every raw term, not silently discard masked constituents.
            mask = np.ma.getmaskarray(data).any(axis=0)
            # Suppress arithmetic on masked infinity sentinels; their pixels remain invalid below.
            values = (data.filled(0)*coefficients[:, None, None]).sum(axis=0)
            first_hour = data[1]-data[0]
            invalid = mask | ~np.isfinite(values) | (values < 0) | np.ma.filled(first_hour < 0, True)
            total = np.ma.array(values, mask=invalid)
            arrays.append(total.filled(-9999).astype('float32'))
            names.append('gfs_local_' + day.replace('-', ''))
            for index, row in selected.iterrows():
                bounds = (row.x_min_utm48, row.y_min_utm48, row.x_min_utm48+1000, row.y_min_utm48+1000)
                mean, area = aggregate(total[None, :, :], spatial_weights(ds, bounds))
                frame.at[index, 'forecast_24h_mm'] = mean[0]
                frame.at[index, 'forecast_24h_valid_area_fraction'] = area[0]
                frame.at[index, 'forecast_run_initialization_utc'] = record['run_initialization_utc']
                frame.at[index, 'forecast_valid_start_utc'] = record['target_start_utc']
                frame.at[index, 'forecast_valid_end_utc'] = record['target_end_utc']
                frame.at[index, 'forecast_interval_matched'] = True
                frame.at[index, 'forecast_context_status'] = ('EXACT_WINDOW_AVAILABILITY_UNVERIFIED' if area[0] >= .95
                                                            else 'EXACT_WINDOW_SPATIAL_COVERAGE_BELOW_95PCT')
            audits.append({'target_local_date': day, 'exact_signed_interval_coverage_verified': True,
                'raw_terms': len(record['terms']), 'candidate_rows': len(selected),
                'negative_first_hour_pixels': record['negative_first_hour_pixels'],
                'pixels_invalid_or_missing': int(invalid.sum()), 'valid_total_pixels': int(total.count()),
                'historical_available_at': '', 'historical_availability_verified': False})
            print('JOINED_LOCAL_GFS', day, len(selected), flush=True)
        profile.update(count=len(arrays), dtype='float32', nodata=-9999, compress='deflate')
        with rasterio.open(OUT / 'gfs_local_day_totals.tif', 'w', **profile) as target:
            target.write(np.stack(arrays))
            for band, name in enumerate(names, 1):
                target.set_band_description(band, name)
    complete = frame.forecast_interval_matched & frame.forecast_24h_valid_area_fraction.ge(.95) & frame.forecast_24h_mm.notna()
    frame['forecast_research_context_complete'] = complete
    frame['all_research_context_coverage_complete'] = (complete & frame.rain_all_168h_coverage_at_least_95pct &
                                                      frame.static_coverage_at_least_95pct)
    frame.to_csv(OUT / 'candidate_context_with_gfs.csv', index=False, encoding='utf-8-sig')
    pd.DataFrame(audits).to_csv(OUT / 'forecast_component_qa.csv', index=False)
    pd.DataFrame(manifest['held_days']).to_csv(OUT / 'held_forecast_days.csv', index=False)
    summary = {'candidate_rows': len(frame), 'exact_forecast_days_downloaded': len(manifest['days']),
        'held_target_days': len(manifest['held_days']), 'candidate_rows_with_exact_forecast_interval': int(frame.forecast_interval_matched.sum()),
        'forecast_context_coverage_at_least_95pct_rows': int(complete.sum()),
        'all_research_context_coverage_complete_rows': int(frame.all_research_context_coverage_complete.sum()),
        'candidate_rows_missing_exact_forecast': int((~frame.forecast_interval_matched).sum()),
        'labels_created': 0, 'training_ready_rows': 0,
        'policy': 'Exact temporal forecast context, not an as-issued backtest. Historical available_at and outcome labels remain unverified. No prorating, replacement with observed future rain, or silent negative clipping.',
        'source_sha256': {str(p.relative_to(ROOT).as_posix()): sha(p) for p in
                          (manifest_path, raw_path, candidate_path, candidate_path.with_name('summary.json'))},
        'output_sha256': {p.name: sha(p) for p in OUT.iterdir() if p.name in
            ('candidate_context_with_gfs.csv', 'gfs_local_day_totals.tif', 'forecast_component_qa.csv', 'held_forecast_days.csv')}}
    (OUT / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k not in ('source_sha256', 'output_sha256')}, indent=2), flush=True)


if __name__ == '__main__':
    main()
