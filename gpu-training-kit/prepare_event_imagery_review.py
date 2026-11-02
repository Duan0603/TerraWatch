"""Retrieve bounded retrospective Sentinel-2 crops around two reference pins."""
import hashlib
import json
import math
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
import requests
import shapely.geometry
from PIL import Image, ImageDraw
from rasterio.transform import from_origin
from rasterio.warp import reproject, Resampling, transform, transform_bounds

import prepare_observation_review as obs
from verify_public_event_cases import verify_pins

ROOT = Path(__file__).resolve().parent
RAW = ROOT / 'data/raw/event_imagery_review'
OUT = ROOT / 'data/processed/event_imagery_review'
PLAN = [('news_lang_nu_20240910', '2024-09-10', 3500),
        ('news_doan337_20201018', '2020-10-18', 2000)]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bracket(day):
    # Contains the full reported Vietnam local day; no exact clock adjudication.
    start = pd.Timestamp(day, tz='UTC') - pd.Timedelta(hours=7)
    return start, start + pd.Timedelta(days=1)


def crop_grid(lon, lat, radius, resolution):
    x, y = transform('EPSG:4326', 'EPSG:32648', [lon], [lat])
    left, bottom = math.floor((x[0] - radius) / 20) * 20, math.floor((y[0] - radius) / 20) * 20
    size = int(2 * radius / resolution)
    return from_origin(left, bottom + 2 * radius, resolution, resolution), size


def crop(path_or_url, grid, size, bands, dtype):
    array = np.zeros((len(bands), size, size), dtype=dtype)
    with rasterio.Env(GDAL_HTTP_TIMEOUT='30', GDAL_HTTP_MAX_RETRY='1',
                      GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', CPL_LOG='NUL'):
        with rasterio.open(path_or_url) as dataset:
            for target, band in enumerate(bands):
                reproject(rasterio.band(dataset, band), array[target],
                          src_transform=dataset.transform, src_crs=dataset.crs,
                          dst_transform=grid, dst_crs='EPSG:32648', src_nodata=0,
                          dst_nodata=0, resampling=Resampling.nearest)
    return array


def reusable_rgb(path, metadata, item_id, unsigned_href, grid, size):
    if not path.exists() or metadata.get('item_id') != item_id or metadata.get('unsigned_asset_href') != unsigned_href:
        return False
    if metadata.get('sha256') != sha(path):
        return False
    with rasterio.open(path) as dataset:
        return (dataset.crs.to_epsg() == 32648 and dataset.transform == grid
                and dataset.shape == (size, size) and dataset.count == 3
                and dataset.dtypes == ('uint8',) * 3)


def render_panels(previews, regions):
    outputs = []
    for case_id, region in regions.items():
        size = int(region['radius'] * 2 / 10)
        canvas = Image.new('RGB', (size * 2, (size + 55) * 2 + 35), 'white')
        draw = ImageDraw.Draw(canvas)
        draw.text((12, 8), case_id + ' | Copernicus Sentinel-2 L2A | North up | 10 m pixels', fill='black')
        for record in previews:
            if record.get('case_id') != case_id or 'path' not in record:
                continue
            x = 0 if record['side'] == 'before' else size
            y = 35 + (record['rank'] - 1) * (size + 55)
            draw.text((x + 10, y + 4), record['side'].upper() + ' ' + record['sensing_time_utc'][:10]
                      + ' | SCL surface ' + str(round(record['visible_surface_fraction'] * 100, 1)) + '%', fill='black')
            with rasterio.open(ROOT / record['path']) as dataset:
                rgb = np.moveaxis(dataset.read(), 0, 2)
                xx, yy = transform('EPSG:4326', dataset.crs, [region['lon']], [region['lat']])
                px, py = (~dataset.transform) * (xx[0], yy[0])
            canvas.paste(Image.fromarray(rgb), (x, y + 25))
            cx, cy = x + px, y + 25 + py
            draw.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), outline='yellow', width=2)
            draw.line((x + 15, y + 25 + size - 15, x + 65, y + 25 + size - 15), fill='yellow', width=3)
            draw.text((x + 15, y + 25 + size - 32), '500 m', fill='yellow')
            draw.text((x + 10, y + size + 29), 'Yellow circle: reference pin, not verified initiation point', fill='black')
        path = OUT / (case_id + '_comparison.png')
        canvas.save(path)
        outputs.append(dict(case_id=case_id, path=path.relative_to(ROOT).as_posix(), sha256=sha(path)))
    return outputs


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    (RAW / 'scl').mkdir(exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'previews').mkdir(exist_ok=True)
    obs.RAW = RAW
    provenance = ROOT / 'data/processed/public_case_verification/summary.json'
    upstream = json.loads(provenance.read_text(encoding='utf-8'))
    verify_pins(upstream['source_sha256'])
    location_path = ROOT / 'data/processed/public_case_verification/spatial_reference_candidates.geojson'
    if sha(location_path) != upstream['output_sha256'][location_path.name]:
        raise ValueError('Changed reference-pin output')
    locations = json.loads(location_path.read_text(encoding='utf-8'))['features']
    items_by_id, choices, catalogs, aoi = {}, [], [], {}
    for case_id, day, radius in PLAN:
        pins = [f for f in locations if f['properties']['case_id'] == case_id
                and f['properties']['coordinate_kind'] == 'KMZ_PLACEMARK_POINT']
        if len(pins) != 1:
            raise ValueError('Expected exactly one pinned KMZ reference per case')
        pin = pins[0]
        lon, lat = pin['geometry']['coordinates']
        grid, size = crop_grid(lon, lat, radius, 20)
        bounds = rasterio.transform.array_bounds(size, size, grid)
        bbox = transform_bounds('EPSG:32648', 'EPSG:4326', *bounds)
        geometry = shapely.geometry.box(*bbox)
        before, after = bracket(day)
        post_days = 120 if case_id == 'news_doan337_20201018' else 60
        query = dict(collections=['sentinel-2-l2a'], bbox=list(bbox), limit=500,
                     datetime=(before - pd.Timedelta(days=60)).isoformat() + '/' +
                              (after + pd.Timedelta(days=post_days)).isoformat())
        query_key = hashlib.sha256(json.dumps(query, sort_keys=True).encode()).hexdigest()[:12]
        catalog = RAW / ('catalog_' + case_id + '_' + query_key + '.json')
        if catalog.exists():
            saved = json.loads(catalog.read_text(encoding='utf-8'))
            if saved['query'] != query:
                raise ValueError('Catalog query changed; retain separate snapshots')
        else:
            response = requests.post(obs.STAC, json=query, timeout=(10, 45))
            response.raise_for_status()
            result = response.json()
            if any(link.get('rel') == 'next' for link in result.get('links', [])):
                raise ValueError('Catalog query truncated')
            saved = dict(query=query, retrieved_utc=datetime.now(timezone.utc).isoformat(), items=result['features'])
            catalog.write_text(json.dumps(saved), encoding='utf-8')
        catalogs.append(catalog)
        aoi[case_id] = dict(lon=lon, lat=lat, radius=radius, bounds=list(bounds), post_search_days=post_days,
                            before=before.isoformat(), after=after.isoformat())
        for side in ['before', 'after']:
            hits = []
            for item in saved['items']:
                if obs.side_for_time(item['properties']['datetime'], before, after) != side:
                    continue
                coverage = shapely.geometry.shape(item['geometry']).intersection(geometry).area / geometry.area
                if coverage < .99:
                    continue  # No tile mosaics in this bounded review.
                hits.append(item)
            hits.sort(key=lambda item: (abs((pd.Timestamp(item['properties']['datetime']) -
                                            (before if side == 'before' else after)).total_seconds()), item['id']))
            seen_times = set()
            for item in hits:
                when = item['properties']['datetime']
                if when in seen_times:
                    continue
                seen_times.add(when)
                limit = 24 if side == 'after' and post_days == 120 else 12
                if len(seen_times) > limit:
                    break
                items_by_id[item['id']] = item
                choices.append(dict(case_id=case_id, side=side, item_id=item['id'], sensing_time_utc=when))
        print('CATALOG', case_id, len(saved['items']), 'scenes', flush=True)
    assets = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(obs.download_scl, item) for item in items_by_id.values()]
        for index, future in enumerate(as_completed(futures), 1):
            item_id, path, error = future.result()
            assets[item_id] = (path, error)
            print('SCL', index, '/', len(futures), 'OK' if path else error, flush=True)
    rows = []
    for row in choices:
        path, error = assets[row['item_id']]
        record = dict(row, status='DOWNLOADED' if path else 'FAILED', error_type=error or '')
        if path:
            region = aoi[row['case_id']]
            grid, size = crop_grid(region['lon'], region['lat'], region['radius'], 20)
            values = crop(path, grid, size, [1], 'uint8')[0]
            record.update(obs.classification_stats(values))
            core_grid, core_size = crop_grid(region['lon'], region['lat'], 500, 20)
            core = obs.classification_stats(crop(path, core_grid, core_size, [1], 'uint8')[0])
            record.update(pin_core_visible_surface_fraction=core['visible_surface_fraction'],
                          pin_core_cloud_shadow_fraction=core['cloud_shadow_fraction'])
        rows.append(record)
    scores = pd.DataFrame(rows)
    scores.to_csv(OUT / 'scene_aoi_quality.csv', index=False, encoding='utf-8-sig')
    previews = []
    for case_id, day, radius in PLAN:
        region = aoi[case_id]
        for side in ['before', 'after']:
            hits = scores[(scores.case_id == case_id) & (scores.side == side) & (scores.status == 'DOWNLOADED')]
            hits = hits.sort_values(['pin_core_visible_surface_fraction', 'visible_surface_fraction'], ascending=[False, False], kind='stable').head(2)
            for rank, row in enumerate(hits.itertuples(), 1):
                path = OUT / 'previews' / (case_id + '_' + side + '_' + str(rank) + '.tif')
                item = items_by_id[row.item_id]
                meta = path.with_suffix('.json')
                grid, size = crop_grid(region['lon'], region['lat'], radius, 10)
                try:
                    previous = json.loads(meta.read_text(encoding='utf-8')) if meta.exists() else {}
                    if not reusable_rgb(path, previous, row.item_id, item['assets']['visual']['href'], grid, size):
                        rgb = crop(obs.signed_href(item['assets']['visual']['href']), grid, size, [1, 2, 3], 'uint8')
                        with rasterio.open(path, 'w', driver='GTiff', height=size, width=size, count=3,
                                           dtype='uint8', crs='EPSG:32648', transform=grid, compress='deflate') as dataset:
                            dataset.write(rgb)
                    record = dict(case_id=case_id, side=side, rank=rank, item_id=row.item_id,
                                  sensing_time_utc=row.sensing_time_utc, bounds_utm48=region['bounds'],
                                  unsigned_asset_href=item['assets']['visual']['href'],
                                  visible_surface_fraction=row.visible_surface_fraction,
                                  pin_core_visible_surface_fraction=row.pin_core_visible_surface_fraction,
                                  path=path.relative_to(ROOT).as_posix(), sha256=sha(path),
                                  training_ready=False, spatial_reference_not_initiation=True)
                    meta.write_text(json.dumps(record, indent=2), encoding='utf-8')
                    previews.append(record)
                    print('RGB', case_id, side, rank, row.sensing_time_utc, flush=True)
                except (requests.RequestException, rasterio.errors.RasterioError) as error:
                    previews.append(dict(case_id=case_id, side=side, rank=rank, error_type=type(error).__name__))
    source_paths = [Path(__file__), ROOT / 'prepare_observation_review.py', provenance, location_path, *catalogs,
                    *[p for path, error in assets.values() if path for p in [path, path.with_suffix('.json')]]]
    panels = render_panels(previews, aoi)
    summary = dict(cases=2, aoi=aoi, candidate_scene_rows=len(scores), downloaded_scl_assets=sum(bool(p) for p, e in assets.values()),
                   comparison_panels=panels,
                   previews=previews, training_labels_created=0, training_ready=False,
                   policy='Retrospective imagery evidence only, not as-issued predictors. Search60days before,60days after LangNu and120days after337 due persistent cloud. Up to12 nearest full-AOI scenes per side,24 after337; top2 by1km pin-core SCL visibility, then context visibility. SCL is algorithmic QA, not verified clear sky or absence. Entire reported local day excluded. Reference pins are not initiation points. No footprints inferred automatically.',
                   source_sha256={p.relative_to(ROOT).as_posix(): sha(p) for p in source_paths},
                   output_sha256={p.relative_to(OUT).as_posix(): sha(p) for p in
                                  [OUT / 'scene_aoi_quality.csv',
                                   *[ROOT / r['path'] for r in previews if 'path' in r],
                                   *[(ROOT / r['path']).with_suffix('.json') for r in previews if 'path' in r],
                                   *[ROOT / r['path'] for r in panels]]})
    (OUT / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
