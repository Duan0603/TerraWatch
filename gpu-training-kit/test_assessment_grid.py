import unittest
import shapely
from prepare_assessment_grid import country_cells, point_cell, unit_id
from prepare_polygon_features import block_cells


class AssessmentGridTests(unittest.TestCase):
    def test_whole_cells_include_partial_country_but_not_touch_only(self):
        country = shapely.box(500, 500, 2000, 2000)
        result = {(x,y):full for x,y,full in country_cells(country)}
        self.assertEqual(set(result), {(0,0),(0,1),(1,0),(1,1)})
        self.assertTrue(result[1,1])
        self.assertFalse(result[0,0])

    def test_hole_not_a_unit(self):
        country = shapely.box(0,0,3000,3000).difference(shapely.box(1000,1000,2000,2000))
        self.assertEqual(len(list(country_cells(country))),8)
        self.assertNotIn((1,1), {(x,y) for x,y,_ in country_cells(country)})

    def test_half_open_point_assignment(self):
        self.assertEqual(point_cell(1000,2000),(1,2))
        self.assertEqual(point_cell(-.1,-1000),(-1,-1))
        self.assertEqual(unit_id(1,2),'UTM48N_1km_1000_2000')

    def test_polygon_relations_conserve_area(self):
        geom = shapely.box(999,999,1001,1001)
        cells = block_cells(geom,1000)
        self.assertEqual(len(cells),4)
        areas = [geom.intersection(shapely.box(x*1000,y*1000,(x+1)*1000,(y+1)*1000)).area for x,y in cells]
        self.assertEqual(sum(areas),geom.area)


if __name__ == '__main__':
    unittest.main()
