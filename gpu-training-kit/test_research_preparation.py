"""Guard against overlapping forecast rain, nodata conversion and false labels."""
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import from_origin
from fetch_event_forecasts import LEADS, ROOT, target_days
from prepare_research_features import sample
from prepare_non_event_review import protect_completed_reviews


class ResearchPreparationTests(unittest.TestCase):
    def test_review_evidence_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'review_queue.csv'
            content = 'outcome,verified_non_event,reviewer\nUNKNOWN,False,Alice\n'
            path.write_text(content)
            with self.assertRaisesRegex(ValueError,'refusing to overwrite'):
                protect_completed_reviews(path)
            self.assertEqual(path.read_text(),content)

    def test_forecast_blocks_cover_exact_next_calendar_day(self):
        start = datetime(2017,8,2,tzinfo=timezone.utc)
        run = start-timedelta(hours=12)
        intervals = [(run+timedelta(hours=h-6),run+timedelta(hours=h)) for h in LEADS]
        self.assertEqual(intervals[0][0], start)
        self.assertEqual(intervals[-1][1], start+timedelta(days=1))
        self.assertTrue(all(a[1]==b[0] for a,b in zip(intervals,intervals[1:])))

    def test_multiday_expansion_includes_last_day_and_excludes_unavailable_archive(self):
        frame = pd.DataFrame({'occurrence_date_start':['2018-08-27','2010-01-01'],
                              'occurrence_date_end_inclusive':['2018-09-01','2010-01-01']})
        days = target_days(frame)
        self.assertEqual(len(days),6)
        self.assertEqual(days[-1],'2018-09-01')

    def test_sampling_preserves_nodata_and_outside_bounds(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'example.tif'
            with rasterio.open(path,'w',driver='GTiff',width=2,height=1,count=1,
                    dtype='float32',crs='EPSG:4326',transform=from_origin(104,22,1,1),nodata=-9999) as d:
                d.write(np.array([[[12,-9999]]],dtype=np.float32))
                d.set_band_description(1,'elevation_m')
            points = pd.DataFrame({'longitude':[104.5,105.5,108.5], 'latitude':[21.5]*3})
            result = sample(path,points,['elevation_m'])[:,0]
            self.assertEqual(result[0],12)
            self.assertTrue(np.isnan(result[1:]).all())

    def test_downloaded_forecast_metadata_matches_each_valid_day(self):
        path = ROOT/'data/forecast_archive/manifest.json'
        if not path.exists(): self.skipTest('Run forecast download first')
        manifest = json.loads(path.read_text())
        self.assertFalse(manifest['historical_availability_verified'])
        for row in manifest['days']:
            self.assertIsNone(row['historical_available_at'])
            self.assertEqual(sorted(m['forecast_hours'] for m in row['source_images']),LEADS)
            start = datetime.fromisoformat(row['valid_start_utc'])
            for m in row['source_images']:
                end = datetime.fromtimestamp(m['forecast_time']/1000,timezone.utc)
                self.assertGreater(end,start)
                self.assertLessEqual(end,start+timedelta(days=1))

    def test_research_outputs_do_not_silently_become_labels(self):
        path = ROOT/'data/processed/research_features/candidate_features.csv'
        if not path.exists(): self.skipTest('Run research feature preparation first')
        frame = pd.read_csv(path,low_memory=False)
        self.assertTrue(frame.label.isna().all())
        self.assertFalse(frame.training_ready.any())
        self.assertTrue(frame.record_id.is_unique)
        self.assertIn('reported_location_uncertainty_m',frame)
        self.assertIn('static_sampling_policy',frame)
        features = [c for c in frame if c.startswith('rain_h')]+[
            'elevation_m','slope_deg','clay_pct','sand_pct','bulk_density_g_cm3',
            'gfs_window_daily_min_mm','gfs_window_daily_max_mm']
        np.testing.assert_array_equal(frame.features_complete,np.isfinite(frame[features]).all(axis=1))
        queue = pd.read_csv(ROOT/'data/processed/non_event_review/review_queue.csv')
        self.assertEqual(set(queue.outcome),{'UNKNOWN'})
        self.assertFalse(queue.verified_non_event.any())


if __name__ == '__main__':
    unittest.main()
