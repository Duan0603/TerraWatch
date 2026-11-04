"""Audit published imagery extents, not observed absence or dated truth labels."""
import csv
import hashlib
import io
import json
import math
import statistics
import zipfile
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import shapefile
from rasterio.crs import CRS
from rasterio.warp import transform_geom
from shapely.geometry import box, mapping, shape
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'data/processed/lmr_footprint_audit'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_csv(path, rows):
    with path.open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def read_shapes(archive, name):
    prefix = 'Landslides_LMR/' + name
    assert CRS.from_wkt(archive.read(prefix + '.prj').decode()).to_epsg() == 4326
    reader = shapefile.Reader(shp=io.BytesIO(archive.read(prefix + '.shp')),
                              shx=io.BytesIO(archive.read(prefix + '.shx')),
                              dbf=io.BytesIO(archive.read(prefix + '.dbf')))
    return [(dict(r.record.as_dict(), source_row=i), shape(r.shape.__geo_interface__))
            for i, r in enumerate(reader.iterShapeRecords())]


def main():
    source = ROOT / 'data/raw/Landslides_LMR.zip'
    metadata_path = ROOT / 'data/raw/lmr_footprint_audit/article_metadata.json'
    metadata = json.loads(metadata_path.read_text(encoding='utf-8'))
    assert metadata['id'] == 14199227 and metadata['version'] == 1
    file = next(f for f in metadata['files'] if f['name'] == source.name)
    assert hashlib.md5(source.read_bytes()).hexdigest() == file['computed_md5']
    review_path = ROOT / 'lmr_image_date_review.json'
    review = json.loads(review_path.read_text(encoding='utf-8'))
    paper = ROOT / 'data/raw/lower_mekong_paper.pdf'
    paper_text = ROOT / 'data/raw/lower_mekong_paper_text.txt'
    assert digest(paper) == review['paper_sha256']
    assert digest(paper_text) == review['paper_text_sha256']
    text = paper_text.read_text(encoding='utf-8')
    reviews = {r['district']: r for r in review['rows']}
    assert len(reviews) == len(review['rows']) == 15
    for r in reviews.values():
        # Evidence pins plus checks of each manually transcribed source date.
        lines = [line for line in text.splitlines() if r['district'] in line and 'Vietnam' in line]
        assert any(all(date.fromisoformat(d).strftime('%m/%d/%Y').lstrip('0').replace('/0', '/')
                       in line for d in r['pre_dates'] + r['post_dates']) for line in lines)
    with zipfile.ZipFile(source) as archive:
        assert archive.testzip() is None
        footprints = read_shapes(archive, 'Footprint')
        all_points = read_shapes(archive, 'Landslides_LMR')
    points = [(a, g) for a, g in all_points if a['Country'] == 'Vietnam']
    assert {a['District'] for a, _ in points} == set(reviews)
    assert all(g.is_valid and not g.is_empty for _, g in footprints + points)
    footprint_groups = defaultdict(list)
    for attrs, geom in footprints:
        if attrs['District'] in reviews:
            footprint_groups[attrs['District']].append(geom)
    point_groups = defaultdict(list)
    for attrs, geom in points:
        point_groups[attrs['District']].append((attrs, geom))
    grid_path = ROOT / 'data/processed/assessment_grid/national_grid.csv'
    with grid_path.open(encoding='utf-8-sig', newline='') as handle:
        grid = {r['unit_id']: r for r in csv.DictReader(handle)}
    versions = {r['grid_version'] for r in grid.values()}
    assert len(versions) == 1
    grid_version = versions.pop()
    rows, relations, features, outside = [], [], [], []
    for district, r in sorted(reviews.items()):
        extent = unary_union(footprint_groups[district])
        assert extent.is_valid and not extent.is_empty
        projected = shape(transform_geom('EPSG:4326', 'EPSG:32648', mapping(extent)))
        counts = Counter()
        inside = 0
        for attrs, geom in point_groups[district]:
            assert attrs['Year'] == date.fromisoformat(r['pre_dates'][0]).year or (
                date.fromisoformat(r['pre_dates'][0]).year <= attrs['Year'] <=
                date.fromisoformat(r['post_dates'][-1]).year)
            inside += extent.covers(geom)
            p = shape(transform_geom('EPSG:4326', 'EPSG:32648', mapping(geom)))
            counts[(math.floor(p.x / 1000), math.floor(p.y / 1000))] += 1
            if not extent.covers(geom):
                outside.append({'source_id': f"figshare14199227:row{attrs['source_row']}",
                                'district': district, 'longitude': geom.x, 'latitude': geom.y,
                                'distance_to_same_district_extent_m_utm48': p.distance(projected),
                                'status': 'POINT_OUTSIDE_PUBLISHED_IMAGERY_EXTENT_REQUIRES_REVIEW',
                                'binary_label': '', 'training_ready': False})
        left, bottom, right, top = projected.bounds
        local = []
        for x in range(math.floor(left / 1000), math.ceil(right / 1000)):
            for y in range(math.floor(bottom / 1000), math.ceil(top / 1000)):
                uid = f'UTM48N_1km_{x * 1000}_{y * 1000}'
                if uid not in grid:
                    continue
                area = projected.intersection(box(x*1000, y*1000, (x+1)*1000, (y+1)*1000)).area
                if area <= 1e-5:
                    continue
                assert area <= 1e6 * (1 + 1e-9)
                local.append({'district': district, 'grid_version': grid_version,
                              'unit_id': uid, 'imagery_extent_fraction': area / 1e6,
                              'source_initiation_point_count': counts[x, y],
                              'visible_surface_fraction': '', 'binary_label': '',
                              'observation_status': 'UNVERIFIED_IMAGERY_EXTENT_ONLY',
                              'training_ready': False})
        relations.extend(local)
        gap_min = (date.fromisoformat(min(r['post_dates'])) - date.fromisoformat(max(r['pre_dates']))).days
        gap_max = (date.fromisoformat(max(r['post_dates'])) - date.fromisoformat(min(r['pre_dates']))).days
        row = {'district': district, 'footprint_features': len(footprint_groups[district]),
               'extent_union_km2_utm48': projected.area / 1e6,
               'source_points': len(point_groups[district]), 'points_inside_same_district_extent': inside,
               'points_outside_same_district_extent': len(point_groups[district]) - inside,
               'pre_dates': ';'.join(r['pre_dates']), 'post_dates': ';'.join(r['post_dates']),
               'image_gap_min_days': gap_min, 'image_gap_max_days': gap_max,
               'national_cells_intersecting_extent': len(local),
               'cells_extent_at_least_95pct': sum(a['imagery_extent_fraction'] >= .95 for a in local),
               'cells_with_no_same_district_source_point': sum(a['source_initiation_point_count'] == 0 for a in local),
               'binary_label': '', 'training_ready': False}
        rows.append(row)
        features.append({'type': 'Feature', 'geometry': mapping(extent), 'properties': row})
    OUT.mkdir(parents=True, exist_ok=True)
    write_csv(OUT/'district_coverage.csv', rows)
    write_csv(OUT/'grid_extent_relations.csv', relations)
    write_csv(OUT/'points_outside_extents.csv', outside)
    (OUT/'vietnam_imagery_extents.geojson').write_text(json.dumps(
        {'type': 'FeatureCollection', 'features': features}, indent=2), encoding='utf-8')
    inputs = [source, metadata_path, review_path, paper, paper_text, grid_path, Path(__file__).resolve()]
    summary = {'dataset_doi': '10.6084/m9.figshare.14199227', 'dataset_version': 1,
               'license': metadata['license'], 'all_source_points': len(all_points),
               'vietnam_source_points': len(points), 'vietnam_districts': len(rows),
               'all_source_footprints': len(footprints),
               'vietnam_source_footprints': sum(r['footprint_features'] for r in rows),
               'district_grid_relations': len(relations),
               'unique_national_cells': len({r['unit_id'] for r in relations}),
               'points_outside_same_district_extent': sum(r['points_outside_same_district_extent'] for r in rows),
               'outside_point_distance_median_m': statistics.median(r['distance_to_same_district_extent_m_utm48'] for r in outside),
               'outside_point_distance_max_m': max(r['distance_to_same_district_extent_m_utm48'] for r in outside),
               'outside_points_more_than_100m': sum(r['distance_to_same_district_extent_m_utm48'] > 100 for r in outside),
               'shortest_imagery_gap_days': min(r['image_gap_min_days'] for r in rows),
               'grid_version': grid_version, 'source_points_new_to_existing_inventory': 'NOT_CLAIMED',
               'verified_negative_labels_created': 0, 'verified_positive_labels_created': 0,
               'training_ready': False,
               'limitations': ['Footprint has district/satellite only: dates are district-level paper Table 2.',
                              'No per-footprint scene identifier/date, cloud mask or per-cell completeness audit.',
                              'No source point in a cell does not establish absence, including runout from another cell.',
                              'Image interval is not the occurrence window or an as-issued predictor.'],
               'source_sha256': {p.relative_to(ROOT).as_posix(): digest(p) for p in inputs},
               'output_sha256': {p.relative_to(ROOT).as_posix(): digest(p) for p in
                                 [OUT/'district_coverage.csv', OUT/'grid_extent_relations.csv',
                                  OUT/'vietnam_imagery_extents.geojson', OUT/'points_outside_extents.csv']}}
    (OUT/'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in summary.items() if k not in {'source_sha256', 'output_sha256', 'limitations'}}, indent=2))


if __name__ == '__main__':
    main()
