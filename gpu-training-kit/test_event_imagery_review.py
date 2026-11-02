import hashlib
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import from_origin

from prepare_event_imagery_review import bracket, crop_grid, reusable_rgb


class EventImageryTests(unittest.TestCase):
    def test_bracket_excludes_entire_vietnam_local_day(self):
        start, end = bracket('2020-10-18')
        self.assertEqual(start, pd.Timestamp('2020-10-17T17:00:00Z'))
        self.assertEqual(end, pd.Timestamp('2020-10-18T17:00:00Z'))

    def test_rgb_and_scl_grids_share_outer_edges(self):
        rgb, n = crop_grid(104.528, 22.1205, 3500, 10)
        scl, m = crop_grid(104.528, 22.1205, 3500, 20)
        self.assertEqual(rasterio.transform.array_bounds(n, n, rgb), rasterio.transform.array_bounds(m, m, scl))

    def test_rgb_cache_requires_requested_asset_and_actual_grid(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'crop.tif'
            grid = from_origin(400000, 2400000, 10, 10)
            with rasterio.open(path, 'w', driver='GTiff', width=10, height=10, count=3,
                               crs='EPSG:32648', transform=grid, dtype='uint8') as dataset:
                dataset.write(np.ones((3, 10, 10), dtype='uint8'))
            metadata = dict(item_id='scene', unsigned_asset_href='https://example.org/rgb.tif',
                            sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertTrue(reusable_rgb(path, metadata, 'scene', metadata['unsigned_asset_href'], grid, 10))
            self.assertFalse(reusable_rgb(path, metadata, 'scene', 'https://example.org/new.tif', grid, 10))
            self.assertFalse(reusable_rgb(path, metadata, 'scene', metadata['unsigned_asset_href'], grid, 20))
            shifted = from_origin(400020, 2400000, 10, 10)
            self.assertFalse(reusable_rgb(path, metadata, 'scene', metadata['unsigned_asset_href'], shifted, 10))


if __name__ == '__main__':
    unittest.main()
