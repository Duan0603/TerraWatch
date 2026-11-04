"""Keep plotted waveform spans distinct from failure time and spatial labels."""
import csv
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pymupdf
import numpy as np
import rasterio

from prepare_grid_rain import spatial_weights, aggregate

ROOT = Path(__file__).resolve().parent
RAW = ROOT/'data/raw/nha_trang_clock_evidence'
OUT = ROOT/'data/processed/nha_trang_clock_evidence'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rainfall_context():
    """Post-event context only, on full local days within the image interval."""
    candidates = ROOT/'data/processed/nha_trang_temporal_review/reviewed_temporal_candidates.csv'
    provenance = ROOT/'data/processed/nha_trang_temporal_review/temporal_review_qa.json'
    prior = json.loads(provenance.read_text())
    assert sha(candidates)==prior['output_sha256'][candidates.relative_to(ROOT).as_posix()]
    with candidates.open(encoding='utf-8-sig',newline='') as handle:
        units = sorted({r['unit_id'] for r in csv.DictReader(handle)
                        if r['temporal_visual_status']=='POSSIBLE_APPEARANCE_INTERVAL_15D'})
    assert len(units)==16
    rain_path = ROOT/'data/rasters/vietnam_rain_20181101_20181201.tif'
    rain_provenance = ROOT/'data/processed/grid_rain_research/summary.json'
    rain_pin = json.loads(rain_provenance.read_text())
    assert sha(rain_path)==rain_pin['source_sha256'][rain_path.relative_to(ROOT).as_posix()]
    local = datetime(2018,11,15,tzinfo=ZoneInfo('Asia/Ho_Chi_Minh'))
    times = [(local+timedelta(hours=i)).astimezone(timezone.utc) for i in range(14*24)]
    rows = []
    with rasterio.open(rain_path) as ds:
        indices = {name:i+1 for i,name in enumerate(ds.descriptions)}
        bands = [indices[t.strftime('%Y%m%d_%H_mm')] for t in times]
        assert len(set(bands))==336 and all(b-a==1 for a,b in zip(bands,bands[1:]))
        data = ds.read(bands,masked=True)
        for unit in units:
            prefix,x,y = unit.rsplit('_',2)
            assert prefix=='UTM48N_1km'
            bounds = (int(x),int(y),int(x)+1000,int(y)+1000)
            weights = spatial_weights(ds,bounds)
            values,coverage = aggregate(data,weights)
            assert np.all(coverage>=.95) and np.all(np.isfinite(values))
            for n in range(14):
                rows.append({'unit_id':unit,'local_day':(local+timedelta(days=n)).date().isoformat(),
                             'start_utc':times[n*24].isoformat(),
                             'end_utc_exclusive':(times[n*24+23]+timedelta(hours=1)).isoformat(),
                             'rain_24h_mm_retrospective':float(values[n*24:n*24+24].sum()),
                             'minimum_hourly_valid_area_fraction':float(coverage[n*24:n*24+24].min()),
                             'purpose':'POST_EVENT_CONTEXT_NOT_AS_ISSUED_PREDICTOR',
                             'historical_availability_verified':False,'binary_label':None,'training_ready':False})
    output = OUT/'local_day_rainfall_context.csv'
    with output.open('w',encoding='utf-8-sig',newline='') as handle:
        writer = csv.DictWriter(handle,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    stats = {}
    for day in ['2018-11-18','2018-11-24','2018-11-25']:
        selected = [r['rain_24h_mm_retrospective'] for r in rows if r['local_day']==day]
        assert len(selected)==16
        stats[day] = {'unit_count':len(selected),'min_mm':min(selected),
                      'median_mm':float(np.median(selected)),'max_mm':max(selected)}
    return stats,[candidates,provenance,rain_path,rain_provenance,ROOT/'prepare_grid_rain.py'],output


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    pdf = RAW/'vast_landslide_seismic_2019.pdf'
    receipt_path = RAW/'receipt.json'
    receipt = json.loads(receipt_path.read_text())
    assert receipt['status_code']==200 and sha(pdf)==receipt['sha256']
    review_path = ROOT/'published_seismic_clock_review.json'
    review = json.loads(review_path.read_text())
    with pymupdf.open(pdf) as doc:
        assert len(doc)==4 and review['source_doi'] in doc[0].get_text()
        assert '18/11/2018' in doc[1].get_text() and '8\u20139h' in doc[1].get_text()
        assert '18/11/2018' in doc[3].get_text() and '12/10/2017' in doc[3].get_text()
        assert '3.5' in doc[0].get_text()  # explicitly an earthquake threshold in source prose
        for n in [1,3]:
            doc[n].get_pixmap(matrix=pymupdf.Matrix(2,2),alpha=False).save(OUT/f'paper_page_{n+1}.png')
        doc[3].get_pixmap(matrix=pymupdf.Matrix(3,3),clip=pymupdf.Rect(48,60,550,350),alpha=False).save(OUT/'published_figure3.png')
    rows = []
    for case in review['cases']:
        assert case['binary_label'] is None and not case['training_ready']
        assert not case['paper_source_waveform_downloaded'] and not case['source_coordinates_verified']
        start,end = datetime.fromisoformat(case['plot_start_gmt']),datetime.fromisoformat(case['plot_end_gmt'])
        local_start,local_end = start.astimezone(ZoneInfo('Asia/Ho_Chi_Minh')),end.astimezone(ZoneInfo('Asia/Ho_Chi_Minh'))
        assert local_start.isoformat()==case['expected_plot_start_local']
        assert local_end.isoformat()==case['expected_plot_end_local']
        assert end>start
        rows.append({**case,'plot_start_local_derived':local_start.isoformat(),
                     'plot_end_local_derived':local_end.isoformat(),
                     'plotted_segment_seconds':(end-start).total_seconds(),
                     'plotted_segment_is_verified_failure_duration':False,
                     'verified_24h_training_label':False})
    table = OUT/'published_clock_segments.csv'
    with table.open('w',encoding='utf-8-sig',newline='') as handle:
        writer = csv.DictWriter(handle,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    searches = []
    search_paths = [RAW/'fdsn_iris_search.json',RAW/'fdsn_geofon_search.json',
                    RAW/'fdsn_iris_vietnam_search.json',RAW/'fdsn_geofon_vietnam_search.json']
    search_payloads = []
    for path in search_paths:
        record = json.loads(path.read_text())
        assert record['status_code'] in {200,204}
        assert record['params']['starttime']=='2018-11-18'
        assert record['params']['includerestricted']=='false'
        if record['status_code']==200:
            payload = RAW/record['file']
            assert sha(payload)==record['sha256']
            search_payloads.append(payload)
        searches.append(record)
    waveform_qa_path = OUT/'dlv_waveform_qa.json'
    waveform_qa = json.loads(waveform_qa_path.read_text())
    for group in ['source_sha256','output_sha256']:
        for name,h in waveform_qa[group].items():
            assert sha(ROOT/name)==h,name
    rain_stats,rain_sources,rain_output = rainfall_context()
    later_receipt = RAW/'later_rain_receipt.json'
    later_page = RAW/'later_rain_20181125.html'
    later = json.loads(later_receipt.read_text())
    assert later['status_code']==200 and sha(later_page)==later['sha256']
    assert b'272,4' in later_page.read_bytes()
    lead_files = [RAW/'time_variant_2026_preview.html',RAW/'time_variant_2026_access.json',
                  RAW/'bbn_repository_check.json']
    source_files = [Path(__file__),pdf,receipt_path,review_path,*search_paths,*search_payloads,
                    waveform_qa_path,*rain_sources,later_receipt,later_page,*lead_files]
    summary = {'published_cases':len(rows),'plot_segment_seconds':{r['case_id']:r['plotted_segment_seconds'] for r in rows},
               'raw_waveform_files_downloaded':waveform_qa['raw_mseed_files_validated'],
               'public_receiver_traces_validated':waveform_qa['traces'],
               'published_figure_raw_waveform_identified':False,'verified_point_time_links_created':0,
               'verified_negative_labels_created':0,'training_labels_created':0,'training_ready':False,
               'retrospective_rainfall_context':rain_stats,
               'rain_context_policy':'Whole-cell area-weighted revised archive, full Vietnam local days 15-28 November, entirely between the 14/29 November images. Not as-issued inputs, causal attribution or daily landslide labels.',
               'bounded_fdsn_queries':searches,
               'fdsn_scope_warning':'Small-area queries returned no open channel metadata; a broader regional query found DLV and its RM record was downloaded. Receiver data have not been linked to the published figure or a candidate failure.',
               'source_sha256':{p.relative_to(ROOT).as_posix():sha(p) for p in source_files},
               'output_sha256':{p.relative_to(ROOT).as_posix():sha(p) for p in
                                [table,OUT/'paper_page_2.png',OUT/'paper_page_4.png',OUT/'published_figure3.png',rain_output]}}
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k not in ['source_sha256','output_sha256','bounded_fdsn_queries']},indent=2))


if __name__=='__main__':
    main()
