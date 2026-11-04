"""Build hash-pinned source-polygon review panels for nine priority points."""
import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image, ImageDraw
from rasterio.warp import transform_geom
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'data/processed/pgis_priority_review'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    base = ROOT / 'data/processed/pgis_nha_trang_audit'
    upstream = json.loads((base / 'summary.json').read_text(encoding='utf-8'))
    source_hashes = {}

    def pin(path, expected=None):
        h = sha(path)
        if expected is not None:
            assert h == expected, path
        source_hashes[path.relative_to(ROOT).as_posix()] = h

    pin(base / 'summary.json')
    for n, h in upstream['output_sha256'].items():
        pin(base / n, h)
    rows = [r for r in read_csv(base / 'point_polygon_correspondence.csv')
            if r['inside_any_impact_polygon'] == 'True'
            and r['prior_temporal_status'] == 'POSSIBLE_APPEARANCE_INTERVAL_15D']
    assert len(rows) == 9
    path = ROOT / 'data/processed/nha_trang_temporal_review/reviewed_temporal_candidates.csv'
    pin(path, upstream['source_sha256'][path.relative_to(ROOT).as_posix()])
    temporal = {r['source_id']: r for r in read_csv(path)}
    summary_path = ROOT / 'data/processed/nha_trang_temporal_review/summary.json'
    pin(summary_path)
    previews = {p['item_id']: p for p in json.loads(summary_path.read_text())['previews']}
    polygons = {str(f['properties']['source_feature_id']): f for f in
                json.loads((base / 'source_impact_polygons.geojson').read_text(encoding='utf-8'))['features']}
    groups = {}
    for row in rows:
        ids = row['containing_feature_ids'].split('|')
        assert len(ids) == 1
        groups.setdefault(ids[0], []).append(row)
    assert len(groups) == 5
    packets = []
    for group_id, members in sorted(groups.items(), key=lambda kv: int(kv[0])):
        pairs = {(temporal[r['source_id']]['before_item_id'], temporal[r['source_id']]['after_item_id']) for r in members}
        assert len(pairs) == 1
        pair = next(iter(pairs))
        polygon = polygons[group_id]
        assert polygon['properties']['category_raw'] == '1'
        geom = shape(transform_geom('EPSG:4326', 'EPSG:32648', polygon['geometry']))
        pictures, transforms = [], []
        xmin, ymin, xmax, ymax = geom.bounds
        cx, cy = (xmin + xmax) / 2, (ymin + ymax) / 2
        radius = max(200, math.ceil(max(xmax-xmin, ymax-ymin)/2 + 100))
        for item in pair:
            meta = previews[item]
            path = ROOT / meta['path']
            pin(path, meta['sha256'])
            with rasterio.open(path) as ds:
                assert ds.crs.to_epsg() == 32648 and ds.res == (10, 10)
                col, row = (~ds.transform) * (cx, cy)
                c, r = math.floor(col), math.floor(row)
                d = math.ceil(radius / 10)
                window = rasterio.windows.Window(c-d, r-d, 2*d+1, 2*d+1)
                assert window.col_off >= 0 and window.row_off >= 0
                assert window.col_off+window.width <= ds.width and window.row_off+window.height <= ds.height
                rgb = np.moveaxis(ds.read(window=window), 0, 2)
                transforms.append(ds.window_transform(window))
                pictures.append(Image.fromarray(rgb).resize((420, 420), Image.Resampling.NEAREST))
        assert transforms[0] == transforms[1]
        overlay = pictures[1].copy()
        draw = ImageDraw.Draw(overlay)
        affine = transforms[1]
        size = 2*math.ceil(radius/10)+1

        def pixel(x, y):
            col, row = (~affine) * (x, y)
            return col*420/size, row*420/size

        # Include interior rings; line overlay only, no masks or geometry edits.
        for ring in [geom.exterior, *geom.interiors]:
            draw.line([pixel(x, y) for x, y in ring.coords], fill='#ffff00', width=2)
        for member in members:
            point = transform_geom('EPSG:4326', 'EPSG:32648',
                     {'type': 'Point', 'coordinates': [float(member['longitude']), float(member['latitude'])]})
            x, y = pixel(*point['coordinates'])
            draw.ellipse((x-4, y-4, x+4, y+4), outline='#ff00ff', width=2)
            draw.text((x+5, y+3), member['point_index'], fill='#ff00ff', stroke_width=1, stroke_fill='black')
        canvas = Image.new('RGB', (1260, 480), 'white')
        draw = ImageDraw.Draw(canvas)
        ids = ','.join(r['point_index'] for r in members)
        draw.text((8, 7), f'P-GIS impact polygon {group_id} | inventory point indices {ids} | no daily labels', fill='black')
        for i, (image, label) in enumerate(zip([*pictures, overlay],
                    ['2018-11-14 S2 10m', '2018-11-29 S2 10m', 'After + source boundary / inventory pins'])):
            canvas.paste(image, (420*i, 55))
            draw.text((420*i+8, 32), label, fill='black')
        path = OUT / f'polygon_{group_id}_review.png'
        canvas.save(path)
        packets.append({'source_polygon_id': group_id, 'point_indices': ids,
            'source_ids': [r['source_id'] for r in members], 'point_count': len(members),
            'unit_ids': sorted({r['unit_id'] for r in members}),
            'before_item_id': pair[0], 'after_item_id': pair[1],
            'source_impact_area_ha': polygon['properties']['area_ha_utm48'],
            'panel': path.relative_to(ROOT).as_posix(), 'panel_sha256': sha(path),
            'binary_label': None, 'training_ready': False,
            'same_failure_verified': False, 'individual_occurrence_day_verified': False})
    summary = {'priority_points': len(rows), 'source_impact_polygons': len(packets),
        'national_grid_cells': len({r['unit_id'] for r in rows}),
        'packets': packets, 'source_sha256': source_hashes,
        'verified_daily_labels_added': 0, 'verified_negatives_added': 0,
        'policy': 'Source impact groups are review units, not confirmed independent failures. Day attribution remains source-level. Neither outside polygons nor uneventful-looking imagery proves monitored absence.'}
    (OUT / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    review_path = ROOT / 'pgis_priority_visual_review.json'
    if review_path.exists():
        review = json.loads(review_path.read_text(encoding='utf-8'))
        pin(review_path)
        assert set(review['assessments']) == set(groups)
        assert review['binary_label'] is None and review['training_ready'] is False
        reviewed_rows = []
        for packet in packets:
            assessment = review['assessments'][packet['source_polygon_id']]
            assert assessment['panel_sha256'] == packet['panel_sha256'], 'Visual review is stale'
            packet.update({'visual_status': assessment['status'], 'visual_note': assessment['note']})
            for member in groups[packet['source_polygon_id']]:
                reviewed_rows.append({**member, 'source_impact_group': packet['source_polygon_id'],
                    'group_visual_status': assessment['status'], 'group_visual_note': assessment['note'],
                    'individual_occurrence_day_verified': False, 'verified_negative': False})
        path = OUT / 'reviewed_priority_points.csv'
        with path.open('w', encoding='utf-8-sig', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=list(reviewed_rows[0]))
            writer.writeheader()
            writer.writerows(reviewed_rows)
        summary['visual_status_by_group'] = dict(Counter(p['visual_status'] for p in packets))
        summary['point_review_csv_sha256'] = sha(path)
        summary['source_sha256'] = source_hashes
        (OUT / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k not in ('packets', 'source_sha256')}, indent=2))


if __name__ == '__main__':
    main()
