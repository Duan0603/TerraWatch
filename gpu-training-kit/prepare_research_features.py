"""Join real rasters to audited positive candidates; never invent binary targets.
Calendar anchors are convenience conventions for retrospective exploration only.
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
import rasterio
from rasterio.warp import transform

ROOT = Path(__file__).resolve().parent
OUT = ROOT/'data/processed/research_features'
RASTERS = ROOT/'data/rasters'


def sample(path, frame, bands):
    with rasterio.open(path) as dataset:
        indexes = [dataset.descriptions.index(name)+1 for name in bands]
        x, y = transform('EPSG:4326', dataset.crs, frame.longitude.tolist(), frame.latitude.tolist())
        result = np.full((len(frame), len(bands)), np.nan)
        chosen = [i for i, (xx, yy) in enumerate(zip(x,y)) if dataset.bounds.left <= xx < dataset.bounds.right and dataset.bounds.bottom < yy <= dataset.bounds.top]
        for i, values in zip(chosen, dataset.sample([(x[i],y[i]) for i in chosen], indexes=indexes, masked=True)):
            result[i] = np.ma.filled(values.astype(float), np.nan)
    return result


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    inputs = [ROOT/'data/processed/label_audit/retrospective_candidates.csv', ROOT/'data/forecast_archive/manifest.json']
    frame = pd.read_csv(inputs[0], keep_default_na=False)
    n = len(frame)
    static_cols = ['elevation_m', 'slope_deg', 'clay_pct', 'sand_pct', 'bulk_density_g_cm3']
    static = np.full((n,5),np.nan)
    for path in sorted(RASTERS.glob('vietnam_terrain-*.tif')):
        v = sample(path,frame,static_cols[:2])
        good = np.isfinite(v).all(axis=1)
        static[good,:2] = v[good]
        inputs.append(path)
    soil = RASTERS/'vietnam_soil.tif'
    static[:,2:] = sample(soil,frame,static_cols[2:])
    inputs.append(soil)
    print('STATIC_SAMPLED',n,flush=True)
    rain = np.full((n,168),np.nan,dtype=np.float32)
    for day, group in frame.groupby('occurrence_date_start'):
        times = pd.date_range(pd.Timestamp(day,tz='UTC')-pd.Timedelta(hours=168),periods=168,freq='h')
        for month in sorted(set(t.strftime('%Y%m') for t in times)):
            paths = list(RASTERS.glob(f'vietnam_rain_{month}01_*.tif'))
            if len(paths) != 1:
                raise ValueError(f'Missing or ambiguous rain month {month}')
            path = paths[0]
            with rasterio.open(path) as dataset:
                positions = [i for i,t in enumerate(times) if t.strftime('%Y%m') == month]
                indexes = [dataset.descriptions.index(times[i].strftime('%Y%m%d_%H_mm'))+1 for i in positions]
                data = dataset.read(indexes,masked=True).astype(np.float32).filled(np.nan)
                rr,cc = rasterio.transform.rowcol(dataset.transform,group.longitude.to_numpy(),group.latitude.to_numpy())
                rr,cc = np.array(rr),np.array(cc)
                good = (rr>=0)&(cc>=0)&(rr<dataset.height)&(cc<dataset.width)
                rain[np.ix_(group.index.to_numpy()[good],positions)] = data[:,rr[good],cc[good]].T
            inputs.append(path)
        print('RAIN_SAMPLED',day,len(group),flush=True)
    manifest = json.loads(inputs[1].read_text())
    forecast_path = ROOT/'data/forecast_archive'/manifest['file']
    if hashlib.sha256(forecast_path.read_bytes()).hexdigest() != manifest['sha256']:
        raise ValueError('Forecast SHA256 mismatch')
    inputs.append(forecast_path)
    days = {row['association_day_utc']:row for row in manifest['days']}
    mins,maxs = np.full(n,np.nan),np.full(n,np.nan)
    with rasterio.open(forecast_path) as dataset:
        for (a,b),group in frame.groupby(['occurrence_date_start','occurrence_date_end_inclusive']):
            window = pd.date_range(a,b).strftime('%Y-%m-%d').tolist()
            if not all(day in days for day in window):
                continue
            x,y = transform('EPSG:4326',dataset.crs,group.longitude.tolist(),group.latitude.tolist())
            values = np.array([np.ma.filled(v.astype(float),np.nan) for v in dataset.sample(list(zip(x,y)),indexes=[days[d]['band'] for d in window],masked=True)])
            complete = np.isfinite(values).all(axis=1)
            idx = group.index.to_numpy()[complete]
            mins[idx],maxs[idx] = values[complete].min(axis=1),values[complete].max(axis=1)
    result = frame[['record_id','inventory','longitude','latitude','location_accuracy_text',
        'reported_location_uncertainty_m','spatial_evidence','occurrence_date_start',
        'occurrence_date_end_inclusive','occurrence_timezone','date_evidence','source_link',
        'landslide_category','landslide_setting','source_review_status','reviewed_source_url',
        'reviewed_clock_time_text','source_review_note','original_district','flags']].copy()
    result['static_sampling_policy'] = 'point_sample_only_not_uncertainty_area_summary'
    result['calendar_anchor_utc'] = frame.occurrence_date_start+'T00:00:00Z'
    result['anchor_occurrence_time_verified'] = False
    result['input_historical_availability_verified'] = False
    result['label'] = ''
    result['label_status'] = 'UNVERIFIED_FORECAST_TARGET'
    result = pd.concat([result,pd.DataFrame(static,columns=static_cols),pd.DataFrame(rain,columns=[f'rain_h{i:03}' for i in range(1,169)])],axis=1)
    result['gfs_window_daily_min_mm'] = mins
    result['gfs_window_daily_max_mm'] = maxs
    complete = np.isfinite(static).all(axis=1)&np.isfinite(rain).all(axis=1)&np.isfinite(mins)&np.isfinite(maxs)
    result['features_complete'] = complete
    result['training_ready'] = False
    result.to_csv(OUT/'candidate_features.csv',index=False,encoding='utf-8-sig')
    summary = {'created_utc':datetime.now(timezone.utc).isoformat(),'candidate_rows':n,
        'complete_research_feature_rows':int(complete.sum()),'incomplete_rows':int((~complete).sum()),
        'terrain_missing_rows':int((~np.isfinite(static[:,:2]).all(axis=1)).sum()),
        'soil_missing_rows':int((~np.isfinite(static[:,2:]).all(axis=1)).sum()),
        'rain_missing_rows':int((~np.isfinite(rain).all(axis=1)).sum()),
        'forecast_missing_rows':int((~np.isfinite(mins)).sum()),
        'binary_labels_generated':0,'training_ready':False,
        'anchor_policy':'UTC midnight of source-associated first calendar day ONLY, not verified occurrence or issue time',
        'rain_policy':'168h before calendar anchor; current retrospective IMERG revision; historical availability unknown',
        'forecast_policy':'Min/max of real daily GFS forecasts across inclusive association window; not a single-day target for multi-day labels',
        'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(set(inputs))}}
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k!='source_sha256'},indent=2),flush=True)


if __name__ == '__main__':
    main()
