"""Exact pixel-area zonal summaries for geometry candidates; no target generation."""
import csv
import hashlib
import json
import math
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import rasterio
from rasterio.windows import Window
from rasterio.warp import transform_geom
from shapely.geometry import box, shape

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'data/processed/polygon_features'
BLOCK_M = 10000
MIN_COVERAGE = .95


def zonal(geom, datasets, band):
    """Area-weight valid cells, retaining missing coverage in the denominator.

    Inputs must be non-overlapping, north-up EPSG:32648 rasters.
    No representative-point fallback or interpolation for tiny polygons.
    """
    total, weighted, low, high = 0., 0., math.inf, -math.inf
    for ds in datasets:
        if not geom.intersects(box(*ds.bounds)):
            continue
        left, bottom, right, top = geom.bounds
        a, e, c, f = ds.transform.a, ds.transform.e, ds.transform.c, ds.transform.f
        c0, c1 = max(0, math.floor((left-c)/a)), min(ds.width, math.ceil((right-c)/a))
        r0, r1 = max(0, math.floor((top-f)/e)), min(ds.height, math.ceil((bottom-f)/e))
        if c1 <= c0 or r1 <= r0:
            continue
        values = ds.read(ds.descriptions.index(band)+1,
                         window=Window(c0, r0, c1-c0, r1-r0), masked=True)
        for rr, cc in np.ndindex(values.shape):
            value = values[rr, cc]
            if np.ma.is_masked(value) or not np.isfinite(value):
                continue
            x, y = c+(c0+cc)*a, f+(r0+rr)*e
            area = geom.intersection(box(x, y+e, x+a, y)).area
            if area <= 0:
                continue
            value = float(value)
            total += area
            weighted += area*value
            low, high = min(low, value), max(high, value)
    if total > geom.area*(1+1e-7):
        raise ValueError('Raster overlap produces coverage greater than polygon area')
    return {'mean': weighted/total if total else None,
            'min': low if total else None, 'max': high if total else None,
            'valid_area_fraction': min(1., total/geom.area)}


def block_cells(geom, size=BLOCK_M):
    left, bottom, right, top = geom.bounds
    return [(x, y) for x in range(math.floor(left/size), math.ceil(right/size))
            for y in range(math.floor(bottom/size), math.ceil(top/size))
            if geom.intersection(box(x*size, y*size, (x+1)*size, (y+1)*size)).area > 0]


def spatial_groups(geometries, ids):
    """Union records sharing ANY intersected 10km cell, across all events."""
    parents = list(range(len(ids)))
    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i
    occupied, cells = {}, []
    for i, geom in enumerate(geometries):
        current = block_cells(geom)
        if not current:
            raise ValueError('Polygon has no positive-area grid intersection')
        cells.append(current)
        for cell in current:
            if cell in occupied:
                parents[root(i)] = root(occupied[cell])
            else:
                occupied[cell] = i
    members = {}
    for i, identifier in enumerate(ids):
        members.setdefault(root(i), []).append(identifier)
    names = {k: 'spatial_'+hashlib.sha256('\n'.join(sorted(v)).encode()).hexdigest()[:16]
             for k, v in members.items()}
    return [names[root(i)] for i in range(len(ids))], cells


def validate_rasters(datasets, bands):
    reference = datasets[0]
    for ds in datasets:
        t = ds.transform
        if ds.crs.to_epsg() != 32648 or t.b != 0 or t.d != 0 or t.a <= 0 or t.e >= 0:
            raise ValueError('Expected north-up EPSG:32648 raster')
        if ds.res != reference.res or not set(bands).issubset(ds.descriptions):
            raise ValueError('Raster resolution/band mismatch')
    for i, ds in enumerate(datasets):
        for other in datasets[:i]:
            if box(*ds.bounds).intersection(box(*other.bounds)).area > 1e-6:
                raise ValueError('Overlapping raster tiles')


def main():
    source = ROOT / 'data/processed/polygon_audit/geometry_candidates_wgs84.geojson'
    features = json.loads(source.read_text(encoding='utf-8'))['features']
    ids = [f['properties']['polygon_id'] for f in features]
    if len(set(ids)) != len(ids):
        raise ValueError('Duplicate polygon IDs')
    geometries = [shape(transform_geom('EPSG:4326', 'EPSG:32648', f['geometry'])) for f in features]
    if any(not g.is_valid or g.is_empty or g.area <= 0 for g in geometries):
        raise ValueError('Invalid candidate geometry')
    groups, cells = spatial_groups(geometries, ids)
    terrain_paths = sorted((ROOT/'data/rasters').glob('vietnam_terrain-*.tif'))
    soil_path = ROOT/'data/rasters/vietnam_soil.tif'
    if not terrain_paths:
        raise ValueError('No terrain rasters')
    rows = []
    with ExitStack() as stack:
        terrain = [stack.enter_context(rasterio.open(p)) for p in terrain_paths]
        soil = [stack.enter_context(rasterio.open(soil_path))]
        validate_rasters(terrain, ['elevation_m', 'slope_deg'])
        validate_rasters(soil, ['clay_pct', 'sand_pct', 'bulk_density_g_cm3'])
        for i, (feature, geom) in enumerate(zip(features, geometries)):
            row = dict(feature['properties'])
            row.update(spatial_group=groups[i], spatial_cells=';'.join(f'{x}:{y}' for x,y in cells[i]),
                       assessment_unit='inventory_polygon_not_forecast_unit',
                       split='', binary_label='', training_ready=False)
            fractions = []
            for band, datasets in [('elevation_m', terrain), ('slope_deg', terrain),
                                   ('clay_pct', soil), ('sand_pct', soil), ('bulk_density_g_cm3', soil)]:
                stats = zonal(geom, datasets, band)
                row.update({f'{band}_{key}': value for key,value in stats.items()})
                fractions.append(stats['valid_area_fraction'])
            row['static_coverage_at_least_95pct'] = all(v >= MIN_COVERAGE for v in fractions)
            rows.append(row)
            if (i+1) % 2000 == 0:
                print('EXTRACTED', i+1, flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    output = OUT/'polygon_static_features.csv'
    with output.open('w', newline='', encoding='utf-8-sig') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary = {'created_utc': datetime.now(timezone.utc).isoformat(), 'polygon_rows': len(rows),
               'static_coverage_at_least_95pct_rows': sum(r['static_coverage_at_least_95pct'] for r in rows),
               'spatial_groups': len(set(groups)), 'block_size_m': BLOCK_M,
               'policy': 'Exact polygon/pixel intersection area weighting in EPSG:32648. Means/min/max over valid area; coverage denominator is full polygon area. No imputation.',
               'split_policy': 'No split assigned. Shared intersected 10km cells are unioned across events. Groups alone do not guarantee storm independence or a spatial buffer; require event holdout and buffer review before training.',
               'temporal_policy': 'Modern static rasters; historical pre-event availability not established. No rainfall, event timestamps, labels or absence evidence added.',
               'binary_labels_generated': 0, 'training_ready': False,
               'missing_or_partial_by_band': {b: sum(r[b+'_valid_area_fraction'] < MIN_COVERAGE for r in rows)
                    for b in ['elevation_m', 'slope_deg', 'clay_pct', 'sand_pct', 'bulk_density_g_cm3']},
               'output_sha256': hashlib.sha256(output.read_bytes()).hexdigest(),
               'source_sha256': {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in [source, Path(__file__).resolve(), *terrain_paths, soil_path]}}
    (OUT/'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k!='source_sha256'}, indent=2), flush=True)


if __name__ == '__main__':
    main()
