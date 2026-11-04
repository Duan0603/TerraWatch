"""Prepare nearer-date image evidence for screened surface-change candidates."""
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from PIL import Image, ImageDraw
from rasterio.warp import transform

import prepare_event_imagery_review as imagery
import prepare_observation_review as obs

ROOT = Path(__file__).resolve().parent
BASE = ROOT/'data/processed/nha_trang_point_review'
RAW = ROOT/'data/raw/nha_trang_temporal_review'
OUT = ROOT/'data/processed/nha_trang_temporal_review'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_csv(path):
    with path.open(encoding='utf-8-sig',newline='') as handle:
        return list(csv.DictReader(handle))


def main():
    (OUT/'previews').mkdir(parents=True,exist_ok=True)
    (OUT/'contact_sheets').mkdir(exist_ok=True)
    upstream_path = BASE/'summary.json'
    upstream = json.loads(upstream_path.read_text())
    qa_path = BASE/'visual_review_qa.json'
    qa = json.loads(qa_path.read_text())
    for section in [upstream,qa]:
        for group in ['source_sha256','output_sha256']:
            for name,h in section[group].items():
                assert sha(ROOT/name) == h, name
    points = [r for r in read_csv(BASE/'visually_reviewed_points.csv')
              if r['visual_status']=='VISUAL_NEW_EXPOSURE_NEAR_PIN']
    assert len(points)==88
    quality_path = BASE/'point_scene_quality.csv'
    scores = pd.read_csv(quality_path)
    catalog_path = ROOT/'data/raw/nha_trang_point_review/sentinel_catalog.json'
    catalog = json.loads(catalog_path.read_text())
    items = {i['id']:i for i in catalog['items']}
    rows = []
    for point in points:
        row = {k:point[k] for k in ['point_index','source_id','longitude','latitude','unit_id']}
        eligible = True
        for side in ['before','after']:
            candidates = scores[(scores.source_id==point['source_id']) & (scores.side==side) &
                                (scores.visible_land_fraction>=.95)].sort_values('sensing_time_utc',ascending=side!='before')
            if candidates.empty:
                eligible = False
                chosen = scores[(scores.source_id==point['source_id']) &
                                (scores.item_id==point[side+'_item_id'])].iloc[0]
            else:
                chosen = candidates.iloc[0]
            row.update({side+'_item_id':chosen.item_id,side+'_sensing_time_utc':chosen.sensing_time_utc,
                        side+'_visible_land_fraction':float(chosen.visible_land_fraction)})
        row['both_nearer_cores_scl_land_95pct'] = eligible
        row['baseline_before_item_id'] = point['before_item_id']
        row['baseline_before_time_utc'] = point['before_sensing_time_utc']
        row['baseline_pair_gap_days'] = float(point['image_pair_gap_days'])
        row['nearer_pair_gap_days'] = (pd.Timestamp(row['after_sensing_time_utc'])-
                                      pd.Timestamp(row['before_sensing_time_utc'])).total_seconds()/86400
        row['binary_label'] = None
        row['point_specific_occurrence_day_verified'] = False
        row['training_ready'] = False
        rows.append(row)
    needed = {r[k] for r in rows for k in ['before_item_id','after_item_id','baseline_before_item_id']}
    previews = {r['item_id']:r for r in upstream['previews']}
    grid,size = imagery.crop_grid(upstream['center_lon'],upstream['center_lat'],upstream['radius_m'],10)
    for key in sorted(needed-set(previews)):
        item = items[key]
        path = OUT/'previews'/(key+'.tif')
        meta_path = path.with_suffix('.json')
        previous = json.loads(meta_path.read_text()) if meta_path.exists() else {}
        href = item['assets']['visual']['href']
        if not imagery.reusable_rgb(path,previous,key,href,grid,size):
            rgb = imagery.crop(obs.signed_href(href),grid,size,[1,2,3],'uint8')
            with rasterio.open(path,'w',driver='GTiff',height=size,width=size,count=3,dtype='uint8',
                               crs='EPSG:32648',transform=grid,compress='deflate') as ds:
                ds.write(rgb)
        meta = {'item_id':key,'sensing_time_utc':item['properties']['datetime'],
                'path':path.relative_to(ROOT).as_posix(),'unsigned_asset_href':href,
                'sha256':sha(path),'training_ready':False}
        meta_path.write_text(json.dumps(meta,indent=2),encoding='utf-8')
        previews[key] = meta
        print('NEW_RGB',item['properties']['datetime'],flush=True)
    arrays = {}
    for key in needed:
        with rasterio.open(ROOT/previews[key]['path']) as ds:
            assert ds.transform == grid and ds.shape == (size,size)
            arrays[key] = np.moveaxis(ds.read(),0,2)
    panels = []
    for n,row in enumerate(rows):
        page,slot = divmod(n,12)
        if slot==0:
            canvas = Image.new('RGB',(1260,6*236+35),'white')
            draw = ImageDraw.Draw(canvas)
            draw.text((8,8),f'Nearer-date review | page {page+1} | Native S2 10 m | baseline / nearer before / nearer after | no labels',fill='black')
        x,y = transform('EPSG:4326','EPSG:32648',[float(row['longitude'])],[float(row['latitude'])])
        px,py = (~grid)*(x[0],y[0])
        c,r = math.floor(px),math.floor(py)
        ox,oy = (slot%2)*630,35+(slot//2)*236
        draw.text((ox+5,oy+2),f"{int(row['point_index']):03d} {row['source_id']} | gap {row['nearer_pair_gap_days']:.1f}d | SCL {'PASS' if row['both_nearer_cores_scl_land_95pct'] else 'HOLD'}",fill='black')
        for col,(key,when) in enumerate([(row['baseline_before_item_id'],row['baseline_before_time_utc']),
                                        (row['before_item_id'],row['before_sensing_time_utc']),
                                        (row['after_item_id'],row['after_sensing_time_utc'])]):
            patch = arrays[key][r-30:r+30,c-30:c+30]
            assert patch.shape==(60,60,3)
            image = Image.fromarray(patch).resize((200,200),Image.Resampling.NEAREST)
            canvas.paste(image,(ox+5+col*205,oy+32))
            draw.text((ox+5+col*205,oy+17),when[:10],fill='black')
            cx,cy = ox+5+col*205+(px-c+30)*200/60,oy+32+(py-r+30)*200/60
            draw.ellipse((cx-7,cy-7,cx+7,cy+7),outline='yellow',width=1)
        if slot==11 or n==len(rows)-1:
            path = OUT/'contact_sheets'/f'nearer_{page+1:02d}.png'
            canvas.save(path)
            panels.append(path)
    path = OUT/'nearer_date_review_queue.csv'
    with path.open('w',encoding='utf-8-sig',newline='') as handle:
        writer = csv.DictWriter(handle,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    sources = [Path(__file__),ROOT/'prepare_event_imagery_review.py',ROOT/'prepare_observation_review.py',
               upstream_path,qa_path,BASE/'visually_reviewed_points.csv',quality_path,catalog_path,
               *[ROOT/previews[key]['path'] for key in needed]]
    outputs = [path,*panels,*list((OUT/'previews').glob('*.tif')),*list((OUT/'previews').glob('*.json'))]
    summary = {'candidates_reviewed':len(rows),'new_rgb_crops':len(needed-set(r['item_id'] for r in upstream['previews'])),
               'nearer_pairs_scl_eligible':sum(r['both_nearer_cores_scl_land_95pct'] for r in rows),
               'pairs_scl_eligible_and_gap_under_16_days':sum(r['both_nearer_cores_scl_land_95pct'] and r['nearer_pair_gap_days']<16 for r in rows),
               'contact_sheets':len(panels),'previews':[previews[k] for k in sorted(needed)],
               'training_labels_created':0,'training_ready':False,
               'policy':'Nearest dated candidate scene per side among point SCL-land>=95%, fallback old image if no eligible side. SCL selection alone never establishes last absence, first presence, mechanism, exact day or negatives. Await visual review.',
               'source_sha256':{p.relative_to(ROOT).as_posix():sha(p) for p in sources},
               'output_sha256':{p.relative_to(ROOT).as_posix():sha(p) for p in outputs}}
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k not in ['previews','source_sha256','output_sha256','policy']},indent=2),flush=True)


if __name__=='__main__':
    main()
