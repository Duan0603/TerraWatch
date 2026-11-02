"""Source-supported local-day protocol proposals, not new event/absence labels."""
import hashlib
import json
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

import pandas as pd
import shapely.geometry
from rasterio.warp import transform

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'data/processed/label_validation_status'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def daily_target(local_date):
    day=date.fromisoformat(local_date)
    start=datetime.combine(day,time.min,tzinfo=timezone(timedelta(hours=7)))
    return start.astimezone(timezone.utc), (start+timedelta(days=1)).astimezone(timezone.utc)


def pinned_uav_figure_count(manifest):
    pins=manifest['source_sha256']
    return sum(r.get('source_id')=='khanh2022_fig5' and r.get('status')=='RETRIEVED'
               and r.get('kind')=='image' and r.get('path') in pins
               and r.get('sha256')==pins.get(r.get('path')) for r in manifest['sources'])


def main():
    register_path=ROOT/'label_validation_evidence.json'
    manifest_path=ROOT/'data/raw/label_validation_sources/manifest.json'
    register=json.loads(register_path.read_text(encoding='utf-8'))
    manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    for name,digest in manifest['source_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Changed downloaded evidence: '+name)
    for source in manifest['sources']:
        if source['status']=='RETRIEVED':
            if source['path'] not in manifest['source_sha256'] or source['sha256']!=manifest['source_sha256'][source['path']]:
                raise ValueError('Downloaded source outside manifest closure')
    OUT.mkdir(parents=True,exist_ok=True)
    rows=[]
    for case in register['cases']:
        if not isinstance(case['local_day_source_supported'],bool):raise ValueError('Support flag must be boolean')
        start,end=daily_target(case['local_date'])
        rows.append(dict(case_id=case['case_id'],local_date=case['local_date'],
                         local_day_source_supported=case['local_day_source_supported'],
                         supporting_sources=';'.join(case['supporting_sources']),
                         issue_time_protocol_proposal_utc=start.isoformat(),target_end_exclusive_proposal_utc=end.isoformat(),
                         interval_semantics='PROPOSED_FULL_LOCAL_CALENDAR_DAY_TARGET_NOT_EXACT_OCCURRENCE_INTERVAL',
                         protocol_applied_to_training=False,field_geometry_verified=False,
                         geometry_status=case['geometry_status'],binary_label='',negative_label='',
                         as_issued_inputs_verified=False,training_ready=False,remaining=case['remaining']))
    pd.DataFrame(rows).to_csv(OUT/'case_evidence_and_target_proposals.csv',index=False,encoding='utf-8-sig')
    candidate_path=ROOT/'data/processed/lang_nu_delineation/candidate_utm48.geojson'
    candidate_summary_path=candidate_path.with_name('summary.json')
    candidate_summary=json.loads(candidate_summary_path.read_text(encoding='utf-8'))
    if sha(candidate_path)!=candidate_summary['output_sha256'][candidate_path.name]:raise ValueError('Changed candidate polygon')
    polygon=shapely.geometry.shape(json.loads(candidate_path.read_text(encoding='utf-8'))['features'][0]['geometry'])
    reference=next(s for s in register['sources'] if s['source_id']=='mdpi2025')['facts']
    xx,yy=transform('EPSG:4326','EPSG:32648',[reference['reference_centroid_longitude']],[reference['reference_centroid_latitude']])
    point=shapely.geometry.Point(xx[0],yy[0])
    comparison=dict(candidate_area_ha=polygon.area/10000,source_reported_area_ha=reference['reference_area_ha'],
                    relative_area_difference=polygon.area/10000/reference['reference_area_ha']-1,
                    centroid_distance_m_utm48=polygon.centroid.distance(point),
                    source_reported_centroid_inside_candidate=polygon.covers(point),
                    geometry_iou=None,independent_raw_reference_polygon_obtained=False,
                    conclusion='EXTERNAL_SOURCE_CONSISTENCY_CHECK_ONLY_NOT_BOUNDARY_VALIDATION',training_ready=False)
    (OUT/'lang_nu_external_comparison.json').write_text(json.dumps(comparison,indent=2),encoding='utf-8')
    result=dict(cases_with_source_supported_local_day=sum(r['local_day_source_supported'] for r in rows),daily_target_protocol_proposals=len(rows),
                published_uav_boundary_images_downloaded=pinned_uav_figure_count(manifest),
                georeferenced_high_resolution_source_rasters_obtained=0,
                verified_training_labels_created=0,verified_negative_labels_created=0,training_ready=False,
                chrome_status='BROWSER_HOST_AND_NATIVE_PIPE_UNAVAILABLE',
                source_sha256={p.relative_to(ROOT).as_posix():sha(p) for p in [register_path,manifest_path,candidate_path,candidate_summary_path,Path(__file__)]},
                output_sha256={p.name:sha(p) for p in [OUT/'case_evidence_and_target_proposals.csv',OUT/'lang_nu_external_comparison.json']})
    (OUT/'summary.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if not k.endswith('sha256')},indent=2))
    print(json.dumps(comparison,indent=2))


if __name__=='__main__':main()
