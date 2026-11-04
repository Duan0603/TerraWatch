"""Versioned research repair from audited Late granules; canonical rasters stay untouched."""
import json
from pathlib import Path

import h5py
import numpy as np
import pandas as pd
import rasterio

from audit_gap_product_identity import parse_header, classify

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'data/processed/rain_late_patch_v1'
HOURS = ['2026-06-01T05:00:00Z', '2026-10-19T05:00:00Z',
         *[f'2026-10-19T{h:02}:00:00Z' for h in range(17, 22)]]


def sha(path):
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()


def valid_domain(data, nodata):
    return (np.isfinite(data) & (data != nodata)).any(axis=0)


def sample_native(path, dataset, stamp):
    xs = dataset.transform.c+(np.arange(dataset.width)+.5)*dataset.transform.a
    ys = dataset.transform.f+(np.arange(dataset.height)+.5)*dataset.transform.e
    with h5py.File(path) as f:
        header = parse_header(f.attrs['FileHeader'])
        assert classify(header) == 'IMERG_LATE'
        assert pd.Timestamp(header['StartGranuleDateTime']) == stamp
        assert pd.Timestamp(header['StopGranuleDateTime']) >= stamp+pd.Timedelta(minutes=29, seconds=59)
        rain = f['Grid/precipitation']
        assert rain.attrs['Units'].decode() == 'mm/hr'
        lon, lat = f['Grid/lon'][:], f['Grid/lat'][:]
        ix = np.abs(lon[:, None]-xs).argmin(axis=0)
        iy = np.abs(lat[:, None]-ys).argmin(axis=0)
        dx, dy = float(np.max(np.abs(lon[ix]-xs))), float(np.max(np.abs(lat[iy]-ys)))
        # The original EE export used a metre-based scale, slightly offset from native 0.1-degree centres.
        # Permit only a small nearest-neighbour alignment, with a one-to-one native cell mapping.
        assert dx < .001 and dy < .001
        assert len(set(ix)) == dataset.width and len(set(iy)) == dataset.height
        block = rain[0, ix.min():ix.max()+1, iy.min():iy.max()+1]
        values = block[np.ix_(ix-ix.min(), iy-iy.min())].T.astype('float64')
        valid = np.isfinite(values) & (values >= 0)
    return values, valid, {'doi': header['DOI'], 'internal_filename': header['FileName'],
        'start_utc': stamp.isoformat(), 'source_file': path.relative_to(ROOT).as_posix(), 'sha256': sha(path),
        'nearest_native_max_lon_offset_deg': dx, 'nearest_native_max_lat_offset_deg': dy}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    audit_path = ROOT / 'data/processed/gap_product_identity/all_granule_metadata.csv'
    inventory = pd.read_csv(audit_path)
    late = inventory[inventory.download_group == 'pps_late'].copy()
    assert len(late) == 14 and late.internal_run_identity.eq('IMERG_LATE').all()
    rows, months = [], []
    for month in ['202606', '202610']:
        source = next((ROOT / 'data/rasters').glob(f'vietnam_rain_{month}01_*.tif'))
        source_hash = sha(source)
        with rasterio.open(source) as ds:
            assert ds.crs.to_epsg() == 4326 and abs(ds.transform.a-.1) < 1e-5
            data = ds.read()
            descriptions, profile = ds.descriptions, ds.profile.copy()
            stamps = [pd.Timestamp(h) for h in HOURS if pd.Timestamp(h).strftime('%Y%m') == month]
            bands = [descriptions.index(t.strftime('%Y%m%d_%H_mm'))+1 for t in stamps]
            assert not np.isfinite(data[np.array(bands)-1]).any(), 'Refusing to replace nonmissing rainfall'
            other = [i for i in range(ds.count) if i+1 not in bands]
            domain = valid_domain(data[other], ds.nodata)
            assert domain.any()
            for stamp, band in zip(stamps, bands):
                values, valid, sources = [], [], []
                for offset in (0, 30):
                    start = stamp+pd.Timedelta(minutes=offset)
                    match = late[pd.to_datetime(late.half_hour_start_utc, utc=True) == start]
                    assert len(match) == 1
                    record = match.iloc[0]
                    path = ROOT / record.path
                    assert sha(path) == record.sha256
                    v, mask, provenance = sample_native(path, ds, start)
                    values.append(v); valid.append(mask); sources.append(provenance)
                target_valid = domain & valid[0] & valid[1]
                if not np.array_equal(target_valid, domain):
                    raise ValueError('Late pair does not cover the complete existing geographic domain')
                # Both precipitation rates represent 30 minutes, so each contributes half an hour.
                hourly = .5*values[0]+.5*values[1]
                replacement = np.full(ds.shape, np.nan, dtype='float32')
                replacement[target_valid] = hourly[target_valid]
                data[band-1] = replacement
                rows.append({'hour_start_utc': stamp.isoformat(), 'band': band,
                    'band_description': descriptions[band-1], 'source_month': source.name,
                    'valid_domain_pixels': int(domain.sum()), 'valid_patch_pixels': int(target_valid.sum()),
                    'min_hourly_mm': float(hourly[target_valid].min()), 'max_hourly_mm': float(hourly[target_valid].max()),
                    'half_hour_granules': sources, 'product': 'IMERG_LATE',
                    'historical_available_at': None, 'historical_availability_verified': False})
            target = OUT / source.name
            with rasterio.open(target, 'w', **profile) as dest:
                dest.write(data)
                for band, description in enumerate(descriptions, 1):
                    dest.set_band_description(band, description)
                dest.update_tags(**ds.tags())
                dest.update_tags(RESEARCH_VARIANT='IMERG_LATE_PATCH_V1', CANONICAL_SOURCE_SHA256=source_hash)
        assert sha(source) == source_hash
        with rasterio.open(source) as original, rasterio.open(target) as patched:
            assert original.transform == patched.transform and original.crs == patched.crs
            assert original.descriptions == patched.descriptions
            for band in range(1, original.count+1):
                a, b = original.read(band), patched.read(band)
                if band not in bands:
                    assert np.array_equal(a, b, equal_nan=True), 'A non-gap band changed'
        months.append({'canonical_source': source.relative_to(ROOT).as_posix(), 'canonical_sha256': source_hash,
            'variant_file': target.name, 'variant_sha256': sha(target), 'patched_bands': bands,
            'untouched_bands_verified': ds.count-len(bands)})
    manifest = {'variant': 'IMERG_LATE_PATCH_V1', 'purpose': 'Retrospective research variant, not an as-issued input repair.',
        'hours_patched': len(rows), 'granules_used': sum(len(r['half_hour_granules']) for r in rows),
        'canonical_rasters_changed': False, 'canonical_training_tables_changed': False,
        'data_merged_into_canonical_rasters': False, 'forecast_training_ready': False,
        'product_policy': 'Explicit Late patches. Existing GEE collection can contain different run identities; this variant does not assert uniform Final or uniform Late for the entire history.',
        'selection_policy': 'Prefer audited Late for this research variant; Early, GSMaP and ERA5 remain separate. No imputation. A one-to-one nearest-native-pixel alignment is allowed only with centre offsets below 0.001 degree, recorded per granule; no averaging or downscaling.',
        'domain_policy': 'Only the geographic domain with finite non-nodata values in other original monthly bands is filled. Outside-domain pixels remain NaN.',
        'source_audit_sha256': sha(audit_path), 'months': months, 'hours': rows}
    (OUT / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in manifest.items() if k not in ('months', 'hours')}, indent=2), flush=True)


if __name__ == '__main__':
    main()
