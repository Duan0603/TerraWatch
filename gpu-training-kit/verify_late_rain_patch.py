"""Verify the variant and direct native-granule samples without changing source files."""
import json

import h5py
import numpy as np
import rasterio

from build_late_rain_patch import ROOT, OUT, sha


def main():
    manifest = json.loads((OUT / 'manifest.json').read_text())
    unchanged, checks = 0, []
    for month in manifest['months']:
        source = ROOT / month['canonical_source']
        assert sha(source) == month['canonical_sha256']
        assert sha(OUT / month['variant_file']) == month['variant_sha256']
        with rasterio.open(source) as a, rasterio.open(OUT / month['variant_file']) as b:
            assert a.crs == b.crs and a.transform == b.transform and a.descriptions == b.descriptions
            for band in range(1, a.count+1):
                x, y = a.read(band), b.read(band)
                if band not in month['patched_bands']:
                    assert np.array_equal(x, y, equal_nan=True)
                    unchanged += 1
                    continue
                assert not np.isfinite(x).any()
                hour = next(r for r in manifest['hours'] if r['source_month'] == source.name and r['band'] == band)
                coordinates = np.argwhere(np.isfinite(y))
                assert len(coordinates) == hour['valid_patch_pixels'] == hour['valid_domain_pixels']
                sample_pixels = coordinates[[0, len(coordinates)//2, -1]]
                values = []
                for granule in hour['half_hour_granules']:
                    path = ROOT / granule['source_file']
                    assert sha(path) == granule['sha256']
                    with h5py.File(path) as f:
                        lon, lat = f['Grid/lon'][:], f['Grid/lat'][:]
                        v = []
                        for row, col in sample_pixels:
                            px, py = b.xy(int(row), int(col))
                            ix, iy = np.abs(lon-px).argmin(), np.abs(lat-py).argmin()
                            v.append(float(f['Grid/precipitation'][0, ix, iy]))
                        values.append(v)
                for (row, col), expected in zip(sample_pixels, .5*np.array(values[0])+.5*np.array(values[1])):
                    actual = float(y[row, col])
                    assert np.isclose(actual, expected, atol=1e-6, rtol=1e-7)
                    checks.append({'hour_start_utc': hour['hour_start_utc'], 'row': int(row), 'column': int(col),
                                   'native_half_hour_sum_mm': float(expected), 'patch_mm': actual})
    assert unchanged == 1361 and len(checks) == 21
    assert sha(ROOT / 'data/processed/non_event_review/review_queue.csv') == '7d72827ef01a0e94646fd9f1da74755dcc3502ccf22925af1769f2b9e5e00af1'
    report = {'research_variant': manifest['variant'], 'hours_filled': 7, 'granules_used': 14,
        'canonical_months_unchanged': True, 'non_gap_bands_unchanged': unchanged,
        'independent_native_pixel_checks': len(checks), 'all_source_hashes_match': True,
        'manifest_sha256': sha(OUT / 'manifest.json'), 'next24h_training_ready': False,
        'checks': checks}
    (ROOT / 'RAIN_LATE_PATCH_QA.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k != 'checks'}, indent=2), flush=True)


if __name__ == '__main__':
    main()
