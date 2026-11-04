"""Validate pinned visual screening and independently sample SCL source pixels."""
import csv
import hashlib
import json
import math
from collections import Counter
from datetime import datetime
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image, ImageDraw
from rasterio.warp import transform

ROOT = Path(__file__).resolve().parent
OUT = ROOT/'data/processed/nha_trang_point_review'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def csv_read(path):
    with path.open(encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def verify_hashes(pins):
    for name, expected in pins.items():
        assert sha(ROOT/name) == expected, name


def reproduce_focus(queue, summary, indices):
    assets = {}
    for meta in summary['previews']:
        with rasterio.open(ROOT/meta['path']) as ds:
            assets[meta['item_id']] = np.moveaxis(ds.read(), 0, 2), ds.transform
    for page in range(math.ceil(len(indices)/4)):
        canvas = Image.new('RGB', (1260,720), 'white')
        draw = ImageDraw.Draw(canvas)
        draw.text((8,8), 'Native Sentinel-2 10 m RGB | 600 m context | Yellow ring: source point candidate', fill='black')
        for k,n in enumerate(indices[page*4:page*4+4]):
            r = queue[n-1]
            x,y = transform('EPSG:4326','EPSG:32648',[float(r['longitude'])],[float(r['latitude'])])
            ox,oy = (k%2)*630, 35+(k//2)*340
            draw.text((ox+8,oy), f'{n:03d} '+r['source_id'], fill='black')
            for col,side in enumerate(['before','after']):
                a,t = assets[r[side+'_item_id']]
                px,py = (~t)*(x[0],y[0])
                c,rr = int(px),int(py)
                image = Image.fromarray(a[rr-30:rr+30,c-30:c+30]).resize((300,300),Image.Resampling.NEAREST)
                canvas.paste(image,(ox+5+col*310,oy+30))
                cx,cy = ox+5+col*310+(px-c+30)*5, oy+30+(py-rr+30)*5
                draw.ellipse((cx-10,cy-10,cx+10,cy+10),outline='yellow',width=1)
                draw.text((ox+5+col*310,oy+15),r[side+'_sensing_time_utc'][:10],fill='black')
        canvas.save(OUT/f'focus_{page+1:02d}.png')


def main():
    summary_path = OUT/'summary.json'
    review_path = ROOT/'nha_trang_visual_review.json'
    summary = json.loads(summary_path.read_text())
    review = json.loads(review_path.read_text())
    regional_path = ROOT/'nha_trang_regional_evidence.json'
    regional = json.loads(regional_path.read_text())
    evidence_paths = []
    for source in regional['sources']:
        body = ROOT/source['body_file']
        assert sha(body) == source['body_sha256']
        assert '18/11' in body.read_text(encoding='utf-8')
        evidence_paths.append(body)
    assert sha(summary_path) == review['upstream_summary_sha256']
    verify_hashes(summary['source_sha256'])
    verify_hashes(summary['output_sha256'])
    verify_hashes(review['reviewed_contact_sheets'])
    verify_hashes(review['reviewed_focus_sheets'])
    queue = csv_read(OUT/'point_review_queue.csv')
    notes = {r['source_id']: r for r in review['point_reviews']}
    assert len(queue) == len(notes) == len(review['point_reviews']) == 207
    assert {r['source_id'] for r in queue} == set(notes)
    allowed = {'VISUAL_NEW_EXPOSURE_NEAR_PIN','HOLD_CLOUD_HAZE_OR_DARK_REGION',
               'HOLD_PREEXISTING_OR_CONSTRUCTION_AMBIGUITY','HOLD_UNRESOLVED_AT_10M'}
    assert all(r['visual_status'] in allowed and r['note'] for r in notes.values())
    grid_path = ROOT/'data/processed/assessment_grid/national_grid.csv'
    grid = {r['unit_id']: r for r in csv_read(grid_path)}
    xx,yy = transform('EPSG:4326','EPSG:32648',
                      [float(r['longitude']) for r in queue],[float(r['latitude']) for r in queue])
    joined = []
    for row,x,y in zip(queue,xx,yy):
        note = notes[row['source_id']]
        assert int(row['point_index']) == note['point_index']
        assert all(row[side+'_item_id'] == note[side+'_item_id'] for side in ['before','after'])
        assert not any(note[key] for key in ['verified_positive','verified_negative','training_ready'])
        uid = f'UTM48N_1km_{math.floor(x/1000)*1000}_{math.floor(y/1000)*1000}'
        assert uid in grid
        gap = (datetime.fromisoformat(row['after_sensing_time_utc'].replace('Z','+00:00'))-
               datetime.fromisoformat(row['before_sensing_time_utc'].replace('Z','+00:00'))).total_seconds()/86400
        joined.append({**row, 'point_index':int(row['point_index']),
                       'longitude':float(row['longitude']),'latitude':float(row['latitude']),
                       'inside_published_extent':row['inside_published_extent']=='True',
                       'both_cores_visible_land_95pct':row['both_cores_visible_land_95pct']=='True',
                       'visual_status':note['visual_status'], 'visual_note':note['note'],
                       'unit_id':uid,'grid_version':grid[uid]['grid_version'],
                       'point_distance_to_grid_edge_m':min(x%1000,1000-x%1000,y%1000,1000-y%1000),
                       'image_pair_gap_days':gap,
                       'point_specific_occurrence_day_verified':False,
                       'binary_label':None,'training_ready':False})
    # Independent QA: directly sample each selected source raster at metric disk
    # pixel centers. Do not call the production crop/reproject/core-index helpers.
    scores = {(r['item_id'],r['source_id']):r for r in csv_read(OUT/'point_scene_quality.csv')}
    assert len(scores) == 207*18
    centers = []
    with rasterio.open(ROOT/summary['previews'][0]['path']) as ds:
        xs = ds.transform.c + 10 + 20*np.arange(ds.width//2)
        ys = ds.transform.f - 10 - 20*np.arange(ds.height//2)
    for x,y in zip(xx,yy):
        xc,yc = xs[np.abs(xs-x)<=100],ys[np.abs(ys-y)<=100]
        gx,gy = np.meshgrid(xc,yc)
        keep = (gx-x)**2+(gy-y)**2 <= 100**2
        centers.append((gx[keep],gy[keep]))
    checked = 0
    for meta in summary['previews']:
        path = ROOT/'data/raw/nha_trang_point_review/scl'/(meta['item_id']+'.tif')
        with rasterio.open(path) as ds:
            for row,(x,y) in zip(queue,centers):
                sx,sy = transform('EPSG:32648',ds.crs,x.tolist(),y.tolist())
                values = np.array([v[0] for v in ds.sample(zip(sx,sy))])
                expected = scores[meta['item_id'],row['source_id']]
                assert len(values) == int(expected['core_pixels'])
                assert abs(np.isin(values,[4,5]).mean()-float(expected['visible_land_fraction'])) < 1e-12
                checked += 1
    reproduce_focus(queue,summary,review['focus_point_indices'])
    verify_hashes(review['reviewed_focus_sheets'])
    output = OUT/'visually_reviewed_points.csv'
    with output.open('w',encoding='utf-8-sig',newline='') as handle:
        writer = csv.DictWriter(handle,fieldnames=list(joined[0]))
        writer.writeheader()
        writer.writerows(joined)
    candidates = [r for r in joined if r['visual_status']=='VISUAL_NEW_EXPOSURE_NEAR_PIN']
    geo_path = OUT/'screened_points.geojson'
    geo_path.write_text(json.dumps({'type':'FeatureCollection','features':[
        {'type':'Feature','geometry':{'type':'Point','coordinates':[r['longitude'],r['latitude']]},
         'properties':r} for r in joined]},indent=2),encoding='utf-8')
    qa = {'points_visually_screened':len(joined),'contact_sheets_reviewed':len(review['reviewed_contact_sheets']),
          'visual_status_counts':dict(Counter(r['visual_status'] for r in joined)),
          'candidate_point_cells':len({r['unit_id'] for r in candidates}),
          'all_point_cells':len({r['unit_id'] for r in joined}),
          'new_exposure_candidates_with_both_scl_cores_at_least_95pct':sum(r['both_cores_visible_land_95pct'] for r in candidates),
          'held_points_despite_both_scl_cores_at_least_95pct':sum(r['both_cores_visible_land_95pct'] for r in joined if r['visual_status']!='VISUAL_NEW_EXPOSURE_NEAR_PIN'),
          'candidate_points_within_100m_of_grid_edge':sum(r['point_distance_to_grid_edge_m']<100 for r in candidates),
          'all_pairs_gap_days_min':min(r['image_pair_gap_days'] for r in joined),
          'all_pairs_gap_days_max':max(r['image_pair_gap_days'] for r in joined),
          'selected_scene_point_core_checks_direct_from_source':checked,
          'focus_sheets_reproduced_and_hash_equal':len(review['reviewed_focus_sheets']),
          'training_labels_created':0,'training_ready':False,
          'source_sha256':{p.relative_to(ROOT).as_posix():sha(p) for p in
                           [summary_path,review_path,grid_path,regional_path,*evidence_paths,Path(__file__).resolve()]},
          'output_sha256':{p.relative_to(ROOT).as_posix():sha(p) for p in [output,geo_path]}}
    (OUT/'visual_review_qa.json').write_text(json.dumps(qa,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in qa.items() if k not in ['source_sha256','output_sha256']},indent=2))


if __name__ == '__main__':
    main()
