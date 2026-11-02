"""Retrospective fixed-unit rain covariates on explicit calendar conventions."""
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.warp import transform
from shapely.geometry import Polygon, box

ROOT = Path(__file__).resolve().parent
OUT = ROOT/'data/processed/grid_rain_research'


def projected_rectangle(bounds, source, target, segments=32):
    left,bottom,right,top = bounds
    corners = [(left,bottom),(right,bottom),(right,top),(left,top),(left,bottom)]
    points = [((1-t)*a[0]+t*b[0],(1-t)*a[1]+t*b[1])
              for a,b in zip(corners,corners[1:]) for t in np.arange(segments)/segments]
    x,y = transform(source,target,[p[0] for p in points],[p[1] for p in points])
    return Polygon(zip(x,y))


def spatial_weights(dataset, bounds, segments=32):
    """Metric-area pixel intersections; geographic edges approximated by segments."""
    t = dataset.transform
    if t.b or t.d or t.a <= 0 or t.e >= 0:
        raise ValueError('Expected north-up source raster')
    unit = box(*bounds)
    native = projected_rectangle(bounds,'EPSG:32648',dataset.crs,segments)
    left,bottom,right,top = native.bounds
    c0,c1 = max(0,math.floor((left-t.c)/t.a)), min(dataset.width,math.ceil((right-t.c)/t.a))
    r0,r1 = max(0,math.floor((top-t.f)/t.e)), min(dataset.height,math.ceil((bottom-t.f)/t.e))
    weights = []
    for r in range(r0,r1):
        for c in range(c0,c1):
            x,y = t.c+c*t.a,t.f+r*t.e
            pixel = projected_rectangle((x,y+t.e,x+t.a,y),dataset.crs,'EPSG:32648',segments)
            fraction = unit.intersection(pixel).area/unit.area
            if fraction > 1e-12:
                weights.append((r,c,fraction))
    if sum(w for _,_,w in weights) > 1+1e-7:
        raise ValueError('Pixel weights exceed whole unit')
    return weights


def aggregate(data, weights):
    """Mean over valid area plus full-unit coverage, for every input band."""
    total = np.zeros(data.shape[0],dtype=np.float64)
    area = total.copy()
    for r,c,w in weights:
        v = data[:,r,c]
        valid = (~np.ma.getmaskarray(v)) & np.isfinite(v.data)
        area[valid] += w
        total[valid] += v.data[valid].astype(float)*w
    return np.divide(total,area,out=np.full_like(total,np.nan),where=area>0), np.minimum(1.,area)


def calendar_hours(day):
    return pd.date_range(pd.Timestamp(day,tz='UTC')-pd.Timedelta(hours=168),periods=168,freq='h')


def make_windows(points, reviews, queue):
    rows, links = {}, []
    def add(unit,a,b,kind,source_id):
        if pd.Timestamp(b) < pd.Timestamp(a):
            raise ValueError('Reversed source date window')
        key = (unit,a,b)
        identifier = 'window_'+hashlib.sha256('|'.join(key).encode()).hexdigest()[:20]
        rows[key] = {'window_id':identifier,'unit_id':unit,'association_date_start':a,
                     'association_date_end_inclusive':b}
        links.append({'window_id':identifier,'source_kind':kind,'source_record_id':source_id})
    for row in points.itertuples():
        add(row.unit_id,row.occurrence_date_start,row.occurrence_date_end_inclusive,'point_coordinate_only',row.record_id)
    review_ids = set(reviews.review_id)
    if not review_ids <= set(queue.review_id):
        raise ValueError('Missing original review row')
    for row in queue.itertuples():
        if row.review_id in review_ids:
            add(row.unit_id,row.associated_date_start,row.associated_date_end_inclusive,'unknown_review_cell',row.review_id)
    return pd.DataFrame([rows[k] for k in sorted(rows)]), pd.DataFrame(links)


def main():
    base = ROOT/'data/processed'
    paths = [base/'assessment_grid/point_coordinate_cell_relations.csv',
             base/'assessment_grid/existing_review_cell_links.csv',base/'non_event_review/review_queue.csv',
             base/'grid_static_features_evidence/fixed_unit_static_features.csv',
             ROOT/'data/forecast_archive/manifest.json',base/'assessment_grid/polygon_cell_relations.csv']
    points,reviews,queue,static = [pd.read_csv(p,keep_default_na=False) for p in paths[:4]]
    if points.grid_version.nunique()!=1 or set(points.grid_version)!=set(static.grid_version) or set(reviews.grid_version)!=set(static.grid_version):
        raise ValueError('Grid version mismatch')
    windows,links = make_windows(points,reviews,queue)
    static = static.set_index('unit_id',verify_integrity=True)
    if not set(windows.unit_id) <= set(static.index):
        raise ValueError('Missing fixed-unit static data')
    selected_units = set(windows.unit_id)
    bounds = {unit:(float(row.x_min_utm48),float(row.y_min_utm48),
                   float(row.x_min_utm48)+1000,float(row.y_min_utm48)+1000)
              for unit,row in static.iterrows() if unit in selected_units}
    cache = {}
    def weights(ds,unit):
        key = (str(ds.crs),tuple(ds.transform),ds.width,ds.height,unit)
        if key not in cache:
            cache[key] = spatial_weights(ds,bounds[unit])
        return cache[key]
    rain = np.full((len(windows),168),np.nan)
    coverage = np.zeros_like(rain)
    rain_paths = set()
    for day,group in windows.groupby('association_date_start'):
        hours = calendar_hours(day)
        for month in sorted(set(t.strftime('%Y%m') for t in hours)):
            matches = list((ROOT/'data/rasters').glob(f'vietnam_rain_{month}01_*.tif'))
            if len(matches)!=1:
                raise ValueError('Missing or ambiguous source rain month '+month)
            path = matches[0];rain_paths.add(path)
            positions = [i for i,t in enumerate(hours) if t.strftime('%Y%m')==month]
            with rasterio.open(path) as ds:
                indexes = [ds.descriptions.index(hours[i].strftime('%Y%m%d_%H_mm'))+1 for i in positions]
                data = ds.read(indexes,masked=True)
                for index,row in group.iterrows():
                    values,areas = aggregate(data,weights(ds,row.unit_id))
                    rain[index,positions],coverage[index,positions] = values,areas
        print('UNIT_RAIN',day,len(group),flush=True)
    manifest = json.loads(paths[4].read_text(encoding='utf-8'))
    forecast_path = paths[4].parent/manifest['file']
    if hashlib.sha256(forecast_path.read_bytes()).hexdigest()!=manifest['sha256']:
        raise ValueError('GFS hash mismatch')
    days = {d['association_day_utc']:d for d in manifest['days']}
    if len(days)!=len(manifest['days']):
        raise ValueError('Duplicate GFS date')
    daily,first = [], {}
    with rasterio.open(forecast_path) as ds:
        for day,meta in days.items():
            anchor = pd.Timestamp(day,tz='UTC')
            run = pd.Timestamp(meta['run_initialization_utc'])
            if run!=anchor-pd.Timedelta(hours=12) or meta['lead_hours']!=[18,24,30,36]:
                raise ValueError('Unexpected GFS run/lead policy')
            if pd.Timestamp(meta['valid_start_utc'])!=anchor or pd.Timestamp(meta['valid_end_utc'])!=anchor+pd.Timedelta(days=1):
                raise ValueError('GFS valid interval mismatch')
            data = ds.read([meta['band']],masked=True)
            units = sorted(set(windows.loc[(windows.association_date_start<=day)&(windows.association_date_end_inclusive>=day),'unit_id']))
            for unit in units:
                value,area = aggregate(data,weights(ds,unit))
                first[unit,day] = (value[0],area[0])
                daily.append({'grid_version':points.grid_version.iloc[0],'unit_id':unit,'association_day_utc':day,'mean_mm':value[0],
                    'valid_area_fraction':area[0],'run_initialization_utc':meta['run_initialization_utc'],
                    'valid_start_utc':meta['valid_start_utc'],'valid_end_utc':meta['valid_end_utc'],
                    'historical_available_at':'','input_historical_availability_verified':False})
    result = windows.merge(static.reset_index(),on='unit_id',how='left',validate='many_to_one',sort=False)
    if result.window_id.tolist()!=windows.window_id.tolist():
        raise ValueError('Row ordering changed during static merge')
    result['outcome'],result['binary_label'],result['split'],result['training_ready'] = 'UNKNOWN','','',False
    result['calendar_anchor_utc'] = windows.association_date_start+'T00:00:00Z'
    result['anchor_is_verified_occurrence_or_issue_time'] = False
    result['input_historical_availability_verified'] = False
    result['source_unit_assignment_verified'] = False
    result['rain_all_168h_coverage_at_least_95pct'] = (coverage>=.95).all(axis=1)&np.isfinite(rain).all(axis=1)
    forecast = [first.get((r.unit_id,r.association_date_start),(np.nan,0.)) for r in windows.itertuples()]
    result['gfs_first_association_day_mean_mm'] = [v for v,a in forecast]
    result['gfs_first_association_day_valid_area_fraction'] = [a for v,a in forecast]
    result['research_feature_coverage_complete'] = (result.static_coverage_at_least_95pct &
        result.rain_all_168h_coverage_at_least_95pct &
        (result.gfs_first_association_day_valid_area_fraction>=.95) &
        np.isfinite(result.gfs_first_association_day_mean_mm))
    result = pd.concat([result,pd.DataFrame(rain,columns=[f'rain_h{i:03}' for i in range(1,169)]),
        pd.DataFrame(coverage,columns=[f'rain_h{i:03}_valid_area_fraction' for i in range(1,169)])],axis=1)
    OUT.mkdir(parents=True,exist_ok=True)
    result.to_csv(OUT/'unit_window_research_features.csv',index=False,encoding='utf-8-sig')
    links.to_csv(OUT/'window_source_relations.csv',index=False,encoding='utf-8-sig')
    pd.DataFrame(daily).to_csv(OUT/'gfs_daily_research.csv',index=False,encoding='utf-8-sig')
    missing = result.loc[result.gfs_first_association_day_valid_area_fraction<.95,
        ['window_id','unit_id','association_date_start','gfs_first_association_day_valid_area_fraction']].copy()
    missing['reason'] = ['DAY_NOT_IN_LOCAL_GFS_ARCHIVE' if d not in days else 'SOURCE_SPATIAL_COVERAGE_BELOW_95PCT'
                         for d in missing.association_date_start]
    missing.to_csv(OUT/'missing_first_day_gfs.csv',index=False,encoding='utf-8-sig')
    polygons = pd.read_csv(paths[5],keep_default_na=False)
    held = polygons[['polygon_id','inventory_event','associated_year_only']].drop_duplicates()
    held['hold_reason'] = 'YEAR_ONLY_NO_VERIFIED_DAILY_TARGET'
    held.to_csv(OUT/'polygon_year_only_held.csv',index=False,encoding='utf-8-sig')
    inputs = [*paths,*sorted(rain_paths),forecast_path,Path(__file__).resolve()]
    summary = {'grid_version':points.grid_version.iloc[0],'unit_windows':len(windows),'unique_units':windows.unit_id.nunique(),
        'source_relations':len(links),'year_only_polygon_records_held':len(held),
        'rain_168h_coverage_at_least_95pct_rows':int(result.rain_all_168h_coverage_at_least_95pct.sum()),
        'first_day_gfs_coverage_at_least_95pct_rows':int((result.gfs_first_association_day_valid_area_fraction>=.95).sum()),
        'complete_research_feature_coverage_rows':int(result.research_feature_coverage_complete.sum()),
        'binary_labels_generated':0,'training_ready':False,
        'anchor_policy':'UTC midnight of first SOURCE-ASSOCIATED calendar date, solely a research convention. Not occurrence time, local-day conversion or issue time. rain_h001 is anchor-168h; rain_h168 is anchor-1h.',
        'spatial_policy':'Area-weighted whole fixed-cell means over valid native pixels. Geographic pixel edges approximated by 32 segments per edge before metric intersection; no spatial downscaling claim. Coverage denominator 1km2; no imputation.',
        'gfs_policy':'Main table uses ONLY first association-day forecast from previous-day12Z. Separate daily table preserves subsequent daily runs for research; these must not be used as inputs at first-day anchor.',
        'availability_policy':'Revised historical IMERG and archived GFS; historical available_at unknown. Features are NOT an as-issued backtest.',
        'selection_policy':'Only existing date-associated point-coordinate cells and UNKNOWN review cells, not every national cell/day. Records combined by unit/date window are not verified independent events or spatial labels.',
        'excluded_predictor_columns':['polygon_relation_count','point_coordinate_relation_count','review_relation_count'],
        'source_sha256':{p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},
        'output_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(OUT.glob('*.csv'))}}
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if not k.endswith('sha256')},indent=2),flush=True)


if __name__ == '__main__':
    main()
