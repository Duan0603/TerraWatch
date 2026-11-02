"""Verify source bytes, date bracketing and mask scores without adjudicating labels."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.warp import transform
from rasterio.windows import Window

ROOT=Path(__file__).resolve().parent


def main():
    out=ROOT/'data/processed/observation_review'
    summary=json.loads((out/'summary.json').read_text(encoding='utf-8'))
    for name,digest in summary['source_sha256'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name
    for name,digest in summary['output_sha256'].items():
        assert hashlib.sha256((out/name).read_bytes()).hexdigest()==digest,name
    queue=ROOT/'data/processed/non_event_review/review_queue.csv'
    assert hashlib.sha256(queue.read_bytes()).hexdigest()==summary['original_review_queue_sha256']
    original=pd.read_csv(queue,keep_default_na=False)
    pairs=pd.read_csv(out/'review_image_pairs.csv',keep_default_na=False)
    scores=pd.read_csv(out/'scene_cell_quality.csv',keep_default_na=False)
    assert len(pairs)==len(original) and set(pairs.review_id)==set(original.review_id)
    assert pairs.review_id.is_unique and not scores.duplicated(['review_id','side','item_id']).any()
    assert (pairs.outcome=='UNKNOWN').all() and not pairs.verified_non_event.any()
    assert not pairs.visual_review_completed.any()  # Generated table does not certify visual review.
    for row in scores.itertuples():
        t=pd.Timestamp(row.sensing_time_utc)
        assert (t<pd.Timestamp(row.conservative_before_cutoff_utc) if row.side=='before'
                else t>=pd.Timestamp(row.conservative_after_cutoff_utc))
    successful=scores[scores.asset_status=='DOWNLOADED']
    fields=['valid_scl_fraction','visible_surface_fraction','visible_land_fraction','water_fraction',
            'cloud_shadow_fraction','other_or_missing_fraction']
    values=successful[fields].astype(float).to_numpy()
    assert np.isfinite(values).all() and ((values>=0)&(values<=1)).all()
    assert np.allclose(successful.visible_surface_fraction.astype(float),
        successful.visible_land_fraction.astype(float)+successful.water_fraction.astype(float))
    # Independent reconstruction: map target cell centres to source pixel indices,
    # rather than invoking the production reproject() scorer.
    for row in successful.sample(n=min(20,len(successful)),random_state=42).itertuples():
        _,left,bottom=row.unit_id.rsplit('_',2);left,bottom=int(left),int(bottom)
        xx,yy=np.meshgrid(left+10+np.arange(50)*20,bottom+990-np.arange(50)*20)
        path=ROOT/'data/raw/observation_review_sentinel2/scl'/(row.item_id+'.tif')
        with rasterio.open(path) as ds:
            x,y=transform('EPSG:32648',ds.crs,xx.ravel().tolist(),yy.ravel().tolist())
            rr,cc=rasterio.transform.rowcol(ds.transform,x,y);rr,cc=np.array(rr),np.array(cc)
            valid=(rr>=0)&(rr<ds.height)&(cc>=0)&(cc<ds.width)
            raw=np.zeros(2500,dtype=np.uint8)
            if valid.any():
                r0,c0=rr[valid].min(),cc[valid].min();r1,c1=rr[valid].max()+1,cc[valid].max()+1
                data=ds.read(1,window=Window(c0,r0,c1-c0,r1-r0))
                raw[valid]=data[rr[valid]-r0,cc[valid]-c0]
            assert np.isclose(np.isin(raw,[4,5,6]).mean(),float(row.visible_surface_fraction),atol=1e-12)
    notes=json.loads((ROOT/'observation_visual_screening.json').read_text(encoding='utf-8'))
    for note in notes['records']:
        assert note['review_id'] in set(pairs.review_id)
        assert not note['verified_non_event'] and note['decision']=='HOLD_UNKNOWN'
        for source in note['source_previews']:
            assert hashlib.sha256((ROOT/source['path']).read_bytes()).hexdigest()==source['sha256']
    for preview in summary['previews']:
        if 'path' not in preview:continue
        path=ROOT/preview['path'];assert hashlib.sha256(path.read_bytes()).hexdigest()==preview['sha256']
        with rasterio.open(path) as ds:
            assert ds.crs.to_epsg()==32648 and ds.res==(10.,10.) and ds.shape==(100,100) and ds.count==3
    qa={'review_cells_checked':len(pairs),'scene_cell_quality_rows_checked':len(scores),
        'all_source_asset_and_catalog_hashes_verified':True,'original_review_queue_unchanged':True,
        'all_selected_images_temporally_outside_conservative_bracket':True,
        'independent_target_centre_sampling_crosschecked_rows':min(20,len(successful)),
        'visual_screening_notes_pinned':len(notes['records']),'verified_non_event_labels_created':0,
        'all_mask_passing_pairs_have_pinned_screening_notes':set(pairs.loc[pairs.pair_surface_visibility_at_least_95pct,'review_id'])<=set(n['review_id'] for n in notes['records']),
        'visual_screening_notes_sha256':hashlib.sha256((ROOT/'observation_visual_screening.json').read_bytes()).hexdigest(),
        'verifier_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (ROOT/'OBSERVATION_REVIEW_QA.json').write_text(json.dumps(qa,indent=2),encoding='utf-8')
    print(json.dumps(qa,indent=2))


if __name__=='__main__':main()
