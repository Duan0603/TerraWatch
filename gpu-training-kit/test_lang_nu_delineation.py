import unittest
from rasterio.transform import from_origin
from delineate_event_candidates import polygon_from_pixels, output_directory


class DelineationGeometryTests(unittest.TestCase):
    def test_output_cannot_escape_processed_directory(self):
        for name in ['..','.','','nested/../escape']:
            with self.assertRaisesRegex(ValueError,'direct processed-data'):
                output_directory(name)

    def test_pixel_edges_and_holes_preserve_metric_area(self):
        grid = from_origin(450000,2450000,10,10)
        polygon = polygon_from_pixels([[0,0],[4,0],[4,4],[0,4],[0,0]],
                                      [[[1,1],[2,1],[2,2],[1,2],[1,1]]],grid,10,10)
        self.assertEqual(polygon.area,1500)
        self.assertEqual(polygon.bounds,(450000,2449960,450040,2450000))
        self.assertEqual(len(polygon.interiors),1)

    def test_crossed_ring_not_silently_repaired(self):
        with self.assertRaisesRegex(ValueError,'Invalid digitization'):
            polygon_from_pixels([[0,0],[4,4],[0,4],[4,0],[0,0]],[],from_origin(0,10,1,1),10,10)

    def test_outside_crop_or_unclosed_ring_rejected(self):
        grid=from_origin(0,10,1,1)
        with self.assertRaisesRegex(ValueError,'outside'):
            polygon_from_pixels([[0,0],[11,0],[11,4],[0,4],[0,0]],[],grid,10,10)
        with self.assertRaisesRegex(ValueError,'closed'):
            polygon_from_pixels([[0,0],[4,0],[4,4],[0,4]],[],grid,10,10)


if __name__=='__main__':
    unittest.main()
