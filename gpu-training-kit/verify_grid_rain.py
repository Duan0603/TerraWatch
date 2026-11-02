"""Verify retrospective unit-window joins without certifying training labels."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

from prepare_grid_rain import ROOT, OUT, spatial_weights, aggregate, calendar_hours


def check_reconstruction(actual, actual_area, mean, area):
    if area==0:
        assert actual=='' and actual_area==0 and np.isnan(mean)
    else:
        assert np.isclose(mean,float(actual),rtol=1e-4,atol=1e-3)
        assert abs(area-actual_area)<=1e-4


def main():
    summary = json.loads((OUT/'summary.json').read_text(encoding='utf-8'))
    for name,digest in summary['source_sha256'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name
    for name,digest in summary['output_sha256'].items():
        assert hashlib.sha256((OUT/name).read_bytes()).hexdigest()==digest,name
    frame = pd.read_csv(OUT/'unit_window_research_features.csv',keep_default_na=False,low_memory=False)
    links = pd.read_csv(OUT/'window_source_relations.csv',keep_default_na=False)
    assert frame.window_id.is_unique and set(links.window_id)==set(frame.window_id)
    assert (frame.outcome=='UNKNOWN').all() and (frame.binary_label=='').all() and (frame.split=='').all()
    for col in ['training_ready','anchor_is_verified_occurrence_or_issue_time',
                'input_historical_availability_verified','source_unit_assignment_verified']:
        assert not frame[col].any()
    assert (frame.calendar_anchor_utc==frame.association_date_start+'T00:00:00Z').all()
    raincols = [f'rain_h{i:03}' for i in range(1,169)]
    areacols = [c+'_valid_area_fraction' for c in raincols]
    rain = frame[raincols].replace('',np.nan).astype(float).to_numpy()
    areas = frame[areacols].astype(float).to_numpy()
    assert np.isfinite(areas).all() and ((areas>=0)&(areas<=1)).all()
    assert np.array_equal(np.isfinite(rain),areas>0)
    assert (rain[np.isfinite(rain)]>=0).all()
    complete = (areas>=.95).all(axis=1)&np.isfinite(rain).all(axis=1)
    assert np.array_equal(complete,frame.rain_all_168h_coverage_at_least_95pct.to_numpy())
    assert len(frame)==summary['unit_windows']
    assert len(links)==summary['source_relations']
    points = pd.read_csv(ROOT/'data/processed/assessment_grid/point_coordinate_cell_relations.csv',keep_default_na=False)
    assert set(links.loc[links.source_kind=='point_coordinate_only','source_record_id'])==set(points.record_id)
    daily = pd.read_csv(OUT/'gfs_daily_research.csv',keep_default_na=False)
    assert not daily.duplicated(['unit_id','association_day_utc']).any()
    assert (daily.historical_available_at=='').all() and not daily.input_historical_availability_verified.any()
    forecast = daily.set_index(['unit_id','association_day_utc'])
    for row in frame.itertuples():
        key = (row.unit_id,row.association_date_start)
        if key in forecast.index:
            expected = forecast.loc[key]
            if expected.mean_mm=='':
                assert row.gfs_first_association_day_mean_mm==''
            else:
                assert np.isclose(float(row.gfs_first_association_day_mean_mm),float(expected.mean_mm),rtol=1e-12,atol=1e-12)
            assert row.gfs_first_association_day_valid_area_fraction==expected.valid_area_fraction
        else:
            assert row.gfs_first_association_day_mean_mm=='' and row.gfs_first_association_day_valid_area_fraction==0
    # Increase geographic edge density and verify all used units, not only example cells.
    units = frame.drop_duplicates('unit_id')
    rain_path = next(ROOT/name for name in summary['source_sha256'] if '/rasters/vietnam_rain_' in name)
    sources = [rain_path,ROOT/'data/forecast_archive/gfs_association_days.tif']
    max_error = 0.
    for path in sources:
        with rasterio.open(path) as ds:
            for row in units.itertuples():
                bounds = (row.x_min_utm48,row.y_min_utm48,row.x_min_utm48+1000,row.y_min_utm48+1000)
                a = {(r,c):w for r,c,w in spatial_weights(ds,bounds,32)}
                b = {(r,c):w for r,c,w in spatial_weights(ds,bounds,64)}
                error = sum(abs(a.get(key,0)-b.get(key,0)) for key in a.keys()|b.keys())
                max_error = max(max_error,error)
    assert max_error<=1e-4, max_error
    # Independently reconstruct earliest hour for sampled rows with denser native edges.
    for _,row in frame.sample(n=20,random_state=42).iterrows():
        hour = calendar_hours(row.association_date_start)[0]
        path = next((ROOT/'data/rasters').glob('vietnam_rain_'+hour.strftime('%Y%m')+'01_*.tif'))
        with rasterio.open(path) as ds:
            data = ds.read([ds.descriptions.index(hour.strftime('%Y%m%d_%H_mm'))+1],masked=True)
            bounds = (row.x_min_utm48,row.y_min_utm48,row.x_min_utm48+1000,row.y_min_utm48+1000)
            mean,area = aggregate(data,spatial_weights(ds,bounds,64))
            check_reconstruction(row.rain_h001,row.rain_h001_valid_area_fraction,mean[0],area[0])
    qa = {'unit_windows':len(frame),'all_source_and_output_hashes_verified':True,
          'labels_blank_outcomes_unknown':True,'all_hourly_coverage_values_valid':True,
          'all_point_source_ids_preserved':True,'first_day_forecast_join_verified':True,
          'geographic_edge_density_crosschecked_unique_units':len(units),
          'max_native_weight_l1_difference_32_vs_64_segments':max_error,
          'density_tolerance_fraction_of_unit_area':1e-4,
          'earliest_hour_source_band_crosschecked_rows':20,
          'verifier_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (ROOT/'GRID_RAIN_QA.json').write_text(json.dumps(qa,indent=2),encoding='utf-8')
    print(json.dumps(qa,indent=2),flush=True)


if __name__ == '__main__':
    main()
