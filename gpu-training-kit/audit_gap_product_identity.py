"""Audit all 42 granules by internal product identity and full-file SHA256."""
import hashlib
import json
from pathlib import Path

import h5py
import pandas as pd

ROOT = Path(__file__).resolve().parent
HOURS = [('20260601',5),('20261019',5),('20261019',17),('20261019',18),
         ('20261019',19),('20261019',20),('20261019',21)]


def parse_header(value):
    if hasattr(value,'item'):
        value=value.item()
    if isinstance(value,bytes):
        value=value.decode('utf-8')
    return dict(line.strip().rstrip(';').split('=',1) for line in str(value).splitlines()
                if '=' in line)


def classify(header):
    doi=header.get('DOI','')
    if '/3B-HH-L/' in doi:return 'IMERG_LATE'
    if '/3B-HH-E/' in doi:return 'IMERG_EARLY'
    if '/3B-HH/' in doi:return 'IMERG_FINAL'
    return 'UNKNOWN'


def main():
    folders={'gesdisc_named_v07c':('gap_granules_gesdisc','*.HDF5'),
             'pps_early':('gap_granules_nrt_early','*.RT-H5'),
             'pps_late':('gap_granules_nrt_late','*.RT-H5')}
    rows=[]
    for date,hour in HOURS:
        for minute in [0,30]:
            stamp=pd.Timestamp(f'{date} {hour:02d}:{minute:02d}',tz='UTC')
            for label,(folder,suffix) in folders.items():
                matches=list((ROOT/'data/raw'/folder).glob(f'*{date}-S{hour:02d}{minute:02d}00-{suffix}'))
                if len(matches)!=1:raise ValueError(f'Expected one {label} granule for {stamp}')
                path=matches[0]
                with h5py.File(path) as h:
                    header=parse_header(h.attrs['FileHeader'])
                    units=h['Grid/precipitation'].attrs['Units']
                    if isinstance(units,bytes):units=units.decode()
                if pd.Timestamp(header['StartGranuleDateTime'])!=stamp:
                    raise ValueError('Granule time mismatch')
                if str(units)!='mm/hr':raise ValueError('Unexpected rain unit')
                expected='IMERG_EARLY' if label=='pps_early' else 'IMERG_LATE'
                if classify(header)!=expected:raise ValueError('Unexpected internal product identity: '+path.name)
                rows.append({'download_group':label,'path':path.relative_to(ROOT).as_posix(),
                    'half_hour_start_utc':stamp.isoformat(),'size_bytes':path.stat().st_size,
                    'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                    'internal_run_identity':classify(header),'doi':header.get('DOI',''),
                    'internal_filename':header.get('FileName',''),
                    'processing_system':header.get('ProcessingSystem',''),
                    'product_version_attribute':header.get('ProductVersion',''),
                    'algorithm_version':header.get('AlgorithmVersion',''),
                    'generation_time_utc':header.get('GenerationDateTime',''),
                    'generation_delay_hours':(pd.Timestamp(header['GenerationDateTime'])-stamp).total_seconds()/3600,
                    'historical_available_at':'','historical_availability_verified':False})
    frame=pd.DataFrame(rows)
    pairs=[]
    for stamp,group in frame.groupby('half_hour_start_utc'):
        g=group.set_index('download_group')
        pairs.append({'half_hour_start_utc':stamp,
            'gesdisc_internal_identity':g.loc['gesdisc_named_v07c','internal_run_identity'],
            'pps_late_internal_identity':g.loc['pps_late','internal_run_identity'],
            'gesdisc_vs_late_full_sha256_equal':g.loc['gesdisc_named_v07c','sha256']==g.loc['pps_late','sha256'],
            'gesdisc_vs_early_full_sha256_equal':g.loc['gesdisc_named_v07c','sha256']==g.loc['pps_early','sha256']})
    out=ROOT/'data/processed/gap_product_identity';out.mkdir(parents=True,exist_ok=True)
    frame.to_csv(out/'all_granule_metadata.csv',index=False,encoding='utf-8-sig')
    pd.DataFrame(pairs).to_csv(out/'all_pair_hashes.csv',index=False,encoding='utf-8-sig')
    summary={'granules_checked':len(frame),'half_hour_pairs_checked':len(pairs),
        'gesdisc_vs_late_full_hash_equal_pairs':sum(p['gesdisc_vs_late_full_sha256_equal'] for p in pairs),
        'gesdisc_vs_early_full_hash_equal_pairs':sum(p['gesdisc_vs_early_full_sha256_equal'] for p in pairs),
        'all_gesdisc_vs_late_files_byte_identical':all(p['gesdisc_vs_late_full_sha256_equal'] for p in pairs),
        'download_origin_verification':'GES DISC/PPS group names follow local directory labels supplied by the existing downloads. Original retrieval URLs/logs were not independently verified in this audit. Internal DOI/header identity and full-file hashes were verified directly.',
        'internal_run_counts':frame.groupby(['download_group','internal_run_identity']).size().to_dict(),
        'generation_delay_hours_by_group':frame.groupby('download_group').generation_delay_hours.agg(['min','max']).to_dict('index'),
        'decision':'These GES DISC and PPS Late files are the SAME Late product, not Final versus Late. V07C alone is not a run identity. Keep current canonical rasters unchanged pending a versioned research repair. Retain Early separately for prospective 24h input protocol; historical publication times remain unknown.',
        'limitations':'Equal full-file hashes prove file duplication, not independent accuracy or a reprocessing event. File generation time is not actual availability time. Correlation without ground truth does not rank accuracy. Header ProductVersion=07B differs from external V07C token; both retained verbatim.',
        'data_merged_into_canonical_rasters':False,'training_ready':False,
        'official_collection_reference':'https://developers.google.com/earth-engine/datasets/catalog/NASA_GPM_L3_IMERG_V07',
        'audit_script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    summary['internal_run_counts']={':'.join(k):v for k,v in summary['internal_run_counts'].items()}
    (out/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
