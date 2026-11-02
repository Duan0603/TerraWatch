import unittest
import numpy as np
from rasterio.io import MemoryFile
from rasterio.transform import from_origin
from shapely.geometry import box
from prepare_polygon_features import zonal
from prepare_grid_features import rectangle_stats, select_units


class GridFeaturesTests(unittest.TestCase):
    def raster(self, x=0):
        mem = MemoryFile()
        self.addCleanup(mem.close)
        ds = mem.open(driver='GTiff',width=3,height=2,count=2,dtype='float32',
                      crs='EPSG:32648',transform=from_origin(x,2,1,1),nodata=-9999)
        self.addCleanup(ds.close)
        ds.write(np.array([[1,2,-9999],[4,5,6]],dtype='float32'),1)
        ds.write(np.array([[10,20,30],[40,-9999,60]],dtype='float32'),2)
        ds.set_band_description(1,'a');ds.set_band_description(2,'b')
        return ds

    def test_vector_rectangle_matches_exact_polygon_intersections(self):
        ds = self.raster()
        for bounds in [(.25,.5,2.5,1.75),(-1,-1,4,3),(0,0,3,2),(.01,.01,.02,.02)]:
            result = rectangle_stats(bounds,[ds],['a','b'])
            for band in ['a','b']:
                reference = zonal(box(*bounds),[ds],band)
                for stat,value in reference.items():
                    self.assertAlmostEqual(result[band+'_'+stat],value)

    def test_outside_is_missing_no_imputation(self):
        result = rectangle_stats((10,10,11,11),[self.raster()],['a'])
        self.assertIsNone(result['a_mean'])
        self.assertEqual(result['a_valid_area_fraction'],0)

    def test_adjacent_tiles_and_zero_area_boundaries(self):
        ds,other = self.raster(),self.raster(3)
        result = rectangle_stats((0,0,6,2),[ds,other],['a'])
        self.assertAlmostEqual(result['a_valid_area_fraction'],10/12)
        self.assertAlmostEqual(result['a_mean'],18/5)
        touched = rectangle_stats((3,0,4,1),[ds],['a'])
        self.assertEqual(touched['a_valid_area_fraction'],0)

    def test_overlap_cannot_inflate_coverage(self):
        ds = self.raster()
        with self.assertRaises(ValueError):
            rectangle_stats((0,0,1,1),[ds,ds],['a'])

    def test_scope_and_grid_version_checks(self):
        grid = [{'unit_id':'a','grid_version':'v1'},{'unit_id':'b','grid_version':'v1'}]
        relations = [[{'unit_id':'a','grid_version':'v1'}]]
        self.assertEqual(select_units(grid,relations,'evidence'),grid[:1])
        self.assertEqual(select_units(grid,relations,'national'),grid)
        for invalid in [[{'unit_id':'c','grid_version':'v1'}],[{'unit_id':'a','grid_version':'v2'}]]:
            with self.assertRaises(ValueError):
                select_units(grid,[invalid],'evidence')


if __name__ == '__main__':
    unittest.main()
