import unittest
import numpy as np
from rasterio.io import MemoryFile
from rasterio.transform import from_origin
from shapely.geometry import box, Polygon
from prepare_polygon_features import zonal, spatial_groups, validate_rasters


class PolygonFeaturesTests(unittest.TestCase):
    def raster(self, data, x=0):
        mem = MemoryFile()
        self.addCleanup(mem.close)
        ds = mem.open(driver='GTiff', height=1, width=2, count=1, dtype='float32',
                      crs='EPSG:32648', transform=from_origin(x, 1, 1, 1), nodata=-9999)
        self.addCleanup(ds.close)
        ds.write(np.array([data], dtype='float32'), 1)
        ds.set_band_description(1, 'value')
        return ds

    def test_fractional_area_weight_not_pixel_center(self):
        ds = self.raster([10, 30])
        result = zonal(box(.5, 0, 1.25, 1), [ds], 'value')
        self.assertAlmostEqual(result['mean'], (10*.5+30*.25)/.75)
        self.assertEqual(result['min'], 10)
        self.assertEqual(result['max'], 30)
        self.assertAlmostEqual(result['valid_area_fraction'], 1)

    def test_subpixel_polygon_has_exact_sample(self):
        ds = self.raster([10, 30])
        result = zonal(box(.01, .01, .02, .02), [ds], 'value')
        self.assertEqual(result['mean'], 10)
        self.assertAlmostEqual(result['valid_area_fraction'], 1)

    def test_nodata_and_outside_keep_full_area_denominator(self):
        ds = self.raster([10, -9999])
        result = zonal(box(0, 0, 4, 1), [ds], 'value')
        self.assertEqual(result['valid_area_fraction'], .25)
        self.assertEqual(result['mean'], 10)
        self.assertIsNone(zonal(box(5, 0, 6, 1), [ds], 'value')['mean'])

    def test_holes_excluded(self):
        ds = self.raster([10, 30])
        geom = Polygon([(0,0),(2,0),(2,1),(0,1)],
                       [[(.1,.1),(.9,.1),(.9,.9),(.1,.9)]])
        result = zonal(geom, [ds], 'value')
        self.assertAlmostEqual(result['mean'], (10*.36+30)/1.36)

    def test_adjacent_tiles_and_overlap_rejection(self):
        a, b = self.raster([10, 10]), self.raster([30, 30], x=2)
        validate_rasters([a,b], ['value'])
        self.assertEqual(zonal(box(0,0,4,1), [a,b], 'value')['mean'], 20)
        with self.assertRaises(ValueError):
            validate_rasters([a,self.raster([10,10], x=1)], ['value'])

    def test_groups_transitive_across_crossing_polygons(self):
        geoms = [box(1,1,2,2), box(9999,1,10001,2), box(10002,1,10003,2), box(30001,1,30002,2)]
        groups, cells = spatial_groups(geoms, ['a','b','c','d'])
        self.assertEqual(groups[0], groups[1])
        self.assertEqual(groups[1], groups[2])
        self.assertNotEqual(groups[2], groups[3])
        self.assertEqual(len(cells[1]), 2)
        reverse, _ = spatial_groups(list(reversed(geoms)), ['d','c','b','a'])
        self.assertEqual(groups, list(reversed(reverse)))


if __name__ == '__main__':
    unittest.main()
