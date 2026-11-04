"""Verify candidate clocks, old/new overlap, native pixel values, and preservation."""
import json

import numpy as np
import pandas as pd
import rasterio

from prepare_next24h_windows import OUT, ROOT, RAIN_COLUMNS, sha
from prepare_grid_rain import spatial_weights


def main():
    summary = json.loads((OUT / 'summary.json').read_text())
    for name, expected in summary['source_sha256'].items():
        assert sha(ROOT / name) == expected, name
    for name, expected in summary['output_sha256'].items():
        assert sha(OUT / name) == expected, name
    new = pd.read_csv(OUT / 'candidate_context.csv', keep_default_na=False, low_memory=False)
    assert len(new) == 7486 and not new.duplicated(['unit_id', 'issue_time']).any()
    assert not new.sample_id.duplicated().any()
    assert new.label.eq('').all() and new.binary_label.eq('').all()
    assert new.outcome.eq('UNKNOWN').all() and not new.training_ready.any()
    assert new.available_at.eq('').all() and new.forecast_available_at.eq('').all()
    assert new.forecast_24h_mm.eq('').all()
    issues = pd.to_datetime(new.issue_time, utc=True)
    assert (issues.dt.hour == 17).all()
    assert (issues.dt.tz_convert('Asia/Ho_Chi_Minh').dt.strftime('%Y-%m-%d') == new.target_local_date).all()
    assert (pd.to_datetime(new.history_start_utc, utc=True) == issues-pd.Timedelta(hours=168)).all()
    assert (pd.to_datetime(new.history_end_utc_exclusive, utc=True) == issues).all()
    assert (pd.to_datetime(new.target_start_utc, utc=True) == issues).all()
    assert (pd.to_datetime(new.target_end_utc_exclusive, utc=True) == issues+pd.Timedelta(hours=24)).all()
    old = pd.read_csv(ROOT / 'data/processed/grid_rain_research/unit_window_research_features.csv')
    lookup = new.set_index(['unit_id', 'target_local_date'], verify_integrity=True)
    shared_checks = 0
    for row in old.itertuples():
        candidate = lookup.loc[(row.unit_id, row.association_date_start)]
        # Local-day context starts seven hours earlier than the old UTC-midnight context.
        assert np.allclose([getattr(row, n) for n in RAIN_COLUMNS[:161]],
                           candidate[RAIN_COLUMNS[7:]].to_numpy(dtype=float), atol=1e-7, rtol=1e-7, equal_nan=True)
        shared_checks += 161
    hours = pd.read_csv(OUT / 'hour_interval_sources.csv', keep_default_na=False)
    native_checks = []
    for day, group in new.groupby('target_local_date'):
        intervals = hours[hours.target_local_date == day].set_index('feature_name', verify_integrity=True)
        assert len(intervals) == 168
        starts = pd.to_datetime(intervals.loc[RAIN_COLUMNS, 'interval_start_utc'], utc=True)
        ends = pd.to_datetime(intervals.loc[RAIN_COLUMNS, 'interval_end_utc_exclusive'], utc=True)
        issue = pd.Timestamp(group.issue_time.iloc[0])
        assert (ends-starts == pd.Timedelta(hours=1)).all()
        assert (ends <= issue).all() and starts.iloc[0] == issue-pd.Timedelta(hours=168)
        assert ends.iloc[-1] == issue and (starts.diff().iloc[1:] == pd.Timedelta(hours=1)).all()
        selected = group.iloc[[0, len(group)-1]].drop_duplicates('sample_id')
        for _, row in selected.iterrows():
            bounds = (row.x_min_utm48, row.y_min_utm48, row.x_min_utm48+1000, row.y_min_utm48+1000)
            for index in (0, 83, 167):
                feature = RAIN_COLUMNS[index]
                meta = intervals.loc[feature]
                with rasterio.open(ROOT / meta.source_raster) as ds:
                    band = int(meta.source_band)
                    assert ds.descriptions[band-1] == pd.Timestamp(meta.interval_start_utc).strftime('%Y%m%d_%H_mm')
                    weights = spatial_weights(ds, bounds)
                    # Independent data access and reduction: sample native pixel centres one band at a time.
                    samples = list(ds.sample([ds.xy(r, c) for r, c, w in weights], indexes=[band], masked=True))
                    numerator, valid_area = 0., 0.
                    for sample, (r, c, weight) in zip(samples, weights):
                        if not np.ma.is_masked(sample[0]) and np.isfinite(sample[0]):
                            numerator += float(sample[0])*weight
                            valid_area += weight
                    expected = numerator/valid_area if valid_area else np.nan
                    actual = float(row[feature]) if row[feature] != '' else np.nan
                    assert np.isclose(actual, expected, atol=1e-7, rtol=1e-7, equal_nan=True)
                    assert np.isclose(float(row[feature+'_valid_area_fraction']), min(1., valid_area), atol=1e-7)
                    native_checks.append({'sample_id': row.sample_id, 'feature': feature,
                        'source_raster': meta.source_raster, 'source_band': band,
                        'native_sample_mean_mm': expected, 'candidate_mean_mm': actual})
    relations = pd.read_csv(OUT / 'parent_window_relations.csv')
    assert set(relations.sample_id) == set(new.sample_id)
    assert set(relations.parent_research_window_id) == set(old.window_id)
    original_ranges = old.set_index('window_id')
    for relation in relations.itertuples():
        parent = original_ranges.loc[relation.parent_research_window_id]
        assert relation.parent_association_date_start == parent.association_date_start
        assert relation.parent_association_date_end_inclusive == parent.association_date_end_inclusive
    pd.DataFrame(native_checks).to_csv(OUT / 'native_pixel_checks.csv', index=False)
    report = {'candidate_rows_checked': len(new), 'clock_dates_checked': new.target_local_date.nunique(),
        'hour_intervals_checked': len(hours), 'shared_old_new_hour_values_checked': shared_checks,
        'independent_native_pixel_checks': len(native_checks), 'all_old_windows_linked': True,
        'all_candidates_unknown_and_not_training_ready': True,
        'all_forecast_values_held_instead_of_shifted_or_zero_filled': True,
        'source_and_output_hashes_verified': True,
        'native_checks_sha256': sha(OUT / 'native_pixel_checks.csv'),
        'builder_sha256': sha(ROOT / 'prepare_next24h_windows.py'),
        'verifier_sha256': sha(ROOT / 'verify_next24h_windows.py')}
    (ROOT / 'NEXT24H_LOCAL_DAY_QA.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2), flush=True)


if __name__ == '__main__':
    main()
