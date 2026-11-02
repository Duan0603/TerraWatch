"""Area-weight static rasters over whole fixed cells, never over event footprints."""
import argparse
import csv
import hashlib
import json
import math
from collections import Counter
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import rasterio
from rasterio.windows import Window

from prepare_assessment_grid import ROOT, read_csv
from prepare_polygon_features import validate_rasters

BANDS = ['elevation_m', 'slope_deg', 'clay_pct', 'sand_pct', 'bulk_density_g_cm3']


def rectangle_stats(bounds, datasets, bands):
    """Exact separable rectangle/pixel overlap; masked area stays in denominator."""
    left, bottom, right, top = bounds
    if not left < right or not bottom < top:
        raise ValueError('Empty rectangle')
    full_area = (right-left)*(top-bottom)
    totals = {band: [0., 0., math.inf, -math.inf] for band in bands}
    for ds in datasets:
        if right <= ds.bounds.left or left >= ds.bounds.right or top <= ds.bounds.bottom or bottom >= ds.bounds.top:
            continue
        t = ds.transform
        c0, c1 = max(0, math.floor((left-t.c)/t.a)), min(ds.width, math.ceil((right-t.c)/t.a))
        r0, r1 = max(0, math.floor((top-t.f)/t.e)), min(ds.height, math.ceil((bottom-t.f)/t.e))
        if c0 >= c1 or r0 >= r1:
            continue
        xs = t.c + np.arange(c0,c1)*t.a
        ys = t.f + np.arange(r0,r1)*t.e
        widths = np.maximum(0., np.minimum(right,xs+t.a)-np.maximum(left,xs))
        heights = np.maximum(0., np.minimum(top,ys)-np.maximum(bottom,ys+t.e))
        weights = heights[:,None]*widths[None,:]
        data = ds.read([ds.descriptions.index(b)+1 for b in bands],
                       window=Window(c0,r0,c1-c0,r1-r0), masked=True)
        for band, values in zip(bands,data):
            valid = (~np.ma.getmaskarray(values)) & np.isfinite(values.data) & (weights > 0)
            if not valid.any():
                continue
            area = weights[valid]
            v = values.data[valid].astype(np.float64)
            acc = totals[band]
            acc[0] += float(area.sum())
            acc[1] += float((area*v).sum())
            acc[2], acc[3] = min(acc[2],float(v.min())), max(acc[3],float(v.max()))
    result = {}
    for band,(area,weighted,low,high) in totals.items():
        if area > full_area*(1+1e-7):
            raise ValueError('Overlapping rasters exceed full cell area')
        result.update({band+'_mean':weighted/area if area else None,
                       band+'_min':low if area else None, band+'_max':high if area else None,
                       band+'_valid_area_fraction':min(1.,area/full_area)})
    return result


def select_units(grid, relations, scope):
    versions = {row['grid_version'] for row in grid}
    if len(versions) != 1 or len({row['unit_id'] for row in grid}) != len(grid):
        raise ValueError('Duplicate grid IDs or ambiguous grid version')
    for rows in relations:
        if any(row['grid_version'] not in versions for row in rows):
            raise ValueError('Relation grid version mismatch')
    known = {row['unit_id'] for row in grid}
    selected = {row['unit_id'] for rows in relations for row in rows}
    if not selected <= known:
        raise ValueError('Unknown unit in evidence relations')
    return [row for row in grid if scope == 'national' or row['unit_id'] in selected]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scope', choices=['evidence','national'], default='evidence')
    args = parser.parse_args()
    base = ROOT/'data/processed/assessment_grid'
    paths = [base/'national_grid.csv', base/'polygon_cell_relations.csv',
             base/'point_coordinate_cell_relations.csv', base/'existing_review_cell_links.csv']
    grid, *relations = [read_csv(p) for p in paths]
    selected = select_units(grid,relations,args.scope)
    if not selected:
        raise ValueError('No fixed units selected')
    counts = [Counter(row['unit_id'] for row in rows) for rows in relations]
    terrain_paths = sorted((ROOT/'data/rasters').glob('vietnam_terrain-*.tif'))
    soil_path = ROOT/'data/rasters/vietnam_soil.tif'
    if not terrain_paths:
        raise ValueError('No terrain rasters')
    rows = []
    with ExitStack() as stack:
        terrain = [stack.enter_context(rasterio.open(p)) for p in terrain_paths]
        soil = [stack.enter_context(rasterio.open(soil_path))]
        validate_rasters(terrain,BANDS[:2])
        validate_rasters(soil,BANDS[2:])
        for i,unit in enumerate(selected):
            left,bottom,size = [float(unit[k]) for k in ['x_min_utm48','y_min_utm48','size_m']]
            if size != 1000 or left%1000 or bottom%1000:
                raise ValueError('Expected fixed 1km grid aligned to origin')
            row = {k:unit[k] for k in ['grid_version','unit_id','x_min_utm48','y_min_utm48',
                   'size_m','fully_inside_research_boundary']}
            bounds = (left,bottom,left+size,bottom+size)
            row.update(rectangle_stats(bounds,terrain,BANDS[:2]))
            row.update(rectangle_stats(bounds,soil,BANDS[2:]))
            row.update(polygon_relation_count=counts[0][unit['unit_id']],
                point_coordinate_relation_count=counts[1][unit['unit_id']],
                review_relation_count=counts[2][unit['unit_id']],
                static_coverage_at_least_95pct=all(row[b+'_valid_area_fraction'] >= .95 for b in BANDS),
                outcome='UNKNOWN',binary_label='',split='',training_ready=False)
            rows.append(row)
            if (i+1)%1000 == 0:
                print('GRID_FEATURES',i+1,'/',len(selected),flush=True)
    out = ROOT/'data/processed'/('grid_static_features_'+args.scope)
    out.mkdir(parents=True,exist_ok=True)
    output = out/'fixed_unit_static_features.csv'
    with output.open('w',newline='',encoding='utf-8-sig') as handle:
        writer = csv.DictWriter(handle,fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)
    inputs = [*paths,*terrain_paths,soil_path, Path(__file__).resolve(),
              ROOT/'prepare_polygon_features.py',ROOT/'prepare_assessment_grid.py']
    summary = {'created_utc':datetime.now(timezone.utc).isoformat(),'scope':args.scope,
        'grid_version':rows[0]['grid_version'],'fixed_unit_rows':len(rows),
        'national_grid_rows':len(grid),'national_extraction_complete':len(rows)==len(grid),
        'coverage_at_least_95pct_rows':sum(r['static_coverage_at_least_95pct'] for r in rows),
        'missing_or_partial_by_band':{b:sum(r[b+'_valid_area_fraction'] < .95 for r in rows) for b in BANDS},
        'policy':'Exact pixel/rectangle area weighting over WHOLE fixed 1km cells in EPSG:32648; full 1km2 coverage denominator including outside research boundary and nodata. No imputation.',
        'selection_policy':'Evidence scope is a retrospective evidence-selected research subset, not an unbiased nationwide training or evaluation set. National option processes every existing grid unit.',
        'excluded_predictor_columns':['polygon_relation_count','point_coordinate_relation_count','review_relation_count'],
        'count_policy':'Source relation counts for bookkeeping ONLY; NOT independent events or model predictors. Never use as input features.',
        'temporal_policy':'Static modern rasters; historical availability before events remains unverified. No rainfall or exact 24h target intervals added.',
        'binary_labels_generated':0,'training_ready':False,
        'output_sha256':hashlib.sha256(output.read_bytes()).hexdigest(),
        'source_sha256':{p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}}
    (out/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k!='source_sha256'},indent=2),flush=True)


if __name__ == '__main__':
    main()
