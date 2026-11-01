"""Select review cells inside source imagery footprints; outcome remains UNKNOWN.
Distance from known initiation points is a selection filter, NOT proof of absence.
"""
import csv
import hashlib
import json
from pathlib import Path
import numpy as np
import shapefile
import shapely
from rasterio.warp import transform
from shapely.ops import transform as geometry_transform

ROOT = Path(__file__).resolve().parent
OUT = ROOT/'data/processed/non_event_review'


def protect_completed_reviews(path):
    if not path.exists():
        return
    with path.open(encoding='utf-8-sig',newline='') as f:
        for row in csv.DictReader(f):
            reviewed = any(row.get(key,'').strip() for key in ['reviewer','observation_start_utc',
                'observation_end_utc','cloud_free_full_unit_verified','detection_limit_evidence',
                'independent_review_evidence_url','review_notes'])
            if reviewed or row.get('outcome') != 'UNKNOWN' or row.get('verified_non_event') != 'False':
                raise ValueError('Existing review queue contains review evidence; refusing to overwrite. Preserve it and choose a separate output directory.')


def project(geometry, source, target):
    return geometry_transform(lambda x,y,z=None: transform(source,target,x,y), geometry)


def main():
    protect_completed_reviews(OUT/'review_queue.csv')
    OUT.mkdir(parents=True,exist_ok=True)
    path = next((ROOT/'data/raw/lower_mekong_original').rglob('Footprint.shp'))
    windows = json.loads((ROOT/'lower_mekong_event_windows.json').read_text())
    country_path = ROOT/'data/raw/vietnam.geojson'
    country = shapely.union_all([shapely.geometry.shape(f['geometry']) for f in json.loads(country_path.read_text())['features']])
    country = project(country,'EPSG:4326','EPSG:32648')
    points_path = ROOT/'data/processed/label_audit/all_audited_records.csv'
    with points_path.open(encoding='utf-8-sig',newline='') as f:
        rows = [r for r in csv.DictReader(f) if r['coordinate_valid']=='True']
    x,y = transform('EPSG:4326','EPSG:32648',[float(r['longitude']) for r in rows],[float(r['latitude']) for r in rows])
    tree = shapely.STRtree(shapely.points(x,y))
    districts = {}
    for item in shapefile.Reader(str(path)).iterShapeRecords():
        district = item.record.as_dict()['District']
        if district in windows['districts']:
            districts.setdefault(district,[]).append(project(shapely.geometry.shape(item.shape.__geo_interface__),'EPSG:4326','EPSG:32648'))
    features, queue = [], []
    rng = np.random.default_rng(42)
    for district,geometries in sorted(districts.items()):
        area = shapely.union_all(geometries).intersection(country)
        left,bottom,right,top = area.bounds
        candidates = []
        for x in range(int(left//1000)*1000,int(right)+1,1000):
            for y in range(int(bottom//1000)*1000,int(top)+1,1000):
                cell = shapely.box(x,y,x+1000,y+1000)
                if not area.covers(cell):
                    continue
                if len(tree.query(cell,predicate='dwithin',distance=1000)):
                    continue
                candidates.append((x,y,cell))
        chosen = sorted(rng.choice(len(candidates),size=min(20,len(candidates)),replace=False).tolist())
        for index in chosen:
            x,y,cell = candidates[index]
            unit_id = f'UTM48N_1km_{x}_{y}'
            a,b = windows['districts'][district]
            row = {'review_id':district.replace(' ','_')+'_'+unit_id,'unit_id':unit_id,'district':district,
                'associated_date_start':a,'associated_date_end_inclusive':b,
                'outcome':'UNKNOWN','verified_non_event':False,
                'source_footprint':'https://doi.org/10.6084/m9.figshare.14199227',
                'selection_policy':'1km cell fully in imagery footprint and research boundary; >1km from all known points; NOT absence evidence',
                'reviewer':'','observation_start_utc':'','observation_end_utc':'',
                'cloud_free_full_unit_verified':'','detection_limit_evidence':'','independent_review_evidence_url':'','review_notes':''}
            queue.append(row)
            features.append({'type':'Feature','geometry':shapely.geometry.mapping(project(cell,'EPSG:32648','EPSG:4326')),'properties':row})
    if not queue:
        raise ValueError('No review cells selected')
    with (OUT/'review_queue.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f,fieldnames=list(queue[0])); writer.writeheader(); writer.writerows(queue)
    (OUT/'review_cells.geojson').write_text(json.dumps({'type':'FeatureCollection','features':features}),encoding='utf-8')
    sources = [path,path.with_suffix('.dbf'),path.with_suffix('.prj'),country_path,points_path,ROOT/'lower_mekong_event_windows.json']
    summary = {'review_cells':len(queue),'districts':sorted({r['district'] for r in queue}),
        'verified_negative_labels':0,'training_ready':False,
        'warning':'An imagery footprint and distance from reports do not establish absence. All outcomes remain UNKNOWN.',
        'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}}
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print('REVIEW_QUEUE',len(queue),'unknown cells;',len(summary['districts']),'districts; zero negatives generated.')


if __name__ == '__main__':
    main()
