"""Versioned research grid and evidence links; never infer occurrence or absence."""
import csv
import hashlib
import json
import math
from pathlib import Path

import shapely
from rasterio.warp import transform, transform_geom
from shapely.geometry import shape, mapping
from prepare_polygon_features import block_cells

ROOT = Path(__file__).resolve().parent
OUT = ROOT/'data/processed/assessment_grid'
SIZE = 1000


def unit_id(x, y):
    return f'UTM48N_1km_{x*SIZE}_{y*SIZE}'


def point_cell(x, y):
    """Half-open cells [left,right) x [bottom,top), including exact boundaries."""
    return math.floor(x/SIZE), math.floor(y/SIZE)


def country_cells(country):
    """Keep whole fixed cells with positive country area, never clip unit geometry."""
    left, bottom, right, top = country.bounds
    shapely.prepare(country)
    for x in range(math.floor(left/SIZE), math.ceil(right/SIZE)):
        ys = range(math.floor(bottom/SIZE), math.ceil(top/SIZE))
        cells = shapely.box(x*SIZE, [y*SIZE for y in ys], (x+1)*SIZE, [(y+1)*SIZE for y in ys])
        hits = shapely.intersects(country, cells)
        full = shapely.covers(country, cells)
        for y, cell, hit, covered in zip(ys, cells, hits, full):
            if hit and (covered or cell.intersection(country).area > 0):
                yield x, y, bool(covered)


def write_csv(path, rows, fields):
    with path.open('w', newline='', encoding='utf-8-sig') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def main():
    boundary = ROOT/'data/raw/vietnam.geojson'
    polygons_path = ROOT/'data/processed/polygon_audit/geometry_candidates_wgs84.geojson'
    points_path = ROOT/'data/processed/label_audit/retrospective_candidates.csv'
    reviews_path = ROOT/'data/processed/non_event_review/review_queue.csv'
    polygon_features = ROOT/'data/processed/polygon_features/polygon_static_features.csv'
    inputs = [boundary, polygons_path, points_path, reviews_path, polygon_features,
              Path(__file__).resolve(), ROOT/'prepare_polygon_features.py']
    hashes = {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    version = 'vn_research_1km_utm48_v1_'+hashes[boundary.relative_to(ROOT).as_posix()][:12]
    country = shapely.union_all([shape(transform_geom('EPSG:4326','EPSG:32648',f['geometry']))
                    for f in json.loads(boundary.read_text(encoding='utf-8'))['features']])
    if not country.is_valid:
        raise ValueError('Research boundary invalid; do not silently repair')
    OUT.mkdir(parents=True, exist_ok=True)
    units = list(country_cells(country))
    active = {(x,y) for x,y,_ in units}
    write_csv(OUT/'national_grid.csv',
        ({'grid_version':version, 'unit_id':unit_id(x,y), 'x_min_utm48':x*SIZE,
          'y_min_utm48':y*SIZE, 'size_m':SIZE, 'fully_inside_research_boundary':full,
          'outcome':'UNKNOWN', 'training_ready':False} for x,y,full in units),
        ['grid_version','unit_id','x_min_utm48','y_min_utm48','size_m',
         'fully_inside_research_boundary','outcome','training_ready'])
    print('GRID_UNITS',len(units),flush=True)
    groups = {r['polygon_id']:r['spatial_group'] for r in read_csv(polygon_features)}
    polygons = json.loads(polygons_path.read_text(encoding='utf-8'))['features']
    links, unresolved = [], []
    evidence_cells = set()
    for feature in polygons:
        props = feature['properties']
        geom = shape(transform_geom('EPSG:4326','EPSG:32648',feature['geometry']))
        for x,y in block_cells(geom, SIZE):
            if (x,y) not in active:
                unresolved.append({'record_id':props['polygon_id'],'reason':'polygon_intersection_outside_selected_boundary_grid'})
                continue
            area = geom.intersection(shapely.box(x*SIZE,y*SIZE,(x+1)*SIZE,(y+1)*SIZE)).area
            links.append({'grid_version':version,'unit_id':unit_id(x,y),
                'polygon_id':props['polygon_id'],'inventory_event':props['inventory_event'],
                'associated_year_only':props['publication_associated_year'],
                'intersection_m2':area,'fraction_of_polygon':area/geom.area,
                'spatial_group':groups[props['polygon_id']], 'outcome':'UNKNOWN',
                'binary_label':'','training_ready':False})
            evidence_cells.add((x,y))
    write_csv(OUT/'polygon_cell_relations.csv',links,list(links[0]))
    points = read_csv(points_path)
    xx,yy = transform('EPSG:4326','EPSG:32648', [float(r['longitude']) for r in points],
                      [float(r['latitude']) for r in points])
    point_links = []
    for row,x,y in zip(points,xx,yy):
        cell = point_cell(x,y)
        if cell not in active:
            unresolved.append({'record_id':row['record_id'],'reason':'point_outside_selected_boundary_grid'})
            continue
        evidence_cells.add(cell)
        point_links.append({'grid_version':version,'unit_id':unit_id(*cell),
            'record_id':row['record_id'], 'occurrence_date_start':row['occurrence_date_start'],
            'occurrence_date_end_inclusive':row['occurrence_date_end_inclusive'],
            'occurrence_timezone':row['occurrence_timezone'], 'date_evidence':row['date_evidence'],
            'reported_location_uncertainty_m':row['reported_location_uncertainty_m'],
            'spatial_policy':'COORDINATE_CELL_ONLY_NOT_VERIFIED_EVENT_CELL',
            'outcome':'UNKNOWN','binary_label':'','training_ready':False})
    write_csv(OUT/'point_coordinate_cell_relations.csv',point_links,list(point_links[0]))
    # Read-only links to the original, protected human review queue; no copied editable queue.
    review_links = []
    for row in read_csv(reviews_path):
        prefix,x,y = row['unit_id'].rsplit('_',2)
        if prefix != 'UTM48N_1km' or int(x)%SIZE or int(y)%SIZE:
            raise ValueError('Review queue uses a different grid')
        cell = (int(x)//SIZE,int(y)//SIZE)
        if cell not in active:
            unresolved.append({'record_id':row['review_id'],'reason':'review_cell_outside_selected_boundary_grid'})
            continue
        evidence_cells.add(cell)
        review_links.append({'grid_version':version,'unit_id':row['unit_id'],
            'review_id':row['review_id'],'source_queue':'data/processed/non_event_review/review_queue.csv',
            'outcome_at_generation':row['outcome'],'verified_non_event_at_generation':row['verified_non_event']})
    write_csv(OUT/'existing_review_cell_links.csv',review_links,list(review_links[0]))
    write_csv(OUT/'unresolved_relations.csv',unresolved,['record_id','reason'])
    display = [{'type':'Feature','geometry':transform_geom('EPSG:32648','EPSG:4326',
                    mapping(shapely.box(x*SIZE,y*SIZE,(x+1)*SIZE,(y+1)*SIZE))),
                'properties':{'unit_id':unit_id(x,y),'grid_version':version,'outcome':'UNKNOWN'}}
                for x,y in sorted(evidence_cells)]
    (OUT/'evidence_cells_wgs84.geojson').write_text(json.dumps({'type':'FeatureCollection','features':display}))
    summary = {'grid_version':version,'crs':'EPSG:32648','size_m':SIZE,
        'national_research_grid_cells':len(units),
        'partial_boundary_cells':sum(not full for _,_,full in units),
        'evidence_linked_cells':len(evidence_cells),'polygon_relations':len(links),
        'polygon_records_linked':len({r['polygon_id'] for r in links}),
        'point_coordinate_relations':len(point_links),'existing_review_links':len(review_links),
        'unresolved_relations':len(unresolved),'binary_labels_generated':0,'training_ready':False,
        'unit_policy':'Fixed 1km squares, origin (0,0), positive-area intersection with research boundary. Whole squares retained. Research v1 resolution, not scientifically validated optimal units or official territorial coverage.',
        'evidence_policy':'Polygon overlap is inventory evidence, not event time/causal mechanism verification. Point coordinate cell ignores uncertainty extent; not confirmed unit assignment. Unreported cells stay UNKNOWN. No calendar date converted to UTC forecast target.',
        'split_policy':'No split assigned. Polygon 10km spatial groups are source references, not a complete fixed-grid split plan. Require buffer and event holdouts.',
        'source_sha256':hashes}
    summary['output_sha256']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(OUT.iterdir())
                             if p.is_file() and p.name!='summary.json'}
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2))
    print(json.dumps({k:v for k,v in summary.items() if not k.endswith('sha256')},indent=2),flush=True)


if __name__ == '__main__':
    main()
