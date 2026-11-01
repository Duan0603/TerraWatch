import unittest
import numpy as np
import shapefile
import shapely
from audit_vietnam_polygons import polygon_from_shape,reproject,geometry_key,overlap_metrics,repair_geometry,geojson_orientation


class PolygonAuditTests(unittest.TestCase):
    def test_cancelling_component_changes_cannot_pass_equal_total_area(self):
        p=shapely.Polygon([(0,0),(4,4),(0,4),(2,0),(0,0)])
        delta=shapely.make_valid(p).area-p.area
        q=shapely.box(10,0,11,delta)
        fixed,preview,change=repair_geometry(shapely.MultiPolygon([p,q,q]))
        self.assertEqual(change,0)
        self.assertTrue(preview.is_valid)
        self.assertIsNone(fixed)

    def test_invalid_multipart_is_held_even_if_total_area_is_preserved(self):
        shell=shapely.Polygon([(0,0),(0,2),(1,1),(2,2),(2,0),(1,1),(0,0)])
        g=shapely.MultiPolygon([shell,shapely.box(3,0,4,1)])
        fixed,preview,change=repair_geometry(g)
        self.assertLessEqual(change,1e-9)
        self.assertIsNone(fixed)

    def test_invalid_holed_polygon_is_held_even_if_total_area_is_preserved(self):
        shell=[(0,0),(0,4),(2,2),(4,4),(4,0),(2,2),(0,0)]
        g=shapely.Polygon(shell,holes=[[(.2,.2),(.4,.2),(.4,.4),(.2,.4),(.2,.2)]])
        fixed,preview,change=repair_geometry(g)
        self.assertIsNone(fixed)

    def test_area_preserving_self_touch_repair_is_traced_without_modifying_source(self):
        g=shapely.Polygon([(0,0),(0,2),(1,1),(2,2),(2,0),(1,1),(0,0)])
        before=g.wkb
        self.assertFalse(g.is_valid)
        fixed,preview,change=repair_geometry(g)
        self.assertIsNotNone(fixed)
        self.assertTrue(fixed.is_valid)
        self.assertLessEqual(change,1e-9)
        self.assertEqual(g.wkb,before)

    def test_collapsed_line_components_not_silently_discarded(self):
        g=shapely.Polygon([(0,0),(2,0),(2,2),(1,2),(1,3),(1,2),(0,2),(0,0)])
        fixed,preview,change=repair_geometry(g)
        self.assertIsNone(fixed)
        self.assertEqual(preview.geom_type,'GeometryCollection')

    def test_zero_signed_area_does_not_pass_repair_area_guard(self):
        g=shapely.Polygon([(0,0),(2,2),(0,2),(2,0),(0,0)])
        fixed,preview,change=repair_geometry(g)
        self.assertIsNone(fixed)
        self.assertIsNone(change)

    def test_export_rings_follow_geojson_winding(self):
        g=shapely.box(0,0,2,2)
        result=geojson_orientation(shapely.Polygon(list(g.exterior.coords)[::-1]))
        self.assertTrue(result.exterior.is_ccw)
        self.assertEqual(g.area,result.area)

    def test_orphan_hole_is_held_instead_of_silently_becoming_positive_polygon(self):
        shape=shapefile.Shape(shapeType=shapefile.POLYGON,
            points=[(0,0),(1,0),(1,1),(0,1),(0,0)],parts=[0])  # CCW = hole.
        geometry,errors=polygon_from_shape(shape)
        self.assertIsNone(geometry)
        self.assertTrue(errors)

    def test_valid_hole_is_preserved(self):
        shape=shapefile.Shape(shapeType=shapefile.POLYGON,
            points=[(0,0),(0,4),(4,4),(4,0),(0,0), (1,1),(2,1),(2,2),(1,2),(1,1)],parts=[0,5])
        geometry,errors=polygon_from_shape(shape)
        self.assertFalse(errors)
        self.assertEqual(geometry.area,15)

    def test_two_utm_zones_normalize_to_same_location(self):
        original=shapely.box(108.1,15.1,108.11,15.11)
        zone48=reproject(original,'EPSG:4326','EPSG:32648')
        zone49=reproject(original,'EPSG:4326','EPSG:32649')
        recovered=reproject(zone49,'EPSG:32649','EPSG:32648')
        self.assertLess(zone48.hausdorff_distance(recovered),.001)

    def test_ring_start_and_orientation_do_not_hide_identical_geometry(self):
        a=shapely.box(0,0,1,1)
        b=shapely.Polygon([(0,0),(1,0),(1,1),(0,1),(0,0)])
        self.assertEqual(geometry_key(a),geometry_key(b))

    def test_containment_does_not_mean_identical_geometry(self):
        area,iou,contained=overlap_metrics(shapely.box(0,0,10,10),shapely.box(1,1,2,2))
        self.assertEqual(contained,1)
        self.assertEqual(iou,.01)
        self.assertEqual(area,1)

    def test_touching_boundaries_do_not_count_as_duplicate_area(self):
        self.assertEqual(overlap_metrics(shapely.box(0,0,1,1),shapely.box(1,0,2,1)),(0.,0.,0.))


if __name__=='__main__':unittest.main()
