import unittest
import numpy as np
import pandas as pd
from rasterio.io import MemoryFile
from rasterio.transform import from_origin
from prepare_grid_rain import spatial_weights, aggregate, calendar_hours, make_windows
from verify_grid_rain import check_reconstruction


class GridRainTests(unittest.TestCase):
    def raster(self):
        mem = MemoryFile();self.addCleanup(mem.close)
        ds = mem.open(driver='GTiff',width=2,height=1,count=1,dtype='float32',
            crs='EPSG:32648',transform=from_origin(300000,2001000,1000,1000))
        self.addCleanup(ds.close)
        return ds

    def test_weighted_cell_and_missing_area_denominator(self):
        weights = spatial_weights(self.raster(),(300500,2000000,301500,2001000))
        self.assertEqual(len(weights),2)
        self.assertAlmostEqual(sum(w for r,c,w in weights),1)
        data = np.ma.array([[[10.,30.]],[[20.,40.]]],mask=[[[False,True]],[[False,False]]])
        means,area = aggregate(data,weights)
        np.testing.assert_allclose(means,[10,30])
        np.testing.assert_allclose(area,[.5,1])

    def test_no_coverage_is_nan_not_zero_rain(self):
        means,coverage = aggregate(np.ma.array([[[1.]]]),[])
        self.assertTrue(np.isnan(means[0]));self.assertEqual(coverage[0],0)

    def test_verifier_accepts_missing_hour_without_turning_it_into_zero_rain(self):
        check_reconstruction('',0,np.nan,0)
        with self.assertRaises(AssertionError):
            check_reconstruction(0.,0,np.nan,0)

    def test_calendar_excludes_anchor_and_handles_month_and_leap_day(self):
        h = calendar_hours('2020-03-01')
        self.assertEqual(len(h),168)
        self.assertEqual(str(h[0]),'2020-02-23 00:00:00+00:00')
        self.assertEqual(str(h[-1]),'2020-02-29 23:00:00+00:00')

    def test_shared_window_retains_every_source_without_positive_or_negative_label(self):
        p = pd.DataFrame([{'unit_id':'u','record_id':rid,'occurrence_date_start':'2020-01-01',
            'occurrence_date_end_inclusive':'2020-01-02'} for rid in ['a','b']])
        reviews = pd.DataFrame([{'review_id':'r'}])
        queue = pd.DataFrame([{'review_id':'r','unit_id':'u','associated_date_start':'2020-01-01',
                              'associated_date_end_inclusive':'2020-01-02'}])
        windows,links = make_windows(p,reviews,queue)
        self.assertEqual(len(windows),1);self.assertEqual(len(links),3)
        self.assertEqual(set(links.source_record_id),{'a','b','r'})
        self.assertNotIn('binary_label',windows)


if __name__ == '__main__':
    unittest.main()
