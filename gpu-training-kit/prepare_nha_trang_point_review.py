"""Screen all 207 published Nha Trang points against retrospective imagery."""
import csv
import hashlib
import io
import json
import math
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
import shapefile
from PIL import Image, ImageDraw
from rasterio.warp import transform
from shapely.geometry import Point, box, mapping, shape

import prepare_event_imagery_review as imagery
import prepare_observation_review as obs

ROOT = Path(__file__).resolve().parent
RAW = ROOT/'data/raw/nha_trang_point_review'
OUT = ROOT/'data/processed/nha_trang_point_review'
RADIUS = 9000
CORE_RADIUS = 100


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def csv_write(path, rows):
    with path.open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def source_points():
    summary = json.loads((ROOT/'data/processed/lmr_footprint_audit/summary.json').read_text())
    path = ROOT/'data/raw/Landslides_LMR.zip'
    assert sha(path) == summary['source_sha256']['data/raw/Landslides_LMR.zip']
    extents_path = ROOT/'data/processed/lmr_footprint_audit/vietnam_imagery_extents.geojson'
    assert sha(extents_path) == summary['output_sha256'][extents_path.relative_to(ROOT).as_posix()]
    extent = next(shape(f['geometry']) for f in json.loads(extents_path.read_text())['features']
                  if f['properties']['district'] == 'Nha Trang')
    points = []
    with zipfile.ZipFile(path) as z:
        prefix = 'Landslides_LMR/Landslides_LMR'
        reader = shapefile.Reader(shp=io.BytesIO(z.read(prefix+'.shp')),
                                  dbf=io.BytesIO(z.read(prefix+'.dbf')))
        for i, sr in enumerate(reader.iterShapeRecords()):
            props = sr.record.as_dict()
            if props['Country'] != 'Vietnam' or props['District'] != 'Nha Trang':
                continue
            assert props['Year'] == 2018
            lon, lat = sr.shape.points[0]
            points.append({'source_id': f'figshare14199227:row{i}', 'longitude': lon,
                           'latitude': lat, 'inside_published_extent': extent.covers(Point(lon, lat)),
                           'published_inventory_year': props['Year'], 'binary_label': None,
                           'training_ready': False})
    assert len(points) == 207
    return points, extent


def core_indices(grid, size, points):
    xx, yy = transform('EPSG:4326', 'EPSG:32648',
                       [p['longitude'] for p in points], [p['latitude'] for p in points])
    centers = []
    for x, y in zip(xx, yy):
        col, row = (~grid)*(x, y)
        # Select pixel centers inside a metric 100 m disk, no square approximation.
        rr, cc = np.mgrid[max(0, math.floor(row-6)):min(size, math.ceil(row+6)),
                         max(0, math.floor(col-6)):min(size, math.ceil(col+6))]
        px, py = grid.c+(cc+.5)*grid.a, grid.f+(rr+.5)*grid.e
        keep = (px-x)**2+(py-y)**2 <= CORE_RADIUS**2
        assert keep.sum() >= 70
        centers.append((rr[keep], cc[keep]))
    return centers


def main():
    (RAW/'scl').mkdir(parents=True, exist_ok=True)
    (OUT/'previews').mkdir(parents=True, exist_ok=True)
    (OUT/'contact_sheets').mkdir(exist_ok=True)
    points, extent = source_points()
    lon = (extent.bounds[0]+extent.bounds[2])/2
    lat = (extent.bounds[1]+extent.bounds[3])/2
    grid, size = imagery.crop_grid(lon, lat, RADIUS, 20)
    indices = core_indices(grid, size, points)
    rr_all = np.concatenate([rr for rr,cc in indices])
    cc_all = np.concatenate([cc for rr,cc in indices])
    sample_x = grid.c+(cc_all+.5)*grid.a
    sample_y = grid.f+(rr_all+.5)*grid.e
    cuts = np.cumsum([len(rr) for rr,cc in indices])[:-1]
    before, after = imagery.bracket('2018-11-18')
    catalog_path = RAW/'sentinel_catalog.json'
    catalog = json.loads(catalog_path.read_text(encoding='utf-8'))
    expected_query = {'collections': ['sentinel-2-l2a'], 'bbox': [109.12,12.09,109.23,12.25],
                      'datetime': '2018-10-01T00:00:00Z/2019-01-03T00:00:00Z', 'limit': 500}
    assert catalog['query'] == expected_query
    # One scene covers the whole point envelope plus context; no partial-tile mosaic.
    aoi = box(*expected_query['bbox'])
    items = [i for i in catalog['items'] if shape(i['geometry']).covers(aoi)
             and obs.side_for_time(i['properties']['datetime'], before, after)]
    assert items
    obs.RAW = RAW
    assets = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(obs.download_scl, i) for i in items]
        for n, future in enumerate(as_completed(futures), 1):
            key, path, error = future.result()
            assets[key] = (path, error)
            print('SCL', n, '/', len(items), 'OK' if path else error, flush=True)
    quality, scene_rows = [], []
    for item in sorted(items, key=lambda i: i['id']):
        path, error = assets[item['id']]
        side = obs.side_for_time(item['properties']['datetime'], before, after)
        if path is None:
            scene_rows.append({'item_id': item['id'], 'side': side,
                               'sensing_time_utc': item['properties']['datetime'],
                               'download_status': error, 'points_visible_land_at_least_95pct': 0})
            continue
        with rasterio.open(path) as ds:
            # Transform every sample center explicitly. Categorical values at sharp
            # cloud edges must not depend on the warp approximator's tolerance.
            sx,sy = transform('EPSG:32648',ds.crs,sample_x.tolist(),sample_y.tolist())
            assert ds.transform.b == ds.transform.d == 0
            cols = np.floor((np.asarray(sx)-ds.transform.c)/ds.transform.a).astype(int)
            rr = np.floor((np.asarray(sy)-ds.transform.f)/ds.transform.e).astype(int)
            valid = (cols>=0)&(cols<ds.width)&(rr>=0)&(rr<ds.height)
            sampled = np.zeros(len(rr),dtype='uint8')
            native = ds.read(1)
            sampled[valid] = native[rr[valid],cols[valid]]
        cores = np.split(sampled,cuts)
        rows = []
        for point, (rr, cc), values in zip(points, indices, cores):
            stats = obs.classification_stats(values)
            rows.append({'source_id': point['source_id'], 'item_id': item['id'], 'side': side,
                         'sensing_time_utc': item['properties']['datetime'],
                         'core_radius_m': CORE_RADIUS, 'core_pixels': len(rr), **stats})
        quality.extend(rows)
        scene_rows.append({'item_id': item['id'], 'side': side,
                           'sensing_time_utc': item['properties']['datetime'], 'download_status': 'OK',
                           'points_visible_land_at_least_95pct': sum(r['visible_land_fraction'] >= .95 for r in rows)})
    csv_write(OUT/'point_scene_quality.csv', quality)
    csv_write(OUT/'scene_quality.csv', scene_rows)
    candidates = pd.DataFrame(scene_rows)
    selected, previews, arrays = [], [], {}
    rgb_grid, rgb_size = imagery.crop_grid(lon, lat, RADIUS, 10)
    for side in ['before', 'after']:
        hits = candidates[(candidates.side == side) & (candidates.download_status == 'OK')].copy()
        boundary = before if side == 'before' else after
        hits['days_from_bracket'] = hits.sensing_time_utc.map(lambda t: abs((pd.Timestamp(t)-boundary).total_seconds())/86400)
        # Prefer number of usable point neighborhoods, then temporal proximity.
        hits = hits.sort_values(['points_visible_land_at_least_95pct','days_from_bracket','item_id'],
                                ascending=[False,True,True], kind='stable').head(2)
        assert len(hits) == 2
        for rank, row in enumerate(hits.itertuples(), 1):
            item = next(i for i in items if i['id'] == row.item_id)
            path = OUT/'previews'/f'{side}_{rank}.tif'
            meta_path = path.with_suffix('.json')
            previous = json.loads(meta_path.read_text()) if meta_path.exists() else {}
            if not imagery.reusable_rgb(path, previous, row.item_id, item['assets']['visual']['href'], rgb_grid, rgb_size):
                rgb = imagery.crop(obs.signed_href(item['assets']['visual']['href']), rgb_grid, rgb_size, [1,2,3], 'uint8')
                with rasterio.open(path,'w',driver='GTiff',height=rgb_size,width=rgb_size,count=3,
                                   dtype='uint8',crs='EPSG:32648',transform=rgb_grid,compress='deflate') as ds:
                    ds.write(rgb)
            with rasterio.open(path) as ds:
                arrays[row.item_id] = np.moveaxis(ds.read(), 0, 2)
            meta = {'item_id': row.item_id, 'sensing_time_utc': row.sensing_time_utc,
                    'side': side, 'rank': rank, 'unsigned_asset_href': item['assets']['visual']['href'],
                    'path': path.relative_to(ROOT).as_posix(), 'sha256': sha(path), 'training_ready': False}
            meta_path.write_text(json.dumps(meta, indent=2), encoding='utf-8')
            previews.append(meta)
            selected.append(row.item_id)
            print('RGB', side, rank, row.sensing_time_utc, flush=True)
    scores = pd.DataFrame(quality)
    pair_rows = []
    xx, yy = transform('EPSG:4326', 'EPSG:32648',
                       [p['longitude'] for p in points], [p['latitude'] for p in points])
    for n, (point, x, y) in enumerate(zip(points, xx, yy)):
        row = dict(point, point_index=n+1)
        for side in ['before','after']:
            hits = scores[(scores.source_id == point['source_id']) & (scores.side == side) & scores.item_id.isin(selected)].copy()
            boundary = before if side == 'before' else after
            hits['age'] = hits.sensing_time_utc.map(lambda t: abs((pd.Timestamp(t)-boundary).total_seconds()))
            best = hits.sort_values(['visible_land_fraction','age','item_id'], ascending=[False,True,True],kind='stable').iloc[0]
            row.update({side+'_item_id':best.item_id,side+'_sensing_time_utc':best.sensing_time_utc,
                        side+'_visible_land_fraction':best.visible_land_fraction})
        row['both_cores_visible_land_95pct'] = bool(row['before_visible_land_fraction'] >= .95 and row['after_visible_land_fraction'] >= .95)
        row['review_status'] = 'PENDING_VISUAL_REVIEW'
        pair_rows.append(row)
        page, slot = divmod(n, 15)
        if slot == 0:
            canvas = Image.new('RGB', (1260, 5*236+35), 'white')
            draw = ImageDraw.Draw(canvas)
            draw.text((8,8), f'Nha Trang 2018 | page {page+1} | source pins, not verified truth | S2 10m RGB, north up', fill='black')
        px, py = (~rgb_grid)*(x,y)
        c,r = math.floor(px),math.floor(py)
        ox, oy = (slot%3)*420, 35+(slot//3)*236
        draw.text((ox+5,oy+2), f"{n+1:03d} row{point['source_id'].rsplit('row',1)[1]} | extent {'IN' if point['inside_published_extent'] else 'OUT'}",fill='black')
        for k,side in enumerate(['before','after']):
            patch = arrays[row[side+'_item_id']][r-40:r+40,c-40:c+40]
            assert patch.shape == (80,80,3)
            img = Image.fromarray(patch).resize((200,200),Image.Resampling.NEAREST)
            canvas.paste(img,(ox+5+k*205,oy+32))
            draw.text((ox+5+k*205,oy+17), row[side+'_sensing_time_utc'][:10]+' '+str(round(row[side+'_visible_land_fraction']*100))+'%',fill='black')
            cx = ox+5+k*205+(px-(c-40))*2.5
            cy = oy+32+(py-(r-40))*2.5
            draw.ellipse((cx-7,cy-7,cx+7,cy+7),outline='yellow',width=1)
        if slot == 14 or n == len(points)-1:
            canvas.save(OUT/'contact_sheets'/f'points_{page+1:02d}.png')
    csv_write(OUT/'point_review_queue.csv', pair_rows)
    (OUT/'source_points.geojson').write_text(json.dumps({'type':'FeatureCollection','features':[
        {'type':'Feature','geometry':mapping(Point(p['longitude'],p['latitude'])),'properties':p} for p in pair_rows]},indent=2),encoding='utf-8')
    sources = [Path(__file__), ROOT/'prepare_event_imagery_review.py', ROOT/'prepare_observation_review.py',
               ROOT/'data/raw/Landslides_LMR.zip', ROOT/'data/processed/lmr_footprint_audit/summary.json',
               ROOT/'data/processed/lmr_footprint_audit/vietnam_imagery_extents.geojson',
               ROOT/'nha_trang_regional_evidence.json',catalog_path,
               *[p for path,error in assets.values() if path for p in [path,path.with_suffix('.json')]]]
    outputs = [OUT/name for name in ['point_scene_quality.csv','scene_quality.csv',
                                     'point_review_queue.csv','source_points.geojson']]
    outputs += [ROOT/r['path'] for r in previews]
    outputs += [(ROOT/r['path']).with_suffix('.json') for r in previews]
    outputs += [OUT/'contact_sheets'/f'points_{i+1:02d}.png' for i in range(math.ceil(len(points)/15))]
    summary = {'source_points':len(points),'scl_assets_downloaded':sum(bool(p) for p,e in assets.values()),
               'point_scene_checks':len(quality),'rgb_crops':len(previews),'contact_sheets':math.ceil(len(points)/15),
               'both_cores_visible_land_95pct':sum(r['both_cores_visible_land_95pct'] for r in pair_rows),
               'previews':previews,'center_lon':lon,'center_lat':lat,'radius_m':RADIUS,
               'core_radius_m':CORE_RADIUS,
               'scl_sampling_method':'Exact coordinate transformation of 20 m grid centers, native pixel containment',
               'reported_day_exclusion_utc':[before.isoformat(),after.isoformat()],
               'policy':'Retrospective images, source initiation-point candidates. SCL does not verify clear sky, absence, source precision or a specific occurrence day. All point statuses await visual review. No binary labels.',
               'training_ready':False,'training_labels_created':0,
               'source_sha256':{p.relative_to(ROOT).as_posix():sha(p) for p in sources},
               'output_sha256':{p.relative_to(ROOT).as_posix():sha(p) for p in outputs}}
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print('SUMMARY',json.dumps({k:v for k,v in summary.items() if k not in ['source_sha256','output_sha256','previews','policy']}),flush=True)


if __name__ == '__main__':
    main()
