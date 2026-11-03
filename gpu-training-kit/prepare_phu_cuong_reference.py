"""Check a published site-coordinate lead against dated public satellite imagery."""
import argparse
import hashlib
import json
from datetime import datetime,timezone
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd
import pymupdf
import rasterio
import requests
from rasterio.warp import transform

import prepare_observation_review as obs
import prepare_event_imagery_review as imagery

ROOT=Path(__file__).resolve().parent
RAW=ROOT/'data/raw/phu_cuong_georeference'
OUT=ROOT/'data/processed/phu_cuong_georeference'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def published_coordinate():
    # Keep the source DMS precision; it is not a measured positional uncertainty.
    return 105+10/60+33.11/3600,20+37/60+44.08/3600


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--refresh-catalog',action='store_true')
    args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True);(OUT/'previews').mkdir(exist_ok=True)
    (RAW/'scl').mkdir(exist_ok=True)
    pdf=RAW/'gust_landslide_dissertation.pdf'
    receipt_path=pdf.with_suffix('.json')
    receipt=json.loads(receipt_path.read_text(encoding='utf-8'))
    if sha(pdf)!=receipt['sha256']:raise ValueError('Changed dissertation source')
    doc=pymupdf.open(pdf)
    page=doc[169]
    text=page.get_text()
    if not all(cue in text for cue in ['44,08','33,11','1h10','12/10/2017','Khanh']):raise ValueError('Coordinate/date source context changed')
    page.get_pixmap(matrix=pymupdf.Matrix(2,2),alpha=False).save(OUT/'gust_khanh_coordinate_page.png')
    lon,lat=published_coordinate();radius=1500
    grid,size=imagery.crop_grid(lon,lat,radius,20)
    bounds=rasterio.transform.array_bounds(size,size,grid)
    from rasterio.warp import transform_bounds
    bbox=transform_bounds('EPSG:32648','EPSG:4326',*bounds)
    before,after=imagery.bracket('2017-10-12')
    query=dict(collections=['sentinel-2-l2a'],bbox=list(bbox),limit=500,
               datetime=(before-pd.Timedelta(days=60)).isoformat()+'/'+(after+pd.Timedelta(days=120)).isoformat())
    catalog=RAW/'sentinel_catalog.json'
    if catalog.exists() and not args.refresh_catalog:
        saved=json.loads(catalog.read_text(encoding='utf-8'))
        if saved['query']!=query:raise ValueError('Catalog query mismatch')
    else:
        response=requests.post(obs.STAC,json=query,timeout=(10,45));response.raise_for_status();value=response.json()
        if any(link.get('rel')=='next' for link in value.get('links',[])):raise ValueError('Truncated catalog')
        saved=dict(query=query,endpoint=obs.STAC,retrieved_utc=datetime.now(timezone.utc).isoformat(),items=value['features'])
        catalog.write_text(json.dumps(saved),encoding='utf-8')
    print('CATALOG',len(saved['items']),flush=True)
    candidates=[];items={}
    for side in ['before','after']:
        hits=[i for i in saved['items'] if obs.side_for_time(i['properties']['datetime'],before,after)==side]
        hits.sort(key=lambda i:abs((pd.Timestamp(i['properties']['datetime'])-(before if side=='before' else after)).total_seconds()))
        for item in hits[:12 if side=='before' else 24]:
            items[item['id']]=item;candidates.append(dict(side=side,item_id=item['id'],sensing_time_utc=item['properties']['datetime']))
    obs.RAW=RAW;imagery.OUT=OUT
    assets={}
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures=[pool.submit(obs.download_scl,i) for i in items.values()]
        for n,future in enumerate(as_completed(futures),1):
            key,path,error=future.result();assets[key]=(path,error);print('SCL',n,'/',len(futures),'OK' if path else error,flush=True)
    quality=[]
    for row in candidates:
        path,error=assets[row['item_id']]
        out=dict(row,status='DOWNLOADED' if path else 'FAILED',error_type=error or '')
        if path:out.update(obs.classification_stats(imagery.crop(path,grid,size,[1],'uint8')[0]))
        quality.append(out)
    scores=pd.DataFrame(quality);scores.to_csv(OUT/'scene_quality.csv',index=False)
    previews=[]
    rgb_grid,rgb_size=imagery.crop_grid(lon,lat,radius,10)
    for side in ['before','after']:
        chosen=scores[(scores.side==side)&(scores.status=='DOWNLOADED')].sort_values('visible_surface_fraction',ascending=False,kind='stable').head(2)
        for rank,row in enumerate(chosen.itertuples(),1):
            path=OUT/'previews'/('phu_cuong_'+side+'_'+str(rank)+'.tif')
            item=items[row.item_id];meta=path.with_suffix('.json')
            previous=json.loads(meta.read_text()) if meta.exists() else {}
            if not imagery.reusable_rgb(path,previous,row.item_id,item['assets']['visual']['href'],rgb_grid,rgb_size):
                rgb=imagery.crop(obs.signed_href(item['assets']['visual']['href']),rgb_grid,rgb_size,[1,2,3],'uint8')
                with rasterio.open(path,'w',driver='GTiff',height=rgb_size,width=rgb_size,count=3,dtype='uint8',
                                   crs='EPSG:32648',transform=rgb_grid,compress='deflate') as ds:ds.write(rgb)
            record=dict(case_id='phu_cuong',side=side,rank=rank,item_id=row.item_id,sensing_time_utc=row.sensing_time_utc,
                        path=path.relative_to(ROOT).as_posix(),sha256=sha(path),visible_surface_fraction=row.visible_surface_fraction,
                        unsigned_asset_href=item['assets']['visual']['href'],training_ready=False)
            meta.write_text(json.dumps(record,indent=2),encoding='utf-8');previews.append(record);print('RGB',side,rank,row.sensing_time_utc,flush=True)
    region=dict(lon=lon,lat=lat,radius=radius,bounds=list(bounds))
    panels=imagery.render_panels(previews,{'phu_cuong':region})
    inventory_path=ROOT/'data/processed/label_audit/all_audited_records.csv'
    inventory=pd.read_csv(inventory_path,keep_default_na=False)
    old=inventory[inventory.record_id=='reports:7020'].iloc[0]
    xx,yy=transform('EPSG:4326','EPSG:32648',[float(old.longitude),lon],[float(old.latitude),lat])
    distance=float(np.hypot(xx[0]-xx[1],yy[0]-yy[1]))
    features=[]
    for kind,x,y in [('CATALOG_REPORTED_5KM_UNCERTAINTY',float(old.longitude),float(old.latitude)),('DISSERTATION_SITE_DMS_DATUM_NOT_EXPLICIT_FOR_THIS_ROW',lon,lat)]:
        features.append(dict(type='Feature',geometry=dict(type='Point',coordinates=[x,y]),properties=dict(kind=kind,
                            reported_location_uncertainty_m=float(old.reported_location_uncertainty_m) if kind.startswith('CATALOG') else None,
                            empirical_location_uncertainty_m=None,
                            verified_initiation_location=False,binary_label=None,training_ready=False)))
    (OUT/'coordinate_comparison.geojson').write_text(json.dumps(dict(type='FeatureCollection',features=features),indent=2),encoding='utf-8')
    sources=[Path(__file__),ROOT/'prepare_observation_review.py',ROOT/'prepare_event_imagery_review.py',pdf,receipt_path,catalog,inventory_path,
             *[p for path,error in assets.values() if path for p in [path,path.with_suffix('.json')]]]
    summary=dict(source_pdf_page_one_based=170,source_printed_page=155,published_longitude=lon,published_latitude=lat,
                 datum_status='WGS84_IN_GENERAL_GCP_METHODS_NOT_EXPLICITLY_TIED_TO_APPENDIX_SITE_POINT',
                 catalog_coordinate_distance_m_utm48=distance,scl_assets_downloaded=sum(bool(p) for p,e in assets.values()),
                 previews=previews,comparison_panels=panels,training_labels_created=0,training_ready=False,
                 policy='Reported site reference plus satellite comparison only. No empirical accuracy, exact initiation point, UAV GIS transform or labels inferred.',
                 source_sha256={p.relative_to(ROOT).as_posix():sha(p) for p in sources},
                 output_sha256={p.relative_to(OUT).as_posix():sha(p) for p in [OUT/'scene_quality.csv',OUT/'coordinate_comparison.geojson',OUT/'gust_khanh_coordinate_page.png',
                     *[ROOT/r['path'] for r in previews],*[(ROOT/r['path']).with_suffix('.json') for r in previews],*[ROOT/r['path'] for r in panels]]})
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print('COORDINATE_DISTANCE_M',distance,flush=True)


if __name__=='__main__':main()
