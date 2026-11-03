"""Validate source-coordinate comparison and retain failed negative-evidence checks."""
import hashlib
import json
import re
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd
import pymupdf
import rasterio
from PIL import Image,ImageDraw
from rasterio.warp import transform
from rasterio.windows import Window

from prepare_phu_cuong_reference import published_coordinate
from prepare_event_imagery_review import crop_grid

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'data/processed/phu_cuong_georeference'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    summary_path=OUT/'summary.json';s=json.loads(summary_path.read_text())
    for name,digest in s['source_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Changed source: '+name)
    for name,digest in s['output_sha256'].items():
        if sha(OUT/name)!=digest:raise ValueError('Changed output: '+name)
    note_path=ROOT/'phu_cuong_reference_review.json';notes=json.loads(note_path.read_text())
    lookup={(r['side'],r['rank']):r for r in s['previews']}
    keys=[(r['side'],r['rank']) for r in notes['records']]
    if len(set(keys))!=len(keys) or set(keys)!=set(lookup):raise ValueError('Missing/duplicate visual notes')
    for note in notes['records']:
        reference=lookup[(note['side'],note['rank'])]
        if any(note[k]!=reference[k] for k in ['item_id','sensing_time_utc','path','sha256']) or sha(ROOT/note['path'])!=note['sha256']:
            raise ValueError('Stale visual note')
    pdf=ROOT/'data/raw/phu_cuong_georeference/gust_landslide_dissertation.pdf'
    with pymupdf.open(pdf) as doc:
        text=doc[169].get_text()
    dms=re.findall(r'(\d+)°\s*(\d+)\s*\'\s*([\d,]+)\s*"',text)
    values=[Decimal(a)+Decimal(b)/60+Decimal(c.replace(',','.'))/3600 for a,b,c in dms[:2]]
    lon,lat=published_coordinate()
    if len(values)!=2 or abs(float(values[0])-lat)>1e-10 or abs(float(values[1])-lon)>1e-10:
        raise ValueError('Independent source DMS conversion mismatch')
    comparison=json.loads((OUT/'coordinate_comparison.geojson').read_text())['features']
    units=[]
    for feature in comparison:
        x,y=transform('EPSG:4326','EPSG:32648',[feature['geometry']['coordinates'][0]],[feature['geometry']['coordinates'][1]])
        left,bottom=int(x[0]//1000)*1000,int(y[0]//1000)*1000
        units.append(dict(coordinate_kind=feature['properties']['kind'],unit_id=f'UTM48N_1km_{left}_{bottom}',
                          relation='POINT_COORDINATE_MEMBERSHIP_ASSUMED_WGS84_NOT_VERIFIED_LABEL',binary_label='',training_ready=False))
    grid_path=ROOT/'data/processed/assessment_grid/national_grid.csv'
    grid=pd.read_csv(grid_path,usecols=['unit_id','grid_version'])
    if not set(r['unit_id'] for r in units)<=set(grid.unit_id):raise ValueError('Point outside national research grid')
    for row in units:row['grid_version']=grid.loc[grid.unit_id==row['unit_id'],'grid_version'].iloc[0]
    pd.DataFrame(units).to_csv(OUT/'candidate_point_unit_relations.csv',index=False)
    # Independent mask check: target-centre sampling rather than production reproject().
    target,size=crop_grid(lon,lat,1500,20)
    rr,cc=np.indices((size,size));xx=target.c+(cc.ravel()+.5)*20;yy=target.f-(rr.ravel()+.5)*20
    scores=pd.read_csv(OUT/'scene_quality.csv');checked=0
    for preview in s['previews']:
        path=ROOT/'data/raw/phu_cuong_georeference/scl'/(preview['item_id']+'.tif')
        with rasterio.open(path) as ds:
            sx,sy=transform('EPSG:32648',ds.crs,xx.tolist(),yy.tolist())
            sr,sc=map(np.array,rasterio.transform.rowcol(ds.transform,sx,sy))
            r0,c0,r1,c1=sr.min(),sc.min(),sr.max()+1,sc.max()+1
            raw=ds.read(1,window=Window(c0,r0,c1-c0,r1-r0));v=raw[sr-r0,sc-c0]
        expected=scores[scores.item_id==preview['item_id']].iloc[0]
        if not np.isclose(np.isin(v,[4,5,6]).mean(),expected.visible_surface_fraction,atol=1e-12):raise ValueError('SCL centre check mismatch')
        checked+=1
    # Display detail only; no UAV transform or increased image resolution is produced.
    bounds=(120,110,210,190);zoom=6
    canvas=Image.new('RGB',((bounds[2]-bounds[0])*zoom*2,(bounds[3]-bounds[1])*zoom+70),'white');draw=ImageDraw.Draw(canvas)
    draw.text((8,5),'Phu Cuong: satellite check near published site reference. Native 10 m, display enlarged; not UAV georeferencing.',fill='black')
    for column,side in enumerate(['before','after']):
        ref=lookup[(side,1)]
        with rasterio.open(ROOT/ref['path']) as ds:rgb=np.moveaxis(ds.read(),0,2)
        image=Image.fromarray(rgb).crop(bounds).resize(((bounds[2]-bounds[0])*zoom,(bounds[3]-bounds[1])*zoom),Image.Resampling.NEAREST)
        canvas.paste(image,(column*image.width,45));draw.text((column*image.width+8,25),side.upper()+' '+ref['sensing_time_utc'][:10],fill='black')
    draw.text((8,canvas.height-20),'Copernicus Sentinel-2 / ESA via Microsoft Planetary Computer. Site point/datum uncertainty unresolved; no labels.',fill='black')
    canvas.save(OUT/'site_change_detail.png')
    previous_notes=json.loads((ROOT/'observation_visual_screening.json').read_text())['records']
    if any(r.get('verified_non_event') or r['decision']!='HOLD_UNKNOWN' for r in previous_notes):
        raise ValueError('Previous observation decisions changed; reassess negative evidence audit')
    negative_sources=[
        ('PUBLISHED_ADJACENT_KHANH_WATERFALL2_STABLE','label_validation_evidence.json','Stable feature at event time lacks georeferenced full1km area and complete24h observation; nearby positive event may share cell.'),
        ('PRIOR_SENTINEL_VISUAL_REVIEW','observation_visual_screening.json',f'All{len(previous_notes)} reviewed pairs remain HOLD_UNKNOWN; clouds/change ambiguity/detection limits do not establish absence.'),
        ('GIS_ZERO_ATTRIBUTE','data/processed/polygon_audit/summary.json','Raw0/1 GIS attributes have not been verified as event/non-event semantics or complete dated surveillance.'),
        ('NO_NEWS_REPORT','public_case_verification_reviews.json','Missing news coverage is not observed absence.')]
    pd.DataFrame([dict(source_kind=kind,source_path=path,source_sha256=sha(ROOT/path),
                       decision='INSUFFICIENT_FOR_VERIFIED_1KM_24H_NEGATIVE',reason=reason,negative_label='',training_ready=False)
                  for kind,path,reason in negative_sources]).to_csv(OUT/'negative_evidence_audit.csv',index=False)
    qa=dict(published_site_longitude=lon,published_site_latitude=lat,independent_source_dms_check=True,
            independently_checked_scl_rows=checked,visual_notes_pinned=len(keys),point_unit_relations_not_labels=len(units),
            failed_negative_evidence_categories=len(negative_sources),uav_georeferenced=False,training_labels_created=0,training_ready=False,
            source_sha256={p.relative_to(ROOT).as_posix():sha(p) for p in [summary_path,note_path,Path(__file__),grid_path,*[ROOT/path for kind,path,reason in negative_sources]]},
            output_sha256={p.name:sha(p) for p in [OUT/'candidate_point_unit_relations.csv',OUT/'site_change_detail.png',OUT/'negative_evidence_audit.csv']})
    (OUT/'reference_review_qa.json').write_text(json.dumps(qa,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in qa.items() if not k.endswith('sha256')},indent=2))


if __name__=='__main__':main()
