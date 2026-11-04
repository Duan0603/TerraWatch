"""Audit a public 2018 impact map; spatial correspondence is not a train label."""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from rasterio.warp import transform_geom
from shapely.geometry import mapping, shape
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parent
RAW = ROOT / 'data/raw/nha_trang_mapping_leads'
OUT = ROOT / 'data/processed/pgis_nha_trang_audit'
SOURCE = 'https://www.p-gis.com/2018/11/vu-sat-lo-at-o-nha-trang-ngay-18-11-2018.html'
QUEUE_SHA = '7d72827ef01a0e94646fd9f1da74755dcc3502ccf22925af1769f2b9e5e00af1'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_csv(path, rows):
    with path.open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    inputs = [RAW / n for n in ('pgis_nha_trang_20181121.html', 'giscloud_map.json',
              'giscloud_layers.json', 'damages_features_wgs84.json',
              'damages_features_receipt.json')]
    points_path = ROOT / 'data/processed/nha_trang_point_review/screened_points.geojson'
    temporal_path = ROOT / 'data/processed/nha_trang_temporal_review/reviewed_temporal_candidates.csv'
    queue = ROOT / 'data/processed/non_event_review/review_queue.csv'
    assert sha(queue) == QUEUE_SHA, 'Original UNKNOWN queue changed'
    inputs += [points_path, temporal_path, queue]
    pin_path = ROOT / 'pgis_nha_trang_source_pins.json'
    pins = json.loads(pin_path.read_text(encoding='utf-8'))
    for path in inputs:
        assert sha(path) == pins[path.relative_to(ROOT).as_posix()], path
    layers = json.loads((RAW / 'giscloud_layers.json').read_text(encoding='utf-8'))['data']
    layer = next(x for x in layers if str(x['id']) == '2551765')
    styles = json.loads(layer['styles'])
    legend = {s['expression'].split("'")[1]: s['label'] for s in styles}
    payload = json.loads((RAW / 'damages_features_wgs84.json').read_text(encoding='utf-8'))
    assert payload['total'] == len(payload['data']) == 48
    polygons, projected, rows = [], [], []
    for feature in payload['data']:
        geom = shape(feature['__geometry'])
        assert geom.geom_type == 'Polygon' and geom.is_valid and not geom.is_empty
        assert 108 < geom.bounds[0] < geom.bounds[2] < 110
        assert 11 < geom.bounds[1] < geom.bounds[3] < 13
        metric = shape(transform_geom('EPSG:4326', 'EPSG:32648', mapping(geom)))
        category = feature['data']['name']
        assert category in legend
        props = {'source_feature_id': feature['__id'], 'source_map_id': 944166,
                 'source_layer_id': 2551765, 'category_raw': category,
                 'category_legend': legend[category], 'area_ha_utm48': metric.area / 10000,
                 'source_article_event_day': '2018-11-18',
                 'individual_occurrence_day_verified': False, 'binary_label': None,
                 'training_ready': False, 'license_status': 'UNVERIFIED',
                 'source_url': SOURCE}
        polygons.append({'type': 'Feature', 'properties': props, 'geometry': mapping(geom)})
        projected.append((props, metric))
        rows.append(props)
    assert len(set(str(r['source_feature_id']) for r in rows)) == 48
    (OUT / 'source_impact_polygons.geojson').write_text(
        json.dumps({'type': 'FeatureCollection', 'features': polygons}, ensure_ascii=False, indent=2),
        encoding='utf-8')
    write_csv(OUT / 'polygon_inventory.csv', rows)
    points = json.loads(points_path.read_text(encoding='utf-8'))['features']
    assert len(points) == 207
    temporal = {r['source_id']: r for r in csv.DictReader(temporal_path.open(encoding='utf-8-sig'))}
    union = unary_union([g for p, g in projected])
    associations = []
    for feature in points:
        props = feature['properties']
        geom = shape(transform_geom('EPSG:4326', 'EPSG:32648', feature['geometry']))
        contains = [p for p, g in projected if g.covers(geom)]
        nearest_props, nearest_geom = min(projected, key=lambda pg: pg[1].distance(geom))
        associations.append({'source_id': props['source_id'], 'point_index': props['point_index'],
            'longitude': props['longitude'], 'latitude': props['latitude'],
            'unit_id': props['unit_id'], 'prior_visual_status': props['visual_status'],
            'prior_temporal_status': temporal.get(props['source_id'], {}).get('temporal_visual_status', ''),
            'inside_any_impact_polygon': bool(contains),
            'inside_category_1': any(p['category_raw'] == '1' for p in contains),
            'inside_category_2': any(p['category_raw'] == '2' for p in contains),
            'containing_feature_ids': '|'.join(str(p['source_feature_id']) for p in contains),
            'nearest_feature_id': nearest_props['source_feature_id'],
            'distance_to_impact_polygon_m': union.distance(geom),
            'same_failure_verified': False, 'binary_label': None, 'training_ready': False})
    write_csv(OUT / 'point_polygon_correspondence.csv', associations)
    # Overview only: no raster registration or manual outline is inferred.
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as PlotPolygon
    fig, ax = plt.subplots(figsize=(9, 10))
    colors = {'1': '#d97706', '2': '#c026d3'}
    for p, g in projected:
        xy = list(g.exterior.coords)
        ax.add_patch(PlotPolygon(xy, closed=True, facecolor=colors[p['category_raw']],
                                edgecolor=colors[p['category_raw']], alpha=.4))
    for inside, color, title in [(False, '#64748b', 'Inventory point outside mapped impacts'),
                                  (True, '#dc2626', 'Inventory point inside mapped impacts')]:
        selected = [f for f, r in zip(points, associations) if r['inside_any_impact_polygon'] == inside]
        geoms = [shape(transform_geom('EPSG:4326', 'EPSG:32648', f['geometry'])) for f in selected]
        ax.scatter([g.x for g in geoms], [g.y for g in geoms], s=13, c=color, label=title)
    ax.set(xlabel='Easting (m, EPSG:32648)', ylabel='Northing (m, EPSG:32648)',
           title='Nha Trang: 2018 public impact map vs inventory points\nOrange: slide/mud burial; magenta: affected housing')
    ax.set_aspect('equal')
    ax.ticklabel_format(style='plain', useOffset=False)
    ax.legend(loc='lower left', fontsize=8)
    fig.text(.05, .015, 'Sources: P-GIS / GIS Cloud map 944166; Amatya et al. / Figshare 14199227.\nSpatial correspondence only; no verified daily labels or negatives.', fontsize=8)
    fig.tight_layout(rect=(0, .06, 1, 1))
    fig.savefig(OUT / 'spatial_correspondence.png', dpi=160)
    plt.close(fig)
    summary = {'source_url': SOURCE, 'public_api': 'https://editor.giscloud.com/rest/1/maps/944166/layers.json',
        'legend': legend, 'polygon_count': len(rows),
        'category_counts': dict(Counter(r['category_raw'] for r in rows)),
        'all_geometries_valid': True, 'union_area_ha_utm48': union.area / 10000,
        'points_compared': len(associations),
        'points_inside_any_polygon': sum(r['inside_any_impact_polygon'] for r in associations),
        'points_inside_category_1': sum(r['inside_category_1'] for r in associations),
        'points_inside_category_2': sum(r['inside_category_2'] for r in associations),
        'points_within_100m_including_inside': sum(r['distance_to_impact_polygon_m'] <= 100 for r in associations),
        '15day_candidates_inside_any_polygon': sum(r['inside_any_impact_polygon'] and
            r['prior_temporal_status'] == 'POSSIBLE_APPEARANCE_INTERVAL_15D' for r in associations),
        'verified_next24h_labels_added': 0, 'verified_negatives_added': 0,
        'unknown_queue_preserved_sha256': sha(queue), 'source_sha256': pins,
        'output_sha256': {p.name: sha(p) for p in OUT.iterdir() if p.name in
            ('source_impact_polygons.geojson', 'polygon_inventory.csv',
             'point_polygon_correspondence.csv', 'spatial_correspondence.png')},
        'cautions': ['Impact/deposition polygons do not necessarily include initiation points.',
            '100 m is a search radius, not measured positional accuracy.',
            'Spatial proximity does not verify the same failure or occurrence day.',
            'Article imagery dates are 16/21 November; northern layer metadata says 02/21 November.',
            'No per-feature timestamp, monitored absence, or dataset reuse license verified.',
            'Rendered Planet request returned a 1x1 transparent image; no usable raster acquired.']}
    (OUT / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k not in ('source_sha256', 'cautions')}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    main()
