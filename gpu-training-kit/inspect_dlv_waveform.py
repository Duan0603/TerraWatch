"""Validate a public receiver record; do not identify a landslide from it."""
import csv
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import obspy
from obspy import read, read_inventory
from scipy.signal import butter, detrend, sosfiltfilt

ROOT = Path(__file__).resolve().parent
RAW = ROOT/'data/raw/nha_trang_clock_evidence'
OUT = ROOT/'data/processed/nha_trang_clock_evidence'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    waveform_receipt = RAW/'dlv_rm_waveform_request.json'
    response_receipt = RAW/'rm_dlv_response_receipt.json'
    receipt = json.loads(waveform_receipt.read_text())
    response = json.loads(response_receipt.read_text())
    waveform,xml = RAW/receipt['file'],RAW/response['file']
    assert receipt['status_code']==response['status_code']==200
    assert sha(waveform)==receipt['sha256'] and sha(xml)==response['sha256']
    stream = read(str(waveform),format='MSEED')
    inventory = read_inventory(str(xml),format='STATIONXML')
    assert len(stream)==3 and not stream.get_gaps()
    assert {t.id for t in stream}=={'RM.DLV..BHE','RM.DLV..BHN','RM.DLV..BHZ'}
    review_path = ROOT/'published_seismic_clock_review.json'
    case = next(r for r in json.loads(review_path.read_text())['cases'] if r['panel']=='b')
    plot_start = datetime.fromisoformat(case['plot_start_gmt'])
    plot_end = datetime.fromisoformat(case['plot_end_gmt'])
    source_region_path = ROOT/'data/processed/nha_trang_point_review/summary.json'
    region = json.loads(source_region_path.read_text())
    rows = []
    fig,axes = plt.subplots(3,1,figsize=(12,7),sharex=True,layout='constrained')
    for trace,ax in zip(sorted(stream,key=lambda t:t.id),axes):
        assert trace.stats.npts==30000 and trace.stats.sampling_rate==20
        assert not np.ma.isMaskedArray(trace.data) and np.isfinite(trace.data).all()
        coords = inventory.get_coordinates(trace.id,trace.stats.starttime)
        response_metadata = inventory.get_response(trace.id,trace.stats.starttime)
        assert response_metadata.instrument_sensitivity is not None
        fs = trace.stats.sampling_rate
        assert trace.stats.starttime.timestamp<=plot_start.timestamp()<plot_end.timestamp()<=trace.stats.endtime.timestamp
        values = detrend(trace.data.astype(np.float64),type='linear')
        filtered = sosfiltfilt(butter(4,[2,9],btype='bandpass',fs=fs,output='sos'),values)
        start = datetime.fromtimestamp(trace.stats.starttime.timestamp,tz=timezone.utc)
        times = mdates.date2num(start)+np.arange(len(filtered))/fs/86400
        ax.plot(times,filtered,lw=.45,color='#24548a')
        ax.axvspan(mdates.date2num(plot_start),mdates.date2num(plot_end),color='#e7b24a',alpha=.25)
        ax.set_ylabel(trace.stats.channel+'\nfiltered counts')
        ax.grid(alpha=.15)
        rows.append({'trace_id':trace.id,'start_utc':str(trace.stats.starttime),
                     'end_utc':str(trace.stats.endtime),'samples':trace.stats.npts,
                     'sample_rate_hz':fs,'mseed_quality_flag':trace.stats.mseed.dataquality,
                     'latitude_from_stationxml':coords['latitude'],'longitude_from_stationxml':coords['longitude'],
                     'calibration_applied':False,'data_gaps_detected':0,'landslide_detection_verified':False,
                     'binary_label':None,'training_ready':False})
    a,b = rows[0]['latitude_from_stationxml'],rows[0]['longitude_from_stationxml']
    dlat,dlon = math.radians(a-region['center_lat']),math.radians(b-region['center_lon'])
    distance = 2*6371*math.asin(math.sqrt(math.sin(dlat/2)**2+
               math.cos(math.radians(a))*math.cos(math.radians(region['center_lat']))*math.sin(dlon/2)**2))
    axes[-1].xaxis.set_major_formatter(mdates.DateFormatter('%H:%M',tz=timezone.utc))
    axes[-1].set_xlabel('2018-11-18 UTC | shaded: published figure span, receiver unspecified')
    fig.suptitle('Public RM.DLV receiver record | source association unresolved\n2-9 Hz, fourth-order zero-phase diagnostic filter; uncalibrated counts',fontsize=11)
    image = OUT/'dlv_receiver_diagnostic.png'
    fig.savefig(image,dpi=140)
    plt.close(fig)
    table = OUT/'dlv_trace_qa.csv'
    with table.open('w',encoding='utf-8-sig',newline='') as handle:
        writer = csv.DictWriter(handle,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    sources = [Path(__file__),ROOT/'requirements-seismic.txt',waveform_receipt,response_receipt,waveform,xml,
               review_path,source_region_path]
    summary = {'raw_mseed_files_validated':1,'traces':len(rows),'samples_per_trace':30000,
               'sample_rate_hz':20,'gap_count':0,'obspy_version':obspy.__version__,
               'station_site_name':inventory[0][0].site.name,'network_description':inventory[0].description,
               'distance_to_inventory_extent_center_km':distance,
               'identified_as_record_used_in_published_figure':False,
               'landslide_detection_or_localization_verified':False,
               'training_labels_created':0,'training_ready':False,
               'source_sha256':{p.relative_to(ROOT).as_posix():sha(p) for p in sources},
               'output_sha256':{p.relative_to(ROOT).as_posix():sha(p) for p in [image,table]}}
    (OUT/'dlv_waveform_qa.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k not in ['source_sha256','output_sha256']},indent=2))


if __name__=='__main__':
    main()
