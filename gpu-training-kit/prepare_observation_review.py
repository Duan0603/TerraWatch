"""Retrieve retrospective Sentinel-2 evidence for UNKNOWN cells; never label absence."""
import argparse
import hashlib
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import rasterio
import requests
import shapely
from rasterio.transform import from_origin
from rasterio.warp import reproject, Resampling

ROOT = Path(__file__).resolve().parent
RAW = ROOT/'data/raw/observation_review_sentinel2'
OUT = ROOT/'data/processed/observation_review'
STAC = 'https://planetarycomputer.microsoft.com/api/stac/v1/search'
TOKEN_CACHE = {}
TOKEN_LOCK = threading.Lock()


def selection_limits(a,b):
    # Conservative selection bracket contains both UTC and Vietnam-local dates.
    # These bounds are NOT a verified occurrence or forecast target interval.
    return pd.Timestamp(a,tz='UTC')-pd.Timedelta(hours=7), pd.Timestamp(b,tz='UTC')+pd.Timedelta(days=1)


def side_for_time(timestamp,before,after):
    t=pd.Timestamp(timestamp)
    if t<before:return 'before'
    if t>=after:return 'after'
    return None


def select_candidates(items,geometry,before,after,limit=3):
    chosen=[]
    for side in ['before','after']:
        hits=[item for item in items if side_for_time(item['properties']['datetime'],before,after)==side
              and shapely.geometry.shape(item['geometry']).intersection(geometry).area>0]
        hits.sort(key=lambda item:(abs((pd.Timestamp(item['properties']['datetime'])-(before if side=='before' else after)).total_seconds()),item['id']))
        chosen.extend((side,item) for item in hits[:limit])
    return chosen


def catalog(district,geometry,before,after):
    query={'collections':['sentinel-2-l2a'],'bbox':list(geometry.bounds),
        'datetime':(before-pd.Timedelta(days=45)).isoformat()+'/'+(after+pd.Timedelta(days=45)).isoformat(),
        'limit':1000}
    key=hashlib.sha256(json.dumps(query,sort_keys=True).encode()).hexdigest()[:20]
    path=RAW/('catalog_'+key+'.json')
    if path.exists():
        saved=json.loads(path.read_text(encoding='utf-8'))
        if saved['query']==query:return saved['items'],path
    response=requests.post(STAC,json=query,timeout=(10,45));response.raise_for_status()
    data=response.json()
    # Never silently treat a truncated catalog result as an exhaustive search.
    if any(link.get('rel')=='next' for link in data.get('links',[])):
        raise ValueError('Catalog pagination requires a narrower query: '+district)
    saved={'query':query,'retrieved_utc':datetime.now(timezone.utc).isoformat(),'items':data['features']}
    path.write_text(json.dumps(saved),encoding='utf-8')
    return saved['items'],path


def signed_href(href):
    if '?' in href:raise ValueError('Expected unsigned STAC asset URL')
    parsed=urlsplit(href)
    if parsed.scheme!='https' or not parsed.netloc.endswith('.blob.core.windows.net'):
        raise ValueError('Unexpected public asset host')
    account=parsed.netloc.split('.')[0];container=parsed.path.split('/')[1]
    key=(account,container)
    # Same container-token caching protocol used by Microsoft's public SDK.
    # Reuse one token rather than issuing hundreds of per-asset signing requests.
    with TOKEN_LOCK:
        cached=TOKEN_CACHE.get(key)
        if cached is None or cached[0] < pd.Timestamp.now(tz='UTC')+pd.Timedelta(minutes=5):
            for attempt in range(3):
                response=requests.get(f'https://planetarycomputer.microsoft.com/api/sas/v1/token/{account}/{container}',timeout=(10,30))
                if response.status_code!=429:break
                time.sleep(min(10,float(response.headers.get('Retry-After','10'))))
            response.raise_for_status();value=response.json()
            cached=(pd.Timestamp(value['msft:expiry']),value['token']);TOKEN_CACHE[key]=cached
        return href+'?'+cached[1]  # short-lived public-asset token, never persisted


def download_scl(item):
    path=RAW/'scl'/(item['id']+'.tif')
    meta=path.with_suffix('.json')
    if path.exists() and meta.exists():
        saved=json.loads(meta.read_text())
        if (saved.get('item_id')==item['id'] and saved.get('unsigned_asset_href')==item['assets']['SCL']['href']
                and hashlib.sha256(path.read_bytes()).hexdigest()==saved['sha256']):return item['id'],path,None
    try:
        href=item['assets']['SCL']['href']
        response=requests.get(signed_href(href),timeout=(10,60),stream=True);response.raise_for_status()
        payload=bytearray()
        with response:
            for chunk in response.iter_content(65536):
                payload.extend(chunk)
                if len(payload)>60_000_000:raise ValueError('SCL asset exceeds bounded download')
        part=path.with_suffix('.tif.part');part.write_bytes(payload)
        with rasterio.open(part) as ds:
            if ds.count!=1 or ds.crs is None:raise ValueError('Invalid SCL raster')
        part.replace(path)
        meta.write_text(json.dumps({'item_id':item['id'],'unsigned_asset_href':href,
            'retrieved_utc':datetime.now(timezone.utc).isoformat(),
            'sha256':hashlib.sha256(payload).hexdigest(),'size_bytes':len(payload)},indent=2))
        return item['id'],path,None
    except (requests.RequestException,ValueError,rasterio.errors.RasterioError) as error:
        return item['id'],None,type(error).__name__  # never log signed URLs


def cell_bounds(unit):
    prefix,x,y=unit.rsplit('_',2)
    if prefix!='UTM48N_1km' or int(x)%1000 or int(y)%1000:raise ValueError('Unexpected unit ID')
    return int(x),int(y),int(x)+1000,int(y)+1000


def classification_stats(values):
    return {'valid_scl_fraction':float(np.isin(values,np.arange(1,12)).mean()),
        'visible_surface_fraction':float(np.isin(values,[4,5,6]).mean()),
        'visible_land_fraction':float(np.isin(values,[4,5]).mean()),
        'water_fraction':float((values==6).mean()),
        'cloud_shadow_fraction':float(np.isin(values,[3,8,9,10]).mean()),
        'other_or_missing_fraction':float((~np.isin(values,[3,4,5,6,8,9,10])).mean())}


def read_scl(path,unit):
    left,bottom,right,top=cell_bounds(unit)
    array=np.zeros((50,50),dtype=np.uint8)
    with rasterio.open(path) as ds:
        reproject(rasterio.band(ds,1),array,src_transform=ds.transform,src_crs=ds.crs,
            dst_transform=from_origin(left,top,20,20),dst_crs='EPSG:32648',
            src_nodata=0,dst_nodata=0,resampling=Resampling.nearest)
    return classification_stats(array)


def preview(item,unit,path):
    left,bottom,right,top=cell_bounds(unit)
    array=np.zeros((3,100,100),dtype=np.uint8)
    with rasterio.Env(GDAL_HTTP_TIMEOUT='30',GDAL_HTTP_MAX_RETRY='1',GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR'):
        with rasterio.open(signed_href(item['assets']['visual']['href'])) as ds:
            for i in range(3):
                reproject(rasterio.band(ds,i+1),array[i],src_transform=ds.transform,src_crs=ds.crs,
                    dst_transform=from_origin(left,top,10,10),dst_crs='EPSG:32648',
                    src_nodata=0,dst_nodata=0,resampling=Resampling.nearest)
    with rasterio.open(path,'w',driver='GTiff',height=100,width=100,count=3,dtype='uint8',
        crs='EPSG:32648',transform=from_origin(left,top,10,10),nodata=0,compress='deflate') as ds:
        ds.write(array)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preview-pairs',type=int,default=6)
    args=parser.parse_args()
    RAW.mkdir(parents=True,exist_ok=True);(RAW/'scl').mkdir(exist_ok=True)
    OUT.mkdir(parents=True,exist_ok=True);(OUT/'previews').mkdir(exist_ok=True)
    queue_path=ROOT/'data/processed/non_event_review/review_queue.csv'
    geometry_path=ROOT/'data/processed/non_event_review/review_cells.geojson'
    queue_hash=hashlib.sha256(queue_path.read_bytes()).hexdigest()
    queue=pd.read_csv(queue_path,keep_default_na=False)
    features=json.loads(geometry_path.read_text(encoding='utf-8'))['features']
    geometries={f['properties']['review_id']:shapely.geometry.shape(f['geometry']) for f in features}
    items_by_id,candidates,catalog_paths={},[],[]
    for (district,a,b),group in queue.groupby(['district','associated_date_start','associated_date_end_inclusive']):
        before,after=selection_limits(a,b)
        geometry=shapely.union_all([geometries[rid] for rid in group.review_id])
        items,path=catalog(district,geometry,before,after);catalog_paths.append(path)
        for row in group.itertuples():
            chosen=select_candidates(items,geometries[row.review_id],before,after)
            for side,item in chosen:
                items_by_id[item['id']]=item
                candidates.append({'review_id':row.review_id,'unit_id':row.unit_id,'district':district,
                    'side':side,'item_id':item['id'],'sensing_time_utc':item['properties']['datetime'],
                    'conservative_before_cutoff_utc':before.isoformat(),
                    'conservative_after_cutoff_utc':after.isoformat()})
        print('CATALOG',district,len(items),'items;',len(group),'review cells',flush=True)
    assets={}
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures=[pool.submit(download_scl,item) for item in items_by_id.values()]
        for i,future in enumerate(as_completed(futures),1):
            item_id,path,error=future.result();assets[item_id]=(path,error)
            print('SCL',i,'/',len(futures),'OK' if path else error,flush=True)
    assessed=[]
    for row in candidates:
        path,error=assets[row['item_id']]
        record=dict(row,asset_status='DOWNLOADED' if path else 'FAILED',error_type=error or '')
        if path:record.update(read_scl(path,row['unit_id']))
        assessed.append(record)
    quality_fields=list(classification_stats(np.zeros((1,1),dtype=np.uint8)))
    frame=pd.DataFrame(assessed,columns=['review_id','unit_id','district','side','item_id','sensing_time_utc',
        'conservative_before_cutoff_utc','conservative_after_cutoff_utc','asset_status','error_type',*quality_fields])
    frame.to_csv(OUT/'scene_cell_quality.csv',index=False,encoding='utf-8-sig')
    paired=[]
    for row in queue.itertuples():
        result={'review_id':row.review_id,'unit_id':row.unit_id,'district':row.district,
                'outcome':'UNKNOWN','verified_non_event':False,'visual_review_completed':False}
        for side in ['before','after']:
            choices=frame[(frame.review_id==row.review_id)&(frame.side==side)&(frame.asset_status=='DOWNLOADED')]
            if len(choices):
                # Prefer clear surface, then proximity/order among the nearest three.
                chosen=choices.sort_values('visible_surface_fraction',ascending=False,kind='stable').iloc[0]
                for key in ['item_id','sensing_time_utc','visible_surface_fraction','valid_scl_fraction']:
                    result[side+'_'+key]=chosen[key]
            else:
                for key in ['item_id','sensing_time_utc','visible_surface_fraction','valid_scl_fraction']:
                    result[side+'_'+key]=''
        result['pair_surface_visibility_at_least_95pct']=all(
            result[s+'_visible_surface_fraction']!='' and result[s+'_visible_surface_fraction']>=.95 for s in ['before','after'])
        paired.append(result)
    pairs=pd.DataFrame(paired)
    pairs.to_csv(OUT/'review_image_pairs.csv',index=False,encoding='utf-8-sig')
    previews=[]
    selected=pairs[pairs.pair_surface_visibility_at_least_95pct].drop_duplicates('district').head(max(0,args.preview_pairs))
    for row in selected.itertuples():
        for side in ['before','after']:
            item_id=getattr(row,side+'_item_id');path=OUT/'previews'/(row.review_id+'_'+side+'.tif')
            try:
                preview(items_by_id[item_id],row.unit_id,path)
                previews.append({'review_id':row.review_id,'side':side,'item_id':item_id,
                    'path':path.relative_to(ROOT).as_posix(),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
            except (requests.RequestException,rasterio.errors.RasterioError) as error:
                previews.append({'review_id':row.review_id,'side':side,'item_id':item_id,'error_type':type(error).__name__})
        print('PREVIEW',row.review_id,flush=True)
    if hashlib.sha256(queue_path.read_bytes()).hexdigest()!=queue_hash:raise ValueError('Original review queue changed')
    summary={'review_cells':len(queue),'candidate_scene_cell_rows':len(frame),'unique_scl_assets_requested':len(assets),
        'unique_scl_assets_downloaded':sum(path is not None for path,error in assets.values()),
        'pairs_with_both_sides_at_least_95pct_visible_surface':int(pairs.pair_surface_visibility_at_least_95pct.sum()),
        'rgb_preview_files':sum('path' in p for p in previews),'previews':previews,
        'outcomes_changed':0,'verified_negative_labels_generated':0,'training_ready':False,
        'policy':'Retrospective observation aids only. +/-45day search, up to 3 nearest granules per side. Before cutoff is first associated date minus7h; after cutoff is day after final associated date00UTC, conservatively bracketing UTC/local interpretations. Not verified event windows. SCL nearest-neighbour on20m fixed-unit grid; classes4/5/6 surface-visible is algorithm QA, not proof of cloud-free imagery or absence. No labels assigned.',
        'historical_input_policy':'Reprocessed Sentinel assets support retrospective evidence review only, never pre-event model inputs.',
        'original_review_queue_sha256':queue_hash,
        'source_sha256':{p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in [queue_path,geometry_path,Path(__file__).resolve(),*catalog_paths,
                                   *[p for path,error in assets.values() if path is not None
                                     for p in [path,path.with_suffix('.json')]]]},
        'output_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in OUT.glob('*.csv')}}
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k not in ['source_sha256','previews']},indent=2),flush=True)


if __name__=='__main__':main()
