"""Independently recompute downloaded forecast totals and sampled cell aggregates."""
import json

import numpy as np
import pandas as pd
import rasterio

from join_local_day_gfs import RAW, OUT, verify_signed_intervals
from prepare_next24h_windows import ROOT, RAIN_COLUMNS, sha
from prepare_grid_rain import spatial_weights


def main():
    summary = json.loads((OUT / 'summary.json').read_text())
    for name, expected in summary['source_sha256'].items():
        assert sha(ROOT / name) == expected, name
    for name, expected in summary['output_sha256'].items():
        assert sha(OUT / name) == expected, name
    manifest = json.loads((RAW / 'manifest.json').read_text())
    frame = pd.read_csv(OUT / 'candidate_context_with_gfs.csv', keep_default_na=False, low_memory=False)
    base = pd.read_csv(ROOT / 'data/processed/next24h_local_day_candidates/candidate_context.csv', keep_default_na=False, low_memory=False)
    assert frame.sample_id.tolist() == base.sample_id.tolist()
    assert frame.unit_id.tolist() == base.unit_id.tolist()
    assert np.allclose(frame[RAIN_COLUMNS].to_numpy(float), base[RAIN_COLUMNS].to_numpy(float), atol=1e-10, rtol=1e-12)
    assert frame.label.eq('').all() and frame.binary_label.eq('').all() and frame.outcome.eq('UNKNOWN').all()
    assert frame.forecast_available_at.eq('').all() and frame.available_at.eq('').all()
    assert not frame.training_ready.any() and not frame.input_historical_availability_verified.any()
    expected_days = {r['target_local_date'] for r in manifest['days']}
    assert frame.loc[~frame.target_local_date.isin(expected_days), 'forecast_24h_mm'].eq('').all()
    sample_checks, pixel_count = [], 0
    with rasterio.open(RAW / manifest['file']) as ds, rasterio.open(OUT / 'gfs_local_day_totals.tif') as derived:
        assert ds.crs == derived.crs and ds.transform == derived.transform and ds.shape == derived.shape
        for band, record in enumerate(manifest['days'], 1):
            verify_signed_intervals(record)
            run, issue = pd.Timestamp(record['run_initialization_utc']), pd.Timestamp(record['target_start_utc'])
            assert issue-run == pd.Timedelta(hours=11)
            assert not record['historical_availability_verified'] and record['historical_available_at'] is None
            bands = [t['band'] for t in record['terms']]
            for term in record['terms']:
                m = term['source_metadata']
                assert m['creation_time'] == int(run.timestamp()*1000)
                assert m['forecast_time'] == int((run+pd.Timedelta(hours=term['forecast_hours'])).timestamp()*1000)
            data = ds.read(bands, masked=True).astype('float64')
            expected = data[1]-data[0]+data[2]+data[3]+data[4]+data[5]
            invalid = np.ma.getmaskarray(expected) | np.ma.filled((data[1]-data[0]) < 0, True) | np.ma.filled(expected < 0, True)
            actual = derived.read(band, masked=True)
            assert np.array_equal(np.ma.getmaskarray(actual), invalid)
            assert np.allclose(actual.data[~invalid], expected.data[~invalid], atol=1e-6, rtol=1e-7)
            pixel_count += int((~invalid).sum())
            selected = frame[frame.target_local_date == record['target_local_date']]
            for _, row in selected.iloc[[0, len(selected)-1]].drop_duplicates('sample_id').iterrows():
                bounds = (row.x_min_utm48, row.y_min_utm48, row.x_min_utm48+1000, row.y_min_utm48+1000)
                weights = spatial_weights(ds, bounds)
                samples = ds.sample([ds.xy(r, c) for r, c, w in weights], indexes=bands, masked=True)
                numerator, area = 0., 0.
                for source, (r, c, weight) in zip(samples, weights):
                    if np.ma.getmaskarray(source).any() or not np.isfinite(source).all():
                        continue
                    # Independent scalar calculation over the six native forecast fields.
                    a, b, c, d, e, f = map(float, source)
                    total = b-a+c+d+e+f
                    if b-a < 0 or total < 0:
                        continue
                    numerator += total*weight
                    area += weight
                mean = numerator/area if area else np.nan
                actual_mean = float(row.forecast_24h_mm) if row.forecast_24h_mm != '' else np.nan
                assert np.isclose(mean, actual_mean, rtol=1e-7, atol=1e-7, equal_nan=True)
                assert np.isclose(min(1., area), row.forecast_24h_valid_area_fraction, atol=1e-7)
                sample_checks.append({'sample_id': row.sample_id, 'target_local_date': record['target_local_date'],
                    'native_scalar_mean_mm': mean, 'joined_mean_mm': actual_mean,
                    'valid_area_fraction': min(1., area)})
    old_summary = json.loads((ROOT / 'data/processed/grid_rain_research/summary.json').read_text())
    for name, expected in old_summary['output_sha256'].items():
        assert sha(ROOT / 'data/processed/grid_rain_research' / name) == expected
    assert sha(ROOT / 'data/processed/non_event_review/review_queue.csv') == '7d72827ef01a0e94646fd9f1da74755dcc3502ccf22925af1769f2b9e5e00af1'
    pd.DataFrame(sample_checks).to_csv(OUT / 'native_forecast_checks.csv', index=False)
    qa = {'candidate_rows': len(frame), 'exact_forecast_days': len(expected_days),
        'all_24_target_hours_covered_once': True, 'native_forecast_pixel_totals_checked': pixel_count,
        'independent_native_cell_checks': len(sample_checks), 'source_rain_values_preserved': True,
        'unknown_labels_and_availability_holds_preserved': True, 'old_tables_and_unknown_queue_preserved': True,
        'all_manifest_source_and_output_hashes_verified': True,
        'native_checks_sha256': sha(OUT / 'native_forecast_checks.csv'),
        'producer_sha256': sha(ROOT / 'join_local_day_gfs.py'), 'verifier_sha256': sha(ROOT / 'verify_local_day_gfs.py')}
    (ROOT / 'LOCAL_DAY_GFS_QA.json').write_text(json.dumps(qa, indent=2), encoding='utf-8')
    print(json.dumps(qa, indent=2), flush=True)


if __name__ == '__main__':
    main()
