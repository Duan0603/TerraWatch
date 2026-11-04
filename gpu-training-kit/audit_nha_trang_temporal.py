"""Finalize image-transition candidates and audit supplementary public products."""
import csv
import hashlib
import json
import subprocess
from collections import Counter
from datetime import datetime
from pathlib import Path

import shapefile
from rasterio.crs import CRS
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parent
OUT = ROOT/'data/processed/nha_trang_temporal_review'
RAW = ROOT/'data/raw/nha_trang_temporal_review'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_csv(path):
    with path.open(encoding='utf-8-sig',newline='') as handle:
        return list(csv.DictReader(handle))


def stamp(value):
    return datetime.fromisoformat(value.replace('Z','+00:00'))


def main():
    summary_path = OUT/'summary.json'
    summary = json.loads(summary_path.read_text())
    review_path = ROOT/'nha_trang_temporal_review.json'
    reviews = json.loads(review_path.read_text())
    assert sha(summary_path) == reviews['upstream_summary_sha256']
    for pins in [summary['source_sha256'],summary['output_sha256'],reviews['reviewed_contact_sheets']]:
        for name,h in pins.items():
            assert sha(ROOT/name)==h,name
    queue = read_csv(OUT/'nearer_date_review_queue.csv')
    notes = {r['source_id']:r for r in reviews['reviews']}
    assert len(queue)==len(notes)==len(reviews['reviews'])==88
    assert set(notes)=={r['source_id'] for r in queue}
    quality_path = ROOT/'data/processed/nha_trang_point_review/point_scene_quality.csv'
    quality = read_csv(quality_path)
    allowed = {'POSSIBLE_APPEARANCE_INTERVAL_15D','RETAIN_BROAD_IMAGE_INTERVAL',
               'HOLD_NEARER_IMAGE_INTERPRETATION','HOLD_NEARER_PAIR_SCL'}
    joined = []
    checks = 0
    for row in queue:
        note = notes[row['source_id']]
        assert note['temporal_status'] in allowed
        assert not any(note[k] for k in ['verified_occurrence_day','verified_negative','training_ready'])
        assert int(row['point_index'])==note['point_index']
        for side in ['before','after']:
            assert row[side+'_item_id']==note[side+'_item_id']
            # Independent Python ordering, without the preparation's DataFrame grouping.
            hits = [r for r in quality if r['source_id']==row['source_id'] and r['side']==side
                    and float(r['visible_land_fraction'])>=.95]
            if hits:
                pick = (max if side=='before' else min)(hits,key=lambda r:stamp(r['sensing_time_utc']))
                assert row[side+'_item_id']==pick['item_id']
                assert row[side+'_sensing_time_utc']==pick['sensing_time_utc']
                checks += 1
            else:
                assert row['both_nearer_cores_scl_land_95pct']=='False'
        gap = (stamp(row['after_sensing_time_utc'])-stamp(row['before_sensing_time_utc'])).total_seconds()/86400
        assert abs(gap-float(row['nearer_pair_gap_days']))<1e-10
        possible = note['temporal_status']=='POSSIBLE_APPEARANCE_INTERVAL_15D'
        if possible:
            assert row['both_nearer_cores_scl_land_95pct']=='True' and 14<gap<16
            assert row['before_sensing_time_utc'].startswith('2018-11-14')
            assert row['after_sensing_time_utc'].startswith('2018-11-29')
        joined.append({**row,'temporal_visual_status':note['temporal_status'],'visual_note':note['note'],
                       'possible_image_transition_start_utc':row['before_sensing_time_utc'] if possible else '',
                       'possible_image_transition_end_utc':row['after_sensing_time_utc'] if possible else '',
                       'transition_is_verified_landslide_occurrence_window':False,
                       'binary_label':'','verified_negative':False,'training_ready':False})
    output = OUT/'reviewed_temporal_candidates.csv'
    with output.open('w',encoding='utf-8-sig',newline='') as handle:
        writer = csv.DictWriter(handle,fieldnames=list(joined[0]))
        writer.writeheader()
        writer.writerows(joined)
    # The activation page labels the AIT RAR as flood shapes. Do not infer
    # landslide absence outside a mapped flood extent or from gridcode=1.
    manifest_path = RAW/'sentinel_asia_downloads.json'
    downloads = json.loads(manifest_path.read_text())
    for entry in downloads:
        assert entry['status_code']==200 and sha(RAW/entry['file'])==entry['sha256']
    archive = RAW/'AIT_isis0001201811210003.rar'
    extracted = RAW/'ait_flood'
    names = subprocess.check_output(['tar','-tf',str(archive)],text=True).splitlines()
    for name in names:
        target = (extracted/name).resolve()
        assert target.is_relative_to(extracted.resolve()) and target.is_file()
        payload = subprocess.check_output(['tar','-xOf',str(archive),name])
        assert hashlib.sha256(payload).hexdigest()==sha(target)
    prefix = extracted/'final_flood_shp'
    assert CRS.from_wkt(prefix.with_suffix('.prj').read_text()).to_epsg()==4326
    reader = shapefile.Reader(str(prefix))
    geoms = [shape(s.__geo_interface__) for s in reader.shapes()]
    gridcodes = Counter(r.as_dict()['gridcode'] for r in reader.records())
    receipt_path = RAW/'sentinel_asia_event_receipt.json'
    receipt = json.loads(receipt_path.read_text())
    page_path = RAW/'sentinel_asia_event.html'
    assert receipt['status_code']==200 and sha(page_path)==receipt['sha256']
    assert 'Flood shape file' in page_path.read_text(encoding='utf-8')
    supplemental = {'source_event_url':receipt['url'],'ait_flood_features':len(geoms),
                    'ait_gridcode_counts':dict(gridcodes),'valid_geometries_shapely':sum(g.is_valid for g in geoms),
                    'invalid_geometries_not_repaired':sum(not g.is_valid for g in geoms),
                    'archive_members_checked_against_extracted_bytes':len(names),
                    'source_geometry_modified':False,'jaxa_rgb_jpegs_downloaded':2,
                    'jaxa_jpeg_georeferencing_or_sensing_dates_verified':False,
                    'negative_labels_created':0,
                    'reason':'Flood polygons and unregistered SAR JPEG composites do not establish absence of landslides in a 1 km cell over a specific 24 h day.'}
    supplement_path = OUT/'supplemental_source_audit.json'
    supplement_path.write_text(json.dumps(supplemental,indent=2),encoding='utf-8')
    candidates = [r for r in joined if r['temporal_visual_status']=='POSSIBLE_APPEARANCE_INTERVAL_15D']
    sources = [Path(__file__),summary_path,review_path,quality_path,manifest_path,receipt_path,page_path,
               *[RAW/r['file'] for r in downloads],*[extracted/n for n in names]]
    qa = {'reviewed_candidates':len(joined),'temporal_status_counts':dict(Counter(r['temporal_visual_status'] for r in joined)),
          'possible_15day_transition_cells':len({r['unit_id'] for r in candidates}),
          'nearest_eligible_side_selections_independently_checked':checks,
          'exact_24h_occurrence_windows_verified':0,'verified_negative_labels_created':0,
          'training_labels_created':0,'training_ready':False,
          'source_sha256':{p.relative_to(ROOT).as_posix():sha(p) for p in sources},
          'output_sha256':{p.relative_to(ROOT).as_posix():sha(p) for p in [output,supplement_path]}}
    (OUT/'temporal_review_qa.json').write_text(json.dumps(qa,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in qa.items() if k not in ['source_sha256','output_sha256']},indent=2))
    print('SUPPLEMENT',json.dumps(supplemental))


if __name__=='__main__':
    main()
