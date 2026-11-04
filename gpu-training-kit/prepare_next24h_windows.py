"""Build explicit Vietnam-local-day candidate clocks and retrospective input context."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

from prepare_grid_rain import aggregate, spatial_weights

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'data/processed/next24h_local_day_candidates'
RAIN_COLUMNS = [f'rain_h{i:03}' for i in range(1, 169)]
FIELDS = ['slope_deg', 'elevation_m', 'clay_pct', 'sand_pct', 'bulk_density_g_cm3']


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc_text(timestamp):
    return timestamp.tz_convert('UTC').strftime('%Y-%m-%dT%H:%M:%SZ')


def clocks(day):
    """Proposed day D 00:00 UTC+07; never infer this was an actual issued forecast."""
    local = pd.Timestamp(day + 'T00:00:00+07:00')
    issue = local.tz_convert('UTC')
    hours = pd.date_range(issue-pd.Timedelta(hours=168), periods=168, freq='h')
    return issue, hours


def expand_windows(old):
    links, unique = [], {}
    for row in old.itertuples():
        if row.association_date_end_inclusive < row.association_date_start:
            raise ValueError('Reversed source association interval')
        for day in pd.date_range(row.association_date_start, row.association_date_end_inclusive).strftime('%Y-%m-%d'):
            key = (row.unit_id, day)
            sample = 'next24h_' + hashlib.sha256('|'.join(key).encode()).hexdigest()[:20]
            unique[key] = {'sample_id': sample, 'unit_id': row.unit_id, 'target_local_date': day}
            links.append({'sample_id': sample, 'parent_research_window_id': row.window_id,
                          'parent_association_date_start': row.association_date_start,
                          'parent_association_date_end_inclusive': row.association_date_end_inclusive})
    return pd.DataFrame([unique[k] for k in sorted(unique)]), pd.DataFrame(links)


def main():
    old_root = ROOT / 'data/processed/grid_rain_research'
    old_path = old_root / 'unit_window_research_features.csv'
    static_path = ROOT / 'data/processed/grid_static_features_evidence/fixed_unit_static_features.csv'
    manifest_path = ROOT / 'data/forecast_archive/manifest.json'
    old_summary_path = old_root / 'summary.json'
    old_summary = json.loads(old_summary_path.read_text())
    source_hashes = {}

    def pin(path, expected=None):
        h = sha(path)
        if expected is not None and h != expected:
            raise ValueError('Source hash mismatch: ' + str(path))
        source_hashes[path.relative_to(ROOT).as_posix()] = h

    pin(old_summary_path)
    pin(old_path, old_summary['output_sha256'][old_path.name])
    for path in (static_path, manifest_path):
        pin(path, old_summary['source_sha256'][path.relative_to(ROOT).as_posix()])
    queue = ROOT / 'data/processed/non_event_review/review_queue.csv'
    pin(queue, '7d72827ef01a0e94646fd9f1da74755dcc3502ccf22925af1769f2b9e5e00af1')
    pin(ROOT / 'export_gee.py')
    pin(ROOT / 'prepare_grid_rain.py')
    parent_links = old_root / 'window_source_relations.csv'
    pin(parent_links, old_summary['output_sha256'][parent_links.name])
    old = pd.read_csv(old_path, usecols=['window_id', 'unit_id', 'association_date_start', 'association_date_end_inclusive'])
    plan, relations = expand_windows(old)
    static = pd.read_csv(static_path, keep_default_na=False).set_index('unit_id', verify_integrity=True)
    assert set(plan.unit_id) <= set(static.index)
    bounds = {unit: (float(row.x_min_utm48), float(row.y_min_utm48),
                    float(row.x_min_utm48)+1000, float(row.y_min_utm48)+1000)
              for unit, row in static.iterrows() if unit in set(plan.unit_id)}
    rain, coverage = np.full((len(plan), 168), np.nan), np.zeros((len(plan), 168))
    cache, hour_rows, source_paths = {}, [], set()
    forecasts = json.loads(manifest_path.read_text())
    forecast_days = {m['association_day_utc']: m for m in forecasts['days']}
    assert len(forecast_days) == len(forecasts['days'])
    forecast_audit = []
    for day, group in plan.groupby('target_local_date'):
        issue, hours = clocks(day)
        assert hours[-1] + pd.Timedelta(hours=1) == issue
        plan.loc[group.index, 'issue_time'] = utc_text(issue)
        plan.loc[group.index, 'history_start_utc'] = utc_text(hours[0])
        plan.loc[group.index, 'history_end_utc_exclusive'] = utc_text(issue)
        plan.loc[group.index, 'target_start_utc'] = utc_text(issue)
        plan.loc[group.index, 'target_end_utc_exclusive'] = utc_text(issue+pd.Timedelta(hours=24))
        for month in sorted(set(t.strftime('%Y%m') for t in hours)):
            paths = list((ROOT / 'data/rasters').glob(f'vietnam_rain_{month}01_*.tif'))
            if len(paths) != 1:
                raise ValueError('Missing or ambiguous rain month: ' + month)
            path = paths[0]
            source_paths.add(path)
            positions = [i for i, t in enumerate(hours) if t.strftime('%Y%m') == month]
            with rasterio.open(path) as ds:
                descriptions = {name: band for band, name in enumerate(ds.descriptions, 1)}
                if len(descriptions) != ds.count:
                    raise ValueError('Duplicate rain band descriptions')
                bands = [descriptions[hours[i].strftime('%Y%m%d_%H_mm')] for i in positions]
                data = ds.read(bands, masked=True)
                if (data.compressed() < 0).any():
                    raise ValueError('Unmasked negative rainfall')
                for index, row in group.iterrows():
                    key = (str(ds.crs), tuple(ds.transform), ds.width, ds.height, row.unit_id)
                    if key not in cache:
                        cache[key] = spatial_weights(ds, bounds[row.unit_id])
                    values, areas = aggregate(data, cache[key])
                    rain[index, positions], coverage[index, positions] = values, areas
                for position, band in zip(positions, bands):
                    hour_rows.append({'target_local_date': day, 'feature_name': RAIN_COLUMNS[position],
                        'interval_start_utc': utc_text(hours[position]),
                        'interval_end_utc_exclusive': utc_text(hours[position]+pd.Timedelta(hours=1)),
                        'source_raster': path.relative_to(ROOT).as_posix(), 'source_band': band,
                        'source_band_description': ds.descriptions[band-1],
                        'historical_available_at': '', 'historical_availability_verified': False})
        archived = forecast_days.get(day)
        match, overlap = False, 0.
        if archived:
            start, end = pd.Timestamp(archived['valid_start_utc']), pd.Timestamp(archived['valid_end_utc'])
            match = start == issue and end == issue+pd.Timedelta(hours=24)
            overlap = max(0., (min(end, issue+pd.Timedelta(hours=24))-max(start, issue)).total_seconds()/3600)
        forecast_audit.append({'target_local_date': day, 'target_start_utc': utc_text(issue),
            'target_end_utc_exclusive': utc_text(issue+pd.Timedelta(hours=24)),
            'same_date_utc_daily_total_in_archive': bool(archived),
            'archived_valid_start_utc': archived['valid_start_utc'] if archived else '',
            'archived_valid_end_utc': archived['valid_end_utc'] if archived else '',
            'exact_target_interval_match': bool(match), 'overlap_hours': overlap,
            'decision': 'REQUIRES_AVAILABILITY_REVIEW' if match else
                ('HOLD_WRONG_24H_INTERVAL' if archived else 'MISSING_ARCHIVED_DAY'),
            'forecast_value_copied': False})
        print('LOCAL_DAY_RAIN', day, len(group), flush=True)
    for path in sorted(source_paths):
        pin(path, old_summary['source_sha256'].get(path.relative_to(ROOT).as_posix()))
    result = plan.merge(static.reset_index(), on='unit_id', how='left', validate='many_to_one', sort=False)
    assert result.sample_id.tolist() == plan.sample_id.tolist()
    for field in FIELDS:
        result[field] = pd.to_numeric(result[field+'_mean'], errors='coerce')
    result['grid_version'] = old_summary['grid_version']
    result['clock_policy'] = 'PROPOSED_00H_VIETNAM_UTC_PLUS_07_NOT_A_VERIFIED_HISTORIC_ISSUANCE'
    result['label'], result['binary_label'], result['split'] = '', '', ''
    result['outcome'], result['storm_id'], result['spatial_block'] = 'UNKNOWN', '', ''
    result['available_at'], result['forecast_available_at'] = '', ''
    result['forecast_24h_mm'] = np.nan
    result['source_unit_assignment_verified'] = False
    result['source_association_dates_verified_local'] = False
    result['target_label_verified'] = False
    result['input_historical_availability_verified'] = False
    result['training_ready'] = False
    result['rain_all_168h_coverage_at_least_95pct'] = (coverage >= .95).all(axis=1) & np.isfinite(rain).all(axis=1)
    result = pd.concat([result, pd.DataFrame(rain, columns=RAIN_COLUMNS),
        pd.DataFrame(coverage, columns=[n+'_valid_area_fraction' for n in RAIN_COLUMNS])], axis=1)
    OUT.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUT / 'candidate_context.csv', index=False, encoding='utf-8-sig')
    relations.to_csv(OUT / 'parent_window_relations.csv', index=False)
    pd.DataFrame(hour_rows).sort_values(['target_local_date', 'interval_start_utc']).to_csv(OUT / 'hour_interval_sources.csv', index=False)
    pd.DataFrame(forecast_audit).to_csv(OUT / 'forecast_interval_audit.csv', index=False)
    summary = {'parent_research_windows': len(old), 'candidate_unit_local_days': len(plan),
        'unique_units': int(plan.unit_id.nunique()), 'unique_local_days': int(plan.target_local_date.nunique()),
        'parent_window_relations': len(relations),
        'rain_168h_coverage_at_least_95pct_rows': int(result.rain_all_168h_coverage_at_least_95pct.sum()),
        'rain_and_static_coverage_complete_rows': int((result.rain_all_168h_coverage_at_least_95pct & result.static_coverage_at_least_95pct).sum()),
        'forecast_exact_interval_matches': sum(r['exact_target_interval_match'] for r in forecast_audit),
        'forecast_days_wrong_interval': sum(r['decision'] == 'HOLD_WRONG_24H_INTERVAL' for r in forecast_audit),
        'forecast_days_missing': sum(r['decision'] == 'MISSING_ARCHIVED_DAY' for r in forecast_audit),
        'labels_created': 0, 'training_ready_rows': 0,
        'clock_policy': 'Candidate target [local D 00:00, local D+1 00:00), history [issue-168h, issue). Proposed clock, source occurrence dates remain unverified.',
        'spatial_policy': 'Area-weighted whole fixed 1 km cells from native ~0.1 degree rain; no downscaling or source point assignment accuracy inferred.',
        'availability_policy': 'Retrospective IMERG; observation intervals explicit but historical available_at unknown. No future observed rain used as forecast.',
        'cohort_policy': 'Expand source-associated date ranges as UNKNOWN candidate days, never one positive per day or point. Not a complete national daily surveillance cohort.',
        'source_sha256': source_hashes,
        'output_sha256': {p.name: sha(p) for p in OUT.iterdir() if p.suffix == '.csv'}}
    (OUT / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k not in ('source_sha256', 'output_sha256')}, indent=2), flush=True)


if __name__ == '__main__':
    main()
